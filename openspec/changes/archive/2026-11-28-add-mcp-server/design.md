# Design

## Context

See proposal.md for the motivation. Facts that shape the approach:

- The backend is one Starlette app (`vm_herd/app.py`) with a `WebSocketRoute("/rpc")`. All `/rpc` methods live in `vm_herd/api.py` and take the shared `Context`. The frontend nginx proxies `/rpc` only.
- `vm_herd/codeg.py` is the one interface to the codeg HTTP API of a VM. Tests replay recorded answers from `tests/codeg_0_42_0/`.
- codeg 0.42.0 on a VM runs in web mode. Probing a codeg of that version showed:
  - `acp_connect` takes `agentType`, `workingDir`, `sessionId`, `preferredModeId`, `preferredConfigValues` and answers at once with the bare connection id string. With `sessionId` set to a conversation's `external_id` it resumes that conversation.
  - `acp_prompt` takes `connectionId`, `blocks`, `folderId`, `conversationId`, `clientMessageId` and answers `null` at once. The first prompt of a new connection fails with `folder_id required for new conversation row` without `folderId`. A prompt for an existing conversation passes its `conversationId`.
  - `acp_get_session_snapshot` takes `connectionId`; `conversation_id` is `null` until the first prompt creates the conversation.
  - `list_open_folder_details` lists the codeg folders with `id` and `path`; provisioning opens the work directory there.
  - The snapshot has no field for a pending question. A question of the agent is a blocking tool call, so it counts as a pending tool call.
  - `acp_set_config_option` takes `connectionId`, `configId`, `valueId`. The `claude_code` options in the snapshot's `config_options` are `mode`, `model` (`opus`, `fable`, `sonnet`, `haiku`), `effort` (`low`, `medium`, `high`, `xhigh`, `max`) and `ultracode`.
  - `acp_get_session_snapshot_by_conversation` takes `conversationId`; it returns `null` without a live connection, else `connection_id`, `conversation_id`, `folder_id`, `status` (`connected`, `prompting`), `pending_permission`, `event_seq` and more.
  - `acp_transcript` answers `not_implemented` in web mode. Turns come from `get_folder_conversation_turns` with `conversationId`, `folderId`, `beforeIndex`, `limit`. It returns the page that ends at `beforeIndex`, aligned to the previous user turn (`limit` does not cut it), plus `turns_total`. Turn ids are `turn-<index>`; blocks have `type` `text`, `thinking`, `tool_use`, `tool_result`.
  - `list_all_conversations` gives `status`, `folder_id`, `external_id` (the agent session id) and timestamps. `message_count` there is 0 for conversations with turns, so it is not usable.
- The `mcp` Python SDK 2.3.0 (`from mcp.server import MCPServer`) gives `streamable_http_app()`, a `session_manager` that must run inside the host lifespan, structured output from TypedDict return types, `ToolError` for failures, `TransportSecuritySettings`, and an in-memory `Client(mcp)` for tests.
- The user chose: streamable HTTP inside the backend at `/mcp`, a bearer token from `MCP_BEARER`, ACP connections as the session backend, and a `send_message` tool.

## Goals / Non-Goals

**Goals:**
- One tool call per action; no tool waits for an agent to finish.
- The orchestrating agent reads one turn per call and keeps its own index.
- VM tools reuse the `/rpc` functions, so both APIs stay equal.

**Non-Goals:**
- MCP Tasks or Events extensions.
- Cancelling sessions, answering permissions or questions, deleting conversations.
- Tracking background tasks of the agent beyond what codeg reports.
- Changes to the browser page or the `/rpc` API.

## Decisions

### Mount the MCP app into the existing Starlette app
`create_app` builds `mcp.streamable_http_app(streamable_http_path="/", transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))` and mounts it at `/mcp` after the `/rpc` route. The lifespan enters `mcp.session_manager.run()` next to the pollers. DNS rebinding protection is off because nginx fronts the app and clients send `Host` values such as `192.168.0.3:3081`.

Alternative: a separate Compose service that talks to `/rpc`. Rejected: it duplicates the VM logic or adds an RPC client, and it cannot send `vm_created` to the pages.

### Bearer check as an ASGI wrapper, not the SDK auth
A small ASGI callable wraps the MCP app: it reads `Authorization`, compares with `MCP_BEARER`, and answers `401` or passes the scope on. The SDK's `TokenVerifier` + `AuthSettings` path needs an `issuer_url` and publishes OAuth metadata, which has no use for one shared secret.

### Tools in `vm_herd/mcp.py`
One module holds the `MCPServer` and every tool, as `api.py` holds every `/rpc` method. The server is created by a factory that takes the `Context`, so tests build it with fakes. Tools read the `Context` through the MCP lifespan state (`Context[...]` parameter, hidden from the tool schema).

