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
- **THEN** the result names exactly `list_organizations`, `list_templates`, `list_vms`, `create_vm`, `list_sessions`, `create_session`, `get_session_status`, `wait_for_session`, `read_message`, `send_message`, `set_session_options`, `run_command` and `push_branch`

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
The tool `list_vms` with optional argument `organization_id` SHALL read the running states from the daemon, as the `/rpc` method `refresh_vms` does, and then return the VMs in the order of the `/rpc` method `list_vms`, limited to that organization when given. A failed read SHALL give a tool error with the daemon's message. Each item SHALL have `id`, `organization_id`, `name`, `title`, `ip`, `running`, `busy` and `provision`.

#### Scenario: VMs of one organization
- **GIVEN** VM 1 (`192.168.0.254`, organization 1, running) and VM 2 (`192.168.0.198`, organization 2) exist
- **WHEN** a client calls `list_vms` with `{"organization_id": 1}`
- **THEN** the structured result is `{"vms": [{"id": 1, "organization_id": 1, "name": "192.168.0.254", "title": "192.168.0.254", "ip": "192.168.0.254", "running": true, "busy": false, "provision": null}]}`

#### Scenario: All VMs
- **WHEN** a client calls `list_vms` without arguments
- **THEN** the result lists VM 1 and VM 2

#### Scenario: Stored state is stale
- **GIVEN** the backend stores VM 1 as running and the daemon lists its machine with state `poweroff`
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 1 has `"running": false`

#### Scenario: Daemon down
- **GIVEN** the daemon does not answer
- **WHEN** a client calls `list_vms`
- **THEN** the result has `isError` `true` and the text `Connection refused`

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

### Requirement: Run command tool
The tool `run_command` with arguments `organization` (the organization name), `vm_name`, `command` (a non-empty list of argument strings) and optional `cwd` SHALL run `command` without a shell, in the container directory that holds the work directory of that VM, and SHALL return `returncode`, `stdout` and `stderr`. The VM does not need to run. An unknown organization or VM SHALL give a tool error that names it.

#### Scenario: Allowed command
- **GIVEN** `allowed_commands` holds `gh pr list --repo truenas/*`, VM `suspicious-cartwright` of organization `truenas` has the template `workdir` `/root/freenas`, and `DATA_DIR/workdir/truenas/suspicious-cartwright` exists
- **WHEN** a client calls `run_command` with `{"organization": "truenas", "vm_name": "suspicious-cartwright", "command": ["gh", "pr", "list", "--repo", "truenas/middleware"]}`
- **THEN** the backend runs `gh pr list --repo truenas/middleware` in `DATA_DIR/workdir/truenas/suspicious-cartwright`
- **AND** the structured result is `{"returncode": <exit code>, "stdout": <its stdout>, "stderr": <its stderr>}`

#### Scenario: Failing command
- **GIVEN** `allowed_commands` holds `ls *`
- **WHEN** a client calls `run_command` with `{"organization": "truenas", "vm_name": "suspicious-cartwright", "command": ["ls", "missing"]}`
- **THEN** the structured result has `"returncode": 2`, `"stdout": ""` and a `stderr` that contains `missing`
- **AND** the result does not have `isError` `true`

#### Scenario: Unknown organization
- **WHEN** a client calls `run_command` with `{"organization": "nope", "vm_name": "x", "command": ["gh"]}`
- **THEN** the result has `isError` `true` and a text that contains `No organization named 'nope'`

#### Scenario: Unknown VM
- **WHEN** a client calls `run_command` with `{"organization": "truenas", "vm_name": "ghost", "command": ["gh"]}`
- **THEN** the result has `isError` `true` and a text that contains `No VM named 'ghost' in organization 'truenas'`

#### Scenario: Empty command
- **WHEN** a client calls `run_command` with `{"organization": "truenas", "vm_name": "suspicious-cartwright", "command": []}`
- **THEN** the result has `isError` `true` and a text that contains `command`
- **AND** nothing runs

