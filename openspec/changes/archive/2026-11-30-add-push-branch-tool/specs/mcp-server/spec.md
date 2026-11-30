# Spec Delta

## MODIFIED Requirements

### Requirement: MCP endpoint
The backend SHALL serve an MCP server over streamable HTTP at the path `/mcp`. The frontend SHALL proxy `/mcp` to the backend, so the endpoint is `http://<host>:3081/mcp`.

#### Scenario: Initialize through the frontend
- **WHEN** an MCP client with a valid token sends `initialize` to `http://<host>:3081/mcp`
- **THEN** the server answers with its capabilities and the server name `vm-herd`

#### Scenario: Tool list
- **WHEN** a client calls `tools/list`
- **THEN** the result names exactly `list_organizations`, `list_templates`, `list_vms`, `create_vm`, `list_sessions`, `create_session`, `get_session_status`, `wait_for_session`, `read_message`, `send_message`, `set_session_options`, `run_command` and `push_branch`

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

## ADDED Requirements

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
