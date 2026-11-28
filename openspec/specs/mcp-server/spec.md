# mcp-server Specification

## Purpose

Gives an orchestrating agent one MCP endpoint to list organizations, templates and VMs, create VMs, and start, watch and continue codeg agent sessions on the VMs.

## Requirements

### Requirement: MCP endpoint
The backend SHALL serve an MCP server over streamable HTTP at the path `/mcp`. The frontend SHALL proxy `/mcp` to the backend, so the endpoint is `http://<host>:3081/mcp`.

#### Scenario: Initialize through the frontend
- **WHEN** an MCP client with a valid token sends `initialize` to `http://<host>:3081/mcp`
- **THEN** the server answers with its capabilities and the server name `vm-herd`

#### Scenario: Tool list
- **WHEN** a client calls `tools/list`
- **THEN** the result names exactly `list_organizations`, `list_templates`, `list_vms`, `create_vm`, `list_sessions`, `create_session`, `get_session_status`, `wait_for_session`, `read_message`, `send_message` and `set_session_options`

### Requirement: Bearer authentication
`MCP_BEARER` in `.env` SHALL be required. Every request to `/mcp` SHALL carry the header `Authorization: Bearer <MCP_BEARER>`. A request without it, or with another token, SHALL get HTTP status `401` and no MCP response.

#### Scenario: Missing token
- **WHEN** a client sends a request to `/mcp` without an `Authorization` header
- **THEN** the backend answers `401`

#### Scenario: Wrong token
- **GIVEN** `MCP_BEARER=secret`
- **WHEN** a client sends a request to `/mcp` with `Authorization: Bearer other`
- **THEN** the backend answers `401`

#### Scenario: MCP_BEARER missing
- **WHEN** `.env` has no `MCP_BEARER` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `MCP_BEARER`

### Requirement: Tool errors
A tool that fails SHALL return a tool result with `isError` `true` and a text that contains the message of the cause. The cause is the message that the `/rpc` method of the same name answers with, or the message of the daemon or codeg error.

#### Scenario: Unknown VM
- **WHEN** a client calls `list_sessions` with `{"vm_id": 99}`
- **THEN** the result has `isError` `true` and a text that contains `No VM with id 99`

#### Scenario: codeg unreachable
- **GIVEN** VM 1 has `ip` `192.168.0.42` and nothing listens on port 3080 there
- **WHEN** a client calls `list_sessions` with `{"vm_id": 1}`
- **THEN** the result has `isError` `true` and a text that names the connection failure

### Requirement: List organizations tool
The tool `list_organizations` without arguments SHALL return the organizations in the order of the `/rpc` method `list_organizations`. Each item SHALL have `id`, `name`, `title`, `type` and `template`.

#### Scenario: Two organizations
- **GIVEN** the table has `truenas` (id 1, cattle, `TrueNAS-*`) and `personal` (id 2, pet, `Ubuntu-CLI`)
- **WHEN** a client calls `list_organizations`
- **THEN** the structured result is `{"organizations": [{"id": 1, "name": "truenas", "title": "TrueNAS", "type": "cattle", "template": "TrueNAS-*"}, {"id": 2, "name": "personal", "title": "Personal", "type": "pet", "template": "Ubuntu-CLI"}]}`

### Requirement: List templates tool
The tool `list_templates` with argument `organization_id` SHALL return the result of the `/rpc` method `list_templates` for that organization under the key `templates`. Its errors SHALL become tool errors.

#### Scenario: Matching templates
- **GIVEN** organization 1 has `template` `TrueNAS-*` and the daemon lists `TrueNAS-25.10` (4 CPUs, 6144 MB, 6 disks of 16 GB) and `Ubuntu-CLI`
- **WHEN** a client calls `list_templates` with `{"organization_id": 1}`
- **THEN** the structured result is `{"templates": [{"name": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}]}`

#### Scenario: Unknown organization
- **WHEN** a client calls `list_templates` with `{"organization_id": 99}`
- **THEN** the result has `isError` `true` and a text that contains `No organization with id 99`

### Requirement: List VMs tool
The tool `list_vms` with optional argument `organization_id` SHALL return the VMs in the order of the `/rpc` method `list_vms`, limited to that organization when given. Each item SHALL have `id`, `organization_id`, `name`, `title`, `ip`, `running`, `busy` and `provision`.

#### Scenario: VMs of one organization
- **GIVEN** VM 1 (`192.168.0.254`, organization 1, running) and VM 2 (`192.168.0.198`, organization 2) exist
- **WHEN** a client calls `list_vms` with `{"organization_id": 1}`
- **THEN** the structured result is `{"vms": [{"id": 1, "organization_id": 1, "name": "192.168.0.254", "title": "192.168.0.254", "ip": "192.168.0.254", "running": true, "busy": false, "provision": null}]}`