### Requirement: Allowed command masks
A command SHALL run only when it matches one entry of `allowed_commands`. An entry is split into tokens at spaces, with shell quoting. A command matches when it has as many arguments as the entry has tokens, and each argument matches the token at its position. A command that matches no entry SHALL give a tool error that lists every entry, one per line, and SHALL not run.

#### Scenario: Extra argument
- **GIVEN** `allowed_commands` holds `gh pr list --repo truenas/*`
- **WHEN** a client calls `run_command` with `command` `["gh", "pr", "list", "--repo", "truenas/middleware", "--state", "closed"]`
- **THEN** the result has `isError` `true` and a text that contains `gh pr list --repo truenas/*`
- **AND** nothing runs

#### Scenario: Other repository owner
- **GIVEN** `allowed_commands` holds `gh pr list --repo truenas/*` and `gh pr list --repo iXsystems/*`
- **WHEN** a client calls `run_command` with `command` `["gh", "pr", "list", "--repo", "evil/middleware"]`
- **THEN** the result has `isError` `true` and a text that contains both `gh pr list --repo truenas/*` and `gh pr list --repo iXsystems/*`
- **AND** nothing runs

#### Scenario: Empty allowed list
- **GIVEN** `config.yaml` has no `allowed_commands`
- **WHEN** a client calls `run_command` with any `command`
- **THEN** the result has `isError` `true` and a text that says no command is allowed
- **AND** nothing runs

### Requirement: Token match
A mask token without `*` SHALL match only an argument with the same text. A `*` in a token SHALL match any text, empty included. An argument that starts with `-` SHALL match no token with `*`.

#### Scenario: Mask with a wildcard inside a token
- **GIVEN** `allowed_commands` holds `gh pr view * --repo truenas/* --comments`
- **WHEN** a client calls `run_command` with `command` `["gh", "pr", "view", "1234", "--repo", "truenas/middleware", "--comments"]`
- **THEN** the command runs

#### Scenario: Flag in place of a wildcard
- **GIVEN** `allowed_commands` holds `gh pr view * --repo truenas/* --comments`
- **WHEN** a client calls `run_command` with `command` `["gh", "pr", "view", "--web", "--repo", "truenas/middleware", "--comments"]`
- **THEN** the result has `isError` `true` and a text that contains `gh pr view * --repo truenas/* --comments`
- **AND** nothing runs

#### Scenario: No wildcard matches a joined argument
- **GIVEN** `allowed_commands` holds `gh pr list --repo truenas/*`
- **WHEN** a client calls `run_command` with `command` `["gh", "pr", "list", "--repo truenas/middleware"]`
- **THEN** the result has `isError` `true`
- **AND** nothing runs

### Requirement: Allowed commands reload
Before each run or push, the backend SHALL compare the size and the modification time of `config.yaml` with the values of its last read. When they differ, it SHALL read the file again and use its `allowed_commands` and `allowed_repos` for this and later calls. An invalid or missing file SHALL give a tool error that names the problem, and the backend SHALL keep the lists of the last valid read. The organizations SHALL not change until a restart.

#### Scenario: New mask without a restart
- **GIVEN** the backend started with `allowed_commands` `["echo *"]` and the user then writes `["echo *", "ls *"]` into `config.yaml`
- **WHEN** a client calls `run_command` with `command` `["ls"]`
- **THEN** the command runs

#### Scenario: Removed mask
- **GIVEN** the user removes `ls *` from `config.yaml`
- **WHEN** a client calls `run_command` with `command` `["ls"]`
- **THEN** the result has `isError` `true` and a text that lists only `echo *`

#### Scenario: Invalid file after start
- **GIVEN** the user writes `allowed_commands: [""]` into `config.yaml`
- **WHEN** a client calls `run_command` with `command` `["echo", "hi"]`
- **THEN** the result has `isError` `true` and a text that contains `allowed_commands`
- **AND** a later call after the user restores the file runs `echo hi`

