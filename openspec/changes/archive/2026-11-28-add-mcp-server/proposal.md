# Proposal

## Why

An agent that orchestrates work across VMs has no way to drive vm-herd today. The only API is the `/rpc` WebSocket that the browser page uses, and codeg sessions on a VM are reachable only through the codeg page in that VM tab. An MCP server lets an orchestrating agent list organizations, templates and VMs, create VMs, and start, watch and continue codeg agent sessions on those VMs with one tool call each.

## What Changes

- The backend serves an MCP server over streamable HTTP at `/mcp`. The frontend nginx proxies `/mcp` to the backend like `/rpc`, so clients on the workstation and on the VMs reach it at `http://HOST_IP:3081/mcp`.
- Every MCP request carries `Authorization: Bearer <MCP_BEARER>`. `MCP_BEARER` is a new required setting in `.env`. A request without the right token gets `401`.
- The server offers these tools: `list_organizations`, `list_templates`, `list_vms`, `create_vm`, `list_sessions`, `create_session`, `get_session_status`, `wait_for_session`, `read_message`, `send_message`, `set_session_options`.
- The VM tools give the same results as the `/rpc` methods of the same name, and `create_vm` sends the same `vm_created` and `vm_updated` notifications to the open pages.
- A session is a codeg conversation on one VM. `create_session` opens an ACP connection of the `claude_code` agent in the work directory of the VM and sends the prompt. `send_message` sends a further prompt to the same conversation. `read_message` returns one turn of the conversation by index, so the orchestrating agent reads the transcript one message at a time and keeps its own cursor. `get_session_status` tells whether the agent still works, waits for input, or is idle; `wait_for_session` blocks in the backend until the session is idle or a timeout passes. `create_session` and `set_session_options` choose the model and the effort of the agent.
- The codeg client gains the calls for conversations, folders, ACP connections, prompts, session snapshots, config options and turns.
- Tool failures come back as MCP tool errors with the message of the cause, in the way the `/rpc` methods answer with error code `-32000` or `-32602`.

Not in scope: cancelling a session, answering permission prompts or questions of the agent, deleting conversations, and any change to the browser page.

## Capabilities

### New Capabilities
- `mcp-server`: the MCP endpoint, its authentication, and the behavior of each tool.

### Modified Capabilities
- `codeg-client`: new calls (list conversations, find the folder of a path, connect an agent with config values, prompt, read a session snapshot, set a config option, read turns).

## Impact

- `vm_herd/app.py`: mounts the MCP app under `/mcp` behind a bearer check and runs its session manager in the lifespan.
- New `vm_herd/mcp.py`: the MCP server and its tools; the VM tools call the functions of `vm_herd/api.py`.
- `vm_herd/codeg.py`: new methods; `tests/codeg_0_42_0/` gets recorded answers of the new codeg calls.
- `vm_herd/__main__.py`, `compose.yaml`, `compose.e2e.yaml`, `frontend/nginx.conf`: `MCP_BEARER`, the `/mcp` proxy.
- `pyproject.toml`: new dependency `mcp`.
- `README.md`: the `MCP_BEARER` setting and a section on the MCP server and its tools.
- The `vm-api` spec does not change: the MCP tools reuse its methods without changing them.

## Standards for an MCP server that drives other agents

There is no MCP standard for "a tool that orchestrates other agents". The pieces that exist:

- MCP [Tasks](https://modelcontextprotocol.io/extensions/tasks/overview) (`io.modelcontextprotocol/tasks`): an optional extension. A tool returns a task handle, and the client polls `tasks/get` until the status is `completed`, `failed` or `cancelled`. It fits a long tool call with one result. Clients must opt in, and the [client matrix](https://modelcontextprotocol.io/extensions/client-matrix) shows uneven support, so a server cannot rely on it.
- MCP [Events](https://modelcontextprotocol.io/extensions/events/overview): subscriptions to server events by poll, push or webhook. Also optional and unevenly supported.
- Explicit handles in plain tools: `create_*` returns an id, `get_*_status` polls, and a cursor-based read returns one item per call. This is what the Tasks overview calls the baseline that works with every client, and it is what codeg's own `codeg-mcp` server does with `get_session_info`.

This change uses plain tools with explicit ids and a message index. The conversation lives in codeg, so the session id stays valid across MCP reconnects, which is the durability the Tasks extension aims at. Tasks or Events can come later as an optimization without a change to these tools.

Sources: [Tasks overview](https://modelcontextprotocol.io/extensions/tasks/overview), [MCP Tasks and Events explained](https://upstash.com/blog/mcp-tasks-and-events), [Agent Client Protocol vs MCP](https://blog.marcnuri.com/agent-client-protocol-acp-introduction).
