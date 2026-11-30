# Spec Delta

## MODIFIED Requirements

### Requirement: MCP endpoint
The backend SHALL serve an MCP server over streamable HTTP at the path `/mcp`. The frontend SHALL proxy `/mcp` to the backend, so the endpoint is `http://<host>:3081/mcp`.

#### Scenario: Initialize through the frontend
- **WHEN** an MCP client with a valid token sends `initialize` to `http://<host>:3081/mcp`
- **THEN** the server answers with its capabilities and the server name `vm-herd`

#### Scenario: Tool list
- **WHEN** a client calls `tools/list`
- **THEN** the result names exactly `list_organizations`, `list_templates`, `list_vms`, `create_vm`, `list_sessions`, `create_session`, `get_session_status`, `wait_for_session`, `read_message`, `send_message`, `set_session_options` and `run_command`

## ADDED Requirements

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
Before each run, the backend SHALL compare the size and the modification time of `config.yaml` with the values of its last read. When they differ, it SHALL read the file again and use its `allowed_commands` for this and later runs. An invalid or missing file SHALL give a tool error that names the problem, and the backend SHALL keep the list of the last valid read. The organizations SHALL not change until a restart.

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