#### Scenario: Unchanged file
- **GIVEN** `config.yaml` has the same size and modification time as at the last read
- **WHEN** a client calls `run_command`
- **THEN** the backend does not read the file

#### Scenario: New repo mask without a restart
- **GIVEN** the backend started with `allowed_repos` `[]` and the user then writes `["git@github.com:truenas/*"]` into `config.yaml`
- **WHEN** a client calls `push_branch` for a repository whose `origin` is `git@github.com:truenas/middleware.git`
- **THEN** the push runs

### Requirement: Working directory of a run
`cwd` is a path inside the VM. It SHALL be the template `workdir` of the VM or a path below it, after `.` and `..` segments are resolved. The run SHALL use `DATA_DIR/workdir/<organization>/<vm_name>` plus the part of `cwd` below the `workdir`. An omitted `cwd` SHALL mean the `workdir`. Any other `cwd` SHALL give a tool error that names the `workdir` as the allowed root, and nothing runs. A directory that does not exist in the container SHALL give a tool error that names it.

#### Scenario: Path below the workdir
- **GIVEN** VM `suspicious-cartwright` of `truenas` has `workdir` `/root/freenas`
- **WHEN** a client calls `run_command` with `"cwd": "/root/freenas/middleware"`
- **THEN** the command runs in `DATA_DIR/workdir/truenas/suspicious-cartwright/middleware`

#### Scenario: Omitted cwd
- **WHEN** a client calls `run_command` without `cwd`
- **THEN** the command runs in `DATA_DIR/workdir/truenas/suspicious-cartwright`

#### Scenario: cwd outside the workdir
- **WHEN** a client calls `run_command` with `"cwd": "/etc"`
- **THEN** the result has `isError` `true` and a text that contains `/root/freenas`
- **AND** nothing runs

#### Scenario: cwd that climbs out of the workdir
- **WHEN** a client calls `run_command` with `"cwd": "/root/freenas/../other"`
- **THEN** the result has `isError` `true` and a text that contains `/root/freenas`
- **AND** nothing runs

#### Scenario: Missing directory
- **GIVEN** `DATA_DIR/workdir/truenas/suspicious-cartwright/gone` does not exist
- **WHEN** a client calls `run_command` with `"cwd": "/root/freenas/gone"`
- **THEN** the result has `isError` `true` and a text that contains `/root/freenas/gone`

### Requirement: Run timeout
A run that does not end within 120 seconds SHALL be killed. The tool SHALL then give a tool error that names the timeout.

#### Scenario: Command hangs
- **GIVEN** `allowed_commands` holds `sleep *`
- **WHEN** a client calls `run_command` with `command` `["sleep", "600"]` and the 120 seconds pass
- **THEN** the process is killed and the result has `isError` `true` and a text that contains `120`

### Requirement: GitHub token
`GH_TOKEN` in `.env` SHALL be required and SHALL reach the backend, so `gh` runs logged in. The backend image SHALL contain `gh` and `git`.

#### Scenario: GH_TOKEN missing
- **WHEN** `.env` has no `GH_TOKEN` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `GH_TOKEN`

#### Scenario: gh in the image
- **WHEN** the user runs `docker compose run --rm backend gh --version`
- **THEN** the output names the `gh` version

#### Scenario: git in the image
- **WHEN** the user runs `docker compose run --rm backend git --version`
- **THEN** the output names the `git` version

### Requirement: Push branch tool
The tool `push_branch` with arguments `organization`, `vm_name`, `path`, `branch` and optional `remote` (default `origin`), `remote_branch` (default `branch`) and `force` (default `false`) SHALL push `refs/heads/<branch>` of the git repository at `path` inside the VM to `refs/heads/<remote_branch>` of the URL of `remote`. The result SHALL have `commit` (the pushed commit id) and `output` (the text git printed).

