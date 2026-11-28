# Tasks

## 1. Dependency and settings

- [x] 1.1 Add `mcp` to `pyproject.toml` dependencies, run `uv lock` through the `check` image build, and verify `docker compose --profile check build check` succeeds
- [x] 1.2 Add `MCP_BEARER: ${MCP_BEARER:?}` to the backend in `compose.yaml` and `MCP_BEARER: e2e-secret` in `compose.e2e.yaml`; verify `docker compose config` fails without `MCP_BEARER` in `.env` and passes with it
- [x] 1.3 Add `location /mcp` to `frontend/nginx.conf` with the same proxy settings as `/rpc`; verify `nginx -t` in the frontend image passes

## 2. codeg client

- [x] 2.1 Record one real exchange of `acp_connect` (with `preferredConfigValues`), `acp_prompt`, `acp_get_session_snapshot` (by connection), `acp_get_session_snapshot_by_conversation` (one with a pending permission), `acp_set_config_option`, `get_folder_conversation_turns` (`beforeIndex` 0 and 21) and `list_all_conversations` against a dev VM into `tests/codeg_0_42_0/<method>.json`; verify each file parses and note in `design.md` where the conversation id of a new connection comes from
- [x] 2.2 Add the methods `list_conversations`, `folder(path)`, `connect(agent_type, working_dir, mode, config_values, session_id=None)`, `prompt(connection_id, text, folder_id, conversation_id=None)`, `conversation_of(connection_id)`, `snapshot_by_conversation(conversation_id)`, `set_config_option(connection_id, config_id, value_id)`, `turn(conversation_id, folder_id, index)` and `turn_count(conversation_id, folder_id)` with TypedDict results; verify `tests/test_codeg.py` replays the recorded files and asserts the request bodies from the codeg-client delta spec (`agentType`, `workingDir`, `preferredModeId`, `preferredConfigValues`, `sessionId`, `blocks`, `folderId`, `conversationId`, `configId` with `valueId`, `beforeIndex` with `limit` 1)

## 3. MCP server

- [x] 3.1 Create `vm_herd/mcp.py` with a factory that builds the `MCPServer` named `vm-herd` from the `Context`, and the tools `list_organizations`, `list_templates`, `list_vms`, `create_vm` that unwrap `api.py` results into values or `ToolError`; verify `tests/test_mcp.py` with the in-memory `Client` checks the `tools/list` names and the exact structured results of the mcp-server spec scenarios "Two organizations", "Matching templates", "VMs of one organization", "Create a cattle VM" and the `isError` texts of "Unknown organization" and "Duplicate name"
- [x] 3.2 Add `list_sessions`, `create_session` (with `model` and `effort`), `get_session_status`, `read_message`, `send_message`, `set_session_options` with a `FakeCodeg` in the tests; verify tests cover the spec scenarios "Two conversations", "VM without IP", "Start a session", "Model and effort", "Unknown model", "Connect fails", "Agent at work", "Finished conversation without connection", "Agent waits for a permission", "Turn ended, connection open", "Unknown session", "First turn", "Index past the end", "Live connection", "No live connection", "Change the model", "Change both", "Invalid effort", "Nothing to set"
- [x] 3.3 Add `wait_for_session` with the 2 s poll and the 300 s cap; verify tests with a `FakeCodeg` whose status changes after N reads and a patched sleep cover "Session finishes", "Timeout", "Waits for input" and "Timeout above the maximum"
- [x] 3.4 Mount the MCP app at `/mcp` in `create_app` behind the bearer wrapper, run `mcp.session_manager.run()` in the lifespan, and pass `MCP_BEARER` from `__main__.py`; verify a `TestClient` test gets `401` without a token and with `Bearer other`, and a `200` `initialize` with the right token
- [x] 3.5 Verify `create_vm` through MCP sends `vm_created` and then `vm_updated` to a connected `/rpc` WebSocket in `tests/test_mcp.py`

## 4. End to end and docs

- [x] 4.1 Extend `tests/e2e/fake_codeg.py` with `list_all_conversations` items that carry `folder_id`, `external_id` and timestamps, and with `acp_connect`, `acp_prompt`, `acp_get_session_snapshot_by_conversation`, `acp_set_config_option` and `get_folder_conversation_turns` in the recorded shapes; verify an e2e test creates a session with `model` `sonnet` through `http://frontend/mcp` with `Bearer e2e-secret`, waits for it with `wait_for_session`, reads turn 0, and gets `401` without the token
- [x] 4.2 Document `MCP_BEARER` in the `.env` block of `README.md` and add a section "MCP server" that names the endpoint, the token, each tool with its arguments, the meaning of `idle`, and the advice to tell a session agent to finish background work before it reports done; verify the README follows the writing rules (sentences of 25 words or fewer)
- [x] 4.3 Run `docker compose --profile check run --rm check` and the e2e stack; verify ruff, mypy, pytest and the e2e tests pass