#### Scenario: All VMs
- **WHEN** a client calls `list_vms` without arguments
- **THEN** the result lists VM 1 and VM 2

### Requirement: Create VM tool
The tool `create_vm` with arguments `organization_id`, `name`, `template`, `cpus`, `memory`, `disks` and `disk_size` SHALL do what the `/rpc` method `create_vm` does with the same params, send the same notifications to the connected pages, and return the VM in the `list_vms` tool item shape. Its errors SHALL become tool errors.

#### Scenario: Create a cattle VM
- **GIVEN** organization 1 is `truenas` with no VMs, and the daemon lists `TrueNAS-25.10` and answers `create_vm` and `start_vm`
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "suspicious-cartwright", "template": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}`
- **THEN** the structured result is `{"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "title": "suspicious-cartwright", "ip": null, "running": true, "busy": false, "provision": null}`
- **AND** every connected `/rpc` client receives `vm_created` and then `vm_updated` for that VM

#### Scenario: Duplicate name
- **GIVEN** organization 1 has the VM `suspicious-cartwright`
- **WHEN** a client calls `create_vm` with that name in organization 1
- **THEN** the result has `isError` `true` and a text that contains `suspicious-cartwright`

### Requirement: List sessions tool
The tool `list_sessions` with argument `vm_id` SHALL return the codeg conversations in the open tabs of that VM, in tab order, under the key `sessions`. A conversation without an open tab and a tab without a conversation SHALL not appear. Each item SHALL have `id`, `title`, `status`, `agent_type`, `created_at` and `updated_at`. `status` is the codeg conversation status. A VM without an IP SHALL give a tool error that contains `no IP`.

#### Scenario: Two open tabs
- **GIVEN** VM 1 has `ip` `192.168.0.254` and codeg there lists conversation 9 (`FUSE filesystem instead of bindfs`, `pending_review`, `claude_code`), conversation 10 (`Mount options`, `in_progress`, `claude_code`) and conversation 11
- **AND** the open tabs hold conversation 9, conversation 10 and a new chat without a conversation
- **WHEN** a client calls `list_sessions` with `{"vm_id": 1}`
- **THEN** the structured result has `sessions` with two items, 9 and 10, the first `{"id": 9, "title": "FUSE filesystem instead of bindfs", "status": "pending_review", "agent_type": "claude_code", "created_at": "2026-11-25T20:52:35.309613655Z", "updated_at": "2026-11-25T23:34:06.590282515Z"}`

#### Scenario: VM without IP
- **GIVEN** VM 3 has `ip` `null`
- **WHEN** a client calls `list_sessions` with `{"vm_id": 3}`
- **THEN** the result has `isError` `true` and a text that contains `no IP`

### Requirement: Create session tool
The tool `create_session` with arguments `vm_id`, `prompt` and optional `model` and `effort` SHALL open an ACP connection of the `claude_code` agent in the work directory of the VM with the permission mode `bypassPermissions` and the given config values, send `prompt` as one text block in the codeg folder of the work directory, and return `{"id": <conversation id>}`. The call SHALL return as soon as codeg has accepted the prompt; it SHALL NOT wait for the agent to finish.

#### Scenario: Start a session
- **GIVEN** VM 1 has `ip` `192.168.0.254` and work directory `/root/work`, and codeg there answers the connect and the prompt
- **WHEN** a client calls `create_session` with `{"vm_id": 1, "prompt": "Run the tests"}`
- **THEN** codeg received a connect for `claude_code` in `/root/work` with mode `bypassPermissions` and no config values, then a prompt with the text block `Run the tests` on that connection
- **AND** the structured result is `{"id": 11}` where 11 is the conversation codeg created

#### Scenario: Model and effort
- **WHEN** a client calls `create_session` with `{"vm_id": 1, "prompt": "Run the tests", "model": "sonnet", "effort": "high"}`
- **THEN** codeg received a connect with the config values `{"model": "sonnet", "effort": "high"}`

#### Scenario: Unknown model
- **WHEN** a client calls `create_session` with `{"vm_id": 1, "prompt": "Run the tests", "model": "gpt"}`
- **THEN** the result has `isError` `true` and a text that contains `gpt` and names `opus`, `fable`, `sonnet`, `haiku`
- **AND** codeg received no connect

#### Scenario: Work directory not open in codeg
- **GIVEN** VM 1 has work directory `/srv/work` and codeg there has no open folder with that path
- **WHEN** a client calls `create_session` with `{"vm_id": 1, "prompt": "Run the tests"}`
- **THEN** the result has `isError` `true` and a text that contains `/srv/work`
- **AND** codeg received no connect

#### Scenario: Connect fails
- **GIVEN** codeg answers the connect with an error whose message is `agent binary missing`
- **WHEN** a client calls `create_session` with `{"vm_id": 1, "prompt": "Run the tests"}`
- **THEN** the result has `isError` `true` and a text that contains `agent binary missing`

### Requirement: Tab of a new session
Before it returns, `create_session` SHALL open an inactive codeg tab for the new conversation after the open tabs. The other tabs SHALL keep their order, and the active tab SHALL stay active. When codeg refuses the tab save because a browser saved the tabs first, the tool SHALL read the tabs again and save again.

#### Scenario: New session in the list
- **GIVEN** codeg on VM 1 has 6 open tabs and conversation 8 is active
- **WHEN** a client calls `create_session` with `{"vm_id": 1, "prompt": "Run the tests"}` and codeg creates conversation 11
- **THEN** codeg has 7 open tabs, the last holds conversation 11, and conversation 8 is still active
- **AND** `list_sessions` with `{"vm_id": 1}` lists conversation 11 last

#### Scenario: Browser saves the tabs at the same time
- **GIVEN** codeg refuses the first tab save because its tab version changed
- **WHEN** a client calls `create_session` with `{"vm_id": 1, "prompt": "Run the tests"}`
- **THEN** the tool reads the tabs again and saves them with the new version
- **AND** the tabs that the browser saved stay open

### Requirement: Session status tool
The tool `get_session_status` with arguments `vm_id` and `session_id` SHALL return `status` (the codeg conversation status), `connection` (`connected`, `prompting` or `null` without a live connection), `message_count` (the number of turns), `pending_tool_calls` (the number of tool calls not yet completed), `waiting_for_input` (`true` while the agent waits for a permission answer), `idle` and `updated_at` (the conversation's last update time).

#### Scenario: Agent at work
- **GIVEN** conversation 11 on VM 1 has status `in_progress`, a live connection with status `prompting`, 7 turns, 2 pending tool calls and no pending permission
- **WHEN** a client calls `get_session_status` with `{"vm_id": 1, "session_id": 11}`
- **THEN** the structured result is `{"status": "in_progress", "connection": "prompting", "message_count": 7, "pending_tool_calls": 2, "waiting_for_input": false, "idle": false, "updated_at": "2026-11-28T13:48:10.589121644Z"}`

#### Scenario: Finished conversation without connection
- **GIVEN** conversation 9 on VM 1 has status `pending_review`, no live connection and 35 turns
- **WHEN** a client calls `get_session_status` with `{"vm_id": 1, "session_id": 9}`
- **THEN** the structured result has `"status": "pending_review"`, `"connection": null`, `"message_count": 35`, `"pending_tool_calls": 0`, `"waiting_for_input": false` and `"idle": true`

#### Scenario: Agent waits for a permission
- **GIVEN** conversation 11 on VM 1 has status `in_progress`, connection `prompting` and a pending permission
- **WHEN** a client calls `get_session_status` with `{"vm_id": 1, "session_id": 11}`
- **THEN** the structured result has `"waiting_for_input": true` and `"idle": false`

#### Scenario: Unknown session
- **WHEN** a client calls `get_session_status` with `{"vm_id": 1, "session_id": 99}`
- **THEN** the result has `isError` `true` and a text that contains `99`

### Requirement: Idle definition
A session SHALL count as `idle` when `status` is not `in_progress`, `connection` is not `prompting` and `pending_tool_calls` is 0. A background task of the agent that wakes it later turns `status` back to `in_progress`; the tool reports the state at the time of the call.

#### Scenario: Turn ended, connection open
- **GIVEN** conversation 11 has status `pending_review`, connection `connected` and no pending tool calls
- **WHEN** a client calls `get_session_status` for it
- **THEN** `idle` is `true`

#### Scenario: Woken by a background task
- **GIVEN** conversation 11 was `pending_review` and the agent resumed work, so codeg now reports `in_progress` and `prompting`
- **WHEN** a client calls `get_session_status` for it
- **THEN** `idle` is `false`

### Requirement: Wait for session tool
The tool `wait_for_session` with arguments `vm_id`, `session_id` and optional `timeout_seconds` (default 120, maximum 300) SHALL check the session status every 2 seconds and return as soon as the session is `idle` or `waiting_for_input`, or when the timeout passes. It SHALL return the `get_session_status` object plus `timed_out`.

#### Scenario: Session finishes
- **GIVEN** conversation 11 on VM 1 is `in_progress` and `prompting`, and becomes `pending_review` and `connected` after 5 seconds
- **WHEN** a client calls `wait_for_session` with `{"vm_id": 1, "session_id": 11}`
- **THEN** the call returns after about 6 seconds with `"idle": true` and `"timed_out": false`

#### Scenario: Timeout
- **GIVEN** conversation 11 stays `in_progress`
- **WHEN** a client calls `wait_for_session` with `{"vm_id": 1, "session_id": 11, "timeout_seconds": 4}`
- **THEN** the call returns after about 4 seconds with `"idle": false` and `"timed_out": true`

#### Scenario: Waits for input
- **GIVEN** conversation 11 gets a pending permission after 2 seconds
- **WHEN** a client calls `wait_for_session` with `{"vm_id": 1, "session_id": 11}`
- **THEN** the call returns with `"waiting_for_input": true` and `"timed_out": false`

#### Scenario: Timeout above the maximum
- **WHEN** a client calls `wait_for_session` with `{"vm_id": 1, "session_id": 11, "timeout_seconds": 900}`
- **THEN** the result has `isError` `true` and a text that contains `300`

### Requirement: Read message tool
The tool `read_message` with arguments `vm_id`, `session_id` and `index` SHALL return the turn with that zero-based index under `message`, and the number of turns under `message_count`. A turn has `index`, `role`, `blocks` and `timestamp`; `blocks` are the blocks codeg stores for the turn. When `index` is at or past `message_count`, `message` SHALL be `null`.

#### Scenario: First turn
- **GIVEN** conversation 9 on VM 1 has 35 turns and turn 0 is the user text `Fix the mount`
- **WHEN** a client calls `read_message` with `{"vm_id": 1, "session_id": 9, "index": 0}`
- **THEN** the structured result is `{"message": {"index": 0, "role": "user", "blocks": [{"type": "text", "text": "Fix the mount"}], "timestamp": "2026-11-28T13:05:25.139Z"}, "message_count": 35}`

#### Scenario: Index past the end
- **GIVEN** conversation 9 on VM 1 has 35 turns
- **WHEN** a client calls `read_message` with `{"vm_id": 1, "session_id": 9, "index": 35}`
- **THEN** the structured result is `{"message": null, "message_count": 35}`

#### Scenario: One turn per call
- **GIVEN** conversation 9 on VM 1 has 35 turns
- **WHEN** a client calls `read_message` with `{"vm_id": 1, "session_id": 9, "index": 20}`
- **THEN** the result holds only the turn with index 20

### Requirement: Send message tool
The tool `send_message` with arguments `vm_id`, `session_id` and `text` SHALL send `text` as one text block to the live connection of that conversation and return `null`. When the conversation has no live connection, the tool SHALL first reconnect the `claude_code` agent to the conversation in the work directory of the VM, with mode `bypassPermissions`. The call SHALL return as soon as codeg has accepted the prompt.

#### Scenario: Live connection
- **GIVEN** conversation 11 on VM 1 has a live connection `ec456e7f`
- **WHEN** a client calls `send_message` with `{"vm_id": 1, "session_id": 11, "text": "Now run the linter"}`
- **THEN** codeg received a prompt with the text block `Now run the linter` on connection `ec456e7f`
- **AND** the result is `null`

#### Scenario: No live connection
- **GIVEN** conversation 9 on VM 1 has no live connection and the agent session id `64a20093-b088-4925-b6f4-38ab665e2330`
- **WHEN** a client calls `send_message` with `{"vm_id": 1, "session_id": 9, "text": "Continue"}`
- **THEN** codeg received a connect for `claude_code` in the work directory of VM 1 that resumes session `64a20093-b088-4925-b6f4-38ab665e2330`, then the prompt on the new connection

### Requirement: Set session options tool
The tool `set_session_options` with arguments `vm_id`, `session_id` and optional `model` and `effort` SHALL set each given config option on the live connection of that conversation and return `null`. Without a live connection it SHALL first reconnect the agent to the conversation, like `send_message`. `model` SHALL be one of `opus`, `fable`, `sonnet`, `haiku`; `effort` one of `low`, `medium`, `high`, `xhigh`, `max`; other values SHALL give a tool error that lists the allowed values.

#### Scenario: Change the model
- **GIVEN** conversation 11 on VM 1 has a live connection `ec456e7f`
- **WHEN** a client calls `set_session_options` with `{"vm_id": 1, "session_id": 11, "model": "opus"}`
- **THEN** codeg received a set of config option `model` to `opus` on connection `ec456e7f`, and no set of `effort`
- **AND** the result is `null`

#### Scenario: Change both
- **WHEN** a client calls `set_session_options` with `{"vm_id": 1, "session_id": 11, "model": "sonnet", "effort": "low"}`
- **THEN** codeg received a set of `model` to `sonnet` and a set of `effort` to `low`

#### Scenario: Invalid effort
- **WHEN** a client calls `set_session_options` with `{"vm_id": 1, "session_id": 11, "effort": "turbo"}`
- **THEN** the result has `isError` `true` and a text that contains `turbo` and `xhigh`
- **AND** codeg received nothing

#### Scenario: Nothing to set
- **WHEN** a client calls `set_session_options` with `{"vm_id": 1, "session_id": 11}`
- **THEN** the result has `isError` `true` and a text that contains `model` and `effort`