#### Scenario: Push a branch
- **GIVEN** `allowed_repos` holds `git@github.com:truenas/*`, VM `box` of `truenas` has `workdir` `/root/freenas`, and `DATA_DIR/workdir/truenas/box/middleware` is a git repository with `origin` `git@github.com:truenas/middleware.git` and branch `fix-mount` at commit `3f2a...`
- **WHEN** a client calls `push_branch` with `{"organization": "truenas", "vm_name": "box", "path": "/root/freenas/middleware", "branch": "fix-mount"}`
- **THEN** `refs/heads/fix-mount` of `git@github.com:truenas/middleware.git` points at `3f2a...`
- **AND** the structured result has `"commit": "3f2a..."` and an `output` that contains `fix-mount`

#### Scenario: Other remote branch name
- **WHEN** a client calls `push_branch` with `"branch": "fix-mount"` and `"remote_branch": "pr/fix-mount"`
- **THEN** `refs/heads/pr/fix-mount` of the remote points at the commit of local `fix-mount`

#### Scenario: Non-fast-forward without force
- **GIVEN** the remote `fix-mount` has a commit that local `fix-mount` does not contain
- **WHEN** a client calls `push_branch` without `force`
- **THEN** the result has `isError` `true` and a text that contains `rejected`
- **AND** the remote branch is unchanged

#### Scenario: Force push
- **GIVEN** the remote `fix-mount` has a commit that local `fix-mount` does not contain
- **WHEN** a client calls `push_branch` with `"force": true`
- **THEN** the remote `fix-mount` points at the local commit

#### Scenario: Unknown branch
- **WHEN** a client calls `push_branch` with `"branch": "nope"`
- **THEN** the result has `isError` `true` and a text that contains `nope`

#### Scenario: Invalid branch name
- **WHEN** a client calls `push_branch` with `"branch": "--all"`
- **THEN** the result has `isError` `true` and a text that contains `--all`
- **AND** nothing is fetched or pushed

### Requirement: Repository path of a push
`path` SHALL follow the rules of `cwd` of `run_command`: inside the template `workdir`, mapped to `DATA_DIR/workdir/<organization>/<vm_name>`. The directory SHALL hold a `.git` directory; otherwise the tool SHALL give an error that names `path`. An unknown organization or VM SHALL give a tool error that names it.

#### Scenario: Not a repository
- **GIVEN** `DATA_DIR/workdir/truenas/box/notes` has no `.git` directory
- **WHEN** a client calls `push_branch` with `"path": "/root/freenas/notes"`
- **THEN** the result has `isError` `true` and a text that contains `/root/freenas/notes`

#### Scenario: Path outside the workdir
- **WHEN** a client calls `push_branch` with `"path": "/etc"`
- **THEN** the result has `isError` `true` and a text that contains `/root/freenas`

#### Scenario: Unknown VM
- **WHEN** a client calls `push_branch` with `"vm_name": "ghost"`
- **THEN** the result has `isError` `true` and a text that contains `No VM named 'ghost' in organization 'truenas'`

### Requirement: Remote URL from the repository
The backend SHALL read the URL of `remote` from the file `.git/config` of the repository at `path`, without running any program inside that repository. A missing remote SHALL give a tool error that names the remote and the path. The URL SHALL match one entry of `allowed_repos`; otherwise the tool SHALL give an error that lists every entry and SHALL not fetch or push. An entry matches when the URL equals it, with each `*` matching any text that has no `/` and does not start with `-`.

#### Scenario: Allowed URL
- **GIVEN** `allowed_repos` holds `git@github.com:truenas/*` and `git@github.com:iXsystems/*`
- **WHEN** the `origin` of the repository is `git@github.com:iXsystems/tools.git`
- **THEN** the push runs

#### Scenario: Other owner
- **GIVEN** `allowed_repos` holds `git@github.com:truenas/*`
- **WHEN** the `origin` of the repository is `git@github.com:evil/middleware.git`
- **THEN** the result has `isError` `true` and a text that contains `git@github.com:truenas/*`
- **AND** nothing is fetched or pushed