VM tools call the `api.py` functions and unwrap the `jsonrpcserver` result: `Success` gives the value, `Error`/`InvalidParams` raise `ToolError(message)`. This keeps the two APIs equal without a shared abstraction layer. Each tool returns a TypedDict, so the SDK emits structured output; `list_*` tools wrap the list in an object (`organizations`, `templates`, `vms`, `sessions`) because the SDK would otherwise wrap it under `result`.

### Session identity
A session is `(vm_id, conversation_id)`. Conversation ids are local to the codeg of one VM, so every session tool takes `vm_id`. The tools do not store anything in the vm-herd database.

### create_session flow
1. Load the VM; a VM without `ip` raises `ToolError("VM 'x' has no IP")`.
2. `Codeg.folder(vm.workdir)` → folder id; `None` raises `ToolError` that names the directory.
3. `Codeg.connect("claude_code", vm.workdir, "bypassPermissions", config_values)` → connection id. `bypassPermissions` is explicit because an agent that waits for a permission answer blocks the orchestrator, which has no tool to answer.
4. `Codeg.prompt(connection_id, prompt, folder_id)`.
5. `Codeg.conversation_of(connection_id)` reads `acp_get_session_snapshot`; the conversation exists once the prompt is accepted (recorded: conversation id set in the snapshot right after `acp_prompt`).

### send_message flow
`snapshot_by_conversation(id)`; with a connection, prompt it with the conversation's `folder_id` and id. Without one, look up the conversation's `external_id` and `folder_id` in `list_conversations`, connect with `sessionId=external_id`, then prompt. Recorded: the resumed connection adds turns to the same conversation and creates no new one.

### read_message flow
`Codeg.turn(conversation_id, folder_id, index)` calls `get_folder_conversation_turns` with `beforeIndex=index+1`, `limit=1` and returns the last turn of the page when `turns_offset + len(turns) == index + 1`, else no turn. `folder_id` comes from `list_conversations`. The tool returns the turn's blocks as codeg stores them (previews are already short) and renames `id` `turn-N` to `index` N.

### get_session_status flow
`status` and `updated_at` from `list_conversations`; `connection`, `pending_tool_calls` (tool calls whose status is not `completed`) and `waiting_for_input` (`pending_permission` set) from the snapshot; `message_count` from `get_folder_conversation_turns` with `beforeIndex=0` (returns no turns and `turns_total`). `idle` is computed, see the spec. One status read costs three codeg calls; that is fine at a 2 s poll.

Background tasks of Claude Code are not visible to codeg between wake-ups: the turn ends, the shell runs on, and the exit wakes the agent again. The status tool reports the state at the call; `updated_at` lets the caller notice a later change. The README tells orchestrators to ask the session agent to finish background work before it reports done.

### wait_for_session flow
The tool loops in the backend: read the status, return when `idle` or `waiting_for_input`, else `asyncio.sleep(2)`, until `timeout_seconds` (default 120, max 300). The upper bound keeps the HTTP request below common client timeouts. A codeg error during the loop raises `ToolError` at once. This is the plain-tool form of the MCP Tasks poll; a Tasks extension can wrap it later.

### Model and effort
`create_session` validates `model` and `effort` against the fixed value lists before any codeg call and passes them as `preferredConfigValues`. `set_session_options` resolves the connection like `send_message` (reconnect when none) and calls `acp_set_config_option` once per given option. The value lists are literals in `mcp.py`; when codeg adds a model, the list changes with the recorded fixtures.

### Recorded fixtures first
Before the client code, record one real exchange of each new codeg call against a dev VM into `tests/codeg_0_42_0/<method>.json`, like the two existing files. The codeg tests replay these files; the e2e `fake_codeg.py` serves the same shapes.

## Risks / Trade-offs

- [A connect spawns a claude agent process on the VM; `create_session` is not idempotent] → the tool returns the conversation id at once so the caller can continue instead of retrying; the spec forbids waiting.
- [Turn pages align to user turns, so one `read_message` can transfer a whole assistant run] → the transfer stays between backend and VM; the orchestrator receives one turn. Accept for now.
- [`send_message` while the agent is prompting] → codeg queues it as `pending_user_message`; the tool returns `null` as for a live connection.
- [Shared bearer in `.env`] → same trust model as `CODEG_BEARER`; the LAN is the boundary.

## Migration Plan

1. Add `MCP_BEARER` to `.env`.
2. `docker compose up -d --build`; the backend and the frontend image change.
3. Rollback: remove the `/mcp` mount and proxy; no database change.