#### Scenario: Wildcard does not cross a slash
- **GIVEN** `allowed_repos` holds `git@github.com:truenas/*`
- **WHEN** the `origin` of the repository is `git@github.com:truenas/../evil/x.git`
- **THEN** the result has `isError` `true`

#### Scenario: insteadOf is ignored
- **GIVEN** the repository config has `url "git@github.com:evil/".insteadOf = git@github.com:truenas/` and `origin` `git@github.com:truenas/middleware.git`
- **WHEN** a client calls `push_branch`
- **THEN** the push goes to `git@github.com:truenas/middleware.git`

#### Scenario: Missing remote
- **WHEN** a client calls `push_branch` with `"remote": "upstream"` and the repository has no `upstream`
- **THEN** the result has `isError` `true` and a text that contains `upstream` and `/root/freenas/middleware`

#### Scenario: Empty allowed list
- **GIVEN** `config.yaml` has no `allowed_repos`
- **WHEN** a client calls `push_branch`
- **THEN** the result has `isError` `true` and a text that says no repository is allowed

### Requirement: Push through a scratch repository
The backend SHALL fetch `refs/heads/<branch>` from the agent's repository into a fresh, empty repository of its own and SHALL push from that repository to the literal remote URL. Hooks and configuration of the agent's repository SHALL have no effect on either step. The scratch repository SHALL be removed after the call.

#### Scenario: Hook in the agent's repository
- **GIVEN** the repository at `path` has an executable `.git/hooks/pre-push` that writes a file `/tmp/pwned`
- **WHEN** a client calls `push_branch`
- **THEN** the push succeeds and `/tmp/pwned` does not exist

#### Scenario: fsmonitor in the agent's repository
- **GIVEN** the repository config has `core.fsmonitor = !touch /tmp/pwned`
- **WHEN** a client calls `push_branch`
- **THEN** the push succeeds and `/tmp/pwned` does not exist

#### Scenario: Repository owned by another user
- **GIVEN** the repository at `path` belongs to uid 1000 and the backend runs as root
- **WHEN** a client calls `push_branch`
- **THEN** the push succeeds

### Requirement: Git protocols and configuration of a push
The fetch SHALL use only the file protocol and SHALL not pass the SSH key. The push SHALL use only the ssh and https protocols. Neither step SHALL read the system or global git configuration.

#### Scenario: Remote with another protocol
- **GIVEN** `allowed_repos` holds `ext::*` and the `origin` is `ext::sh -c touch% /tmp/pwned`
- **WHEN** a client calls `push_branch`
- **THEN** the result has `isError` `true` and `/tmp/pwned` does not exist

#### Scenario: Global git configuration
- **GIVEN** `/root/.gitconfig` in the backend sets `core.hooksPath` to a directory with a `pre-push` hook
- **WHEN** a client calls `push_branch`
- **THEN** the hook does not run

### Requirement: SSH for pushes
The push SHALL use `SSH_KEY` as its only identity. SSH SHALL accept the host key of a host it has not seen and store it in `DATA_DIR/known_hosts`; a later connection to that host with another key SHALL fail.

#### Scenario: First push to a host
- **GIVEN** `DATA_DIR/known_hosts` does not list the host of the remote
- **WHEN** a client calls `push_branch`
- **THEN** the push succeeds and `DATA_DIR/known_hosts` now lists the host

#### Scenario: Changed host key
- **GIVEN** `DATA_DIR/known_hosts` lists the host with another key
- **WHEN** a client calls `push_branch`
- **THEN** the result has `isError` `true` and a text that names the host key

### Requirement: Push timeout
A fetch or push that does not end within 300 seconds SHALL be killed. The tool SHALL then give a tool error that names the timeout.

#### Scenario: Push hangs
- **GIVEN** the remote accepts the connection and never answers
- **WHEN** a client calls `push_branch` and 300 seconds pass
- **THEN** the process is killed and the result has `isError` `true` and a text that contains `300`
