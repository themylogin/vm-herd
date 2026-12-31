# control-codeg Specification

## Purpose

Defines the codeg container on the workstation that controls the VMs: its settings, port, mounts, SSH login, agent settings, and the vm-herd MCP server that its Claude Code agents use.

## Requirements

### Requirement: Control codeg settings
`.env` SHALL require `CONTROL_CODEG_PORT` and `CONTROL_CODEG_DATA_DIR`. `CONTROL_CODEG_PORT` is a port of the workstation. `CONTROL_CODEG_DATA_DIR` is an absolute path on the workstation.

#### Scenario: Port missing
- **WHEN** `.env` has no `CONTROL_CODEG_PORT` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `CONTROL_CODEG_PORT`

#### Scenario: Data directory missing
- **WHEN** `.env` has no `CONTROL_CODEG_DATA_DIR` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `CONTROL_CODEG_DATA_DIR`

### Requirement: Control codeg service
Compose SHALL run the service `control-codeg-backend`. Its image SHALL hold the content of `contrib/codeg/codeg.tar` and `contrib/claude-agent-acp/claude-agent-acp.tar` at `/`, and the programs `node`, `ssh` and `git`. The service SHALL run `/opt/codeg/codeg-server` as `root` with `CODEG_TOKEN` set to `CODEG_BEARER` and `CODEG_STATIC_DIR` set to `/opt/codeg/web`. Compose SHALL restart the service after a crash.

#### Scenario: Workspace on the port
- **GIVEN** `.env` has `CONTROL_CODEG_PORT=3082` and `CODEG_BEARER=secret`
- **WHEN** the user runs `docker compose up -d --build`
- **THEN** `http://localhost:3082/` shows the codeg workspace
- **AND** `POST http://localhost:3082/api/health` with `Authorization: Bearer secret` answers with status 200 and `"version":"0.42.0"`

#### Scenario: Wrong token
- **GIVEN** `CODEG_BEARER` is `secret`
- **WHEN** a client in the Compose network sends `POST http://control-codeg:3080/api/health` with `Authorization: Bearer other`
- **THEN** codeg rejects the request

#### Scenario: New archive
- **GIVEN** the user replaced `contrib/codeg/codeg.tar` with a newer build
- **WHEN** the user runs `docker compose up -d --build`
- **THEN** the control codeg runs the new build

#### Scenario: Server crashes
- **WHEN** `codeg-server` exits with an error in the `control-codeg-backend` container
- **THEN** Compose starts the container again

### Requirement: Claude directory in the control codeg
Compose SHALL mount `CLAUDE_DIR` read-write at `/root/.claude` in the `control-codeg-backend` container. The VMs and the control codeg SHALL see the same files there.

#### Scenario: Shared login
- **GIVEN** a VM agent logged in to Claude, so `CLAUDE_DIR` holds the credentials
- **WHEN** the user starts a `claude_code` chat in the control codeg
- **THEN** the chat runs without a new login

#### Scenario: Shared history
- **WHEN** a chat in the control codeg ends a turn
- **THEN** its session file is under `CLAUDE_DIR/projects` on the workstation

### Requirement: Control codeg data directory
Compose SHALL mount `CONTROL_CODEG_DATA_DIR` read-write at `/root` in the `control-codeg-backend` container. The codeg database, `/root/.claude.json` and every other file that codeg or Claude Code write under `/root` SHALL stay in `CONTROL_CODEG_DATA_DIR`, except the files under `/root/.claude`.

#### Scenario: Database on the workstation
- **WHEN** the control codeg runs for the first time
- **THEN** `CONTROL_CODEG_DATA_DIR/.local/share/codeg/codeg.db` exists on the workstation

#### Scenario: State survives a rebuild
- **GIVEN** the user opened the folder `/root/work` and started a chat in the control codeg
- **WHEN** the user runs `docker compose up -d --build --force-recreate control-codeg-backend`
- **THEN** the control codeg shows the folder and the chat

### Requirement: Control codeg SSH login
`ssh` as `root` in the `control-codeg-backend` container SHALL use the keys in `/root/.ssh`, which is `CONTROL_CODEG_DATA_DIR/.ssh` on the workstation. Compose SHALL mount no key file into the container.

#### Scenario: Login to a provisioned VM
- **GIVEN** the user put a key pair at `CONTROL_CODEG_DATA_DIR/.ssh/id_rsa` with mode `0600` and `CONTROL_CODEG_DATA_DIR/.ssh/id_rsa.pub`
- **AND** a provision run ended with success on the VM at `192.168.0.42`
- **WHEN** an agent of the control codeg runs `ssh root@192.168.0.42 true`
- **THEN** the command logs in with the key and exits with status 0

#### Scenario: No key in the data directory
- **GIVEN** `CONTROL_CODEG_DATA_DIR/.ssh` holds no private key
- **WHEN** the user runs `docker compose up -d`
- **THEN** the control codeg starts
- **AND** `ssh root@192.168.0.42 true` in the container fails

### Requirement: vm-herd MCP server in the control codeg
Each start of the `control-codeg-backend` container SHALL register the vm-herd MCP server for Claude Code in `/root/.claude.json`, under the name `vm-herd`, before codeg starts. The entry SHALL use streamable HTTP to `/mcp` of the backend and SHALL send `Authorization: Bearer <MCP_BEARER>`. The start SHALL not change `CLAUDE_DIR/settings.json`.

#### Scenario: Agent sees the tools
- **WHEN** the user starts a `claude_code` chat in the control codeg
- **THEN** the agent offers the tools of the vm-herd MCP server, such as `list_vms`
- **AND** a call of `list_organizations` returns the organizations of `config.yaml`

#### Scenario: codeg lists the server
- **WHEN** a client sends `POST /api/mcp_scan_local` to the control codeg
- **THEN** the answer holds the server `vm-herd` for the app `claude_code`

#### Scenario: New token
- **GIVEN** the control codeg registered `vm-herd` with the token `old`
- **WHEN** the user sets `MCP_BEARER=new` and runs `docker compose up -d`
- **THEN** `/root/.claude.json` holds one `vm-herd` entry, with `Authorization: Bearer new`

#### Scenario: Shared settings unchanged
- **GIVEN** `CLAUDE_DIR/settings.json` has no `enabledPlugins` key
- **WHEN** the control codeg starts
- **THEN** `CLAUDE_DIR/settings.json` has no `enabledPlugins` key

### Requirement: Bypass permissions in the control codeg
The `control-codeg-backend` image SHALL hold `/etc/claude-code/managed-settings.json` with `permissions.defaultMode` set to `bypassPermissions` and no other setting. The file SHALL belong to `root` with mode `0644`.

#### Scenario: New chat
- **WHEN** the user opens a new `claude_code` chat in the control codeg
- **THEN** the mode picker of the chat shows "Bypass permissions"
- **AND** the agent calls the vm-herd MCP tools without a permission request

#### Scenario: Shared directory unchanged
- **GIVEN** `CLAUDE_DIR/settings.json` has no `permissions` key
- **WHEN** the control codeg starts
- **THEN** `CLAUDE_DIR/settings.json` has no `permissions` key

### Requirement: claude_code agent settings in the control codeg
Each `docker compose up` SHALL set the environment of the codeg agent `claude_code` in the control codeg to `CLAUDE_CODE_ATTRIBUTION_HEADER=0`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, `CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS=1`, `IS_SANDBOX=1` and keep the agent enabled. It SHALL write only when codeg shows a different environment. When the agent has no installed version, it SHALL ask codeg to detect the version.

#### Scenario: Fresh data directory
- **GIVEN** `CONTROL_CODEG_DATA_DIR` is empty
- **WHEN** the user runs `docker compose up -d`
- **THEN** the control codeg lists `claude_code` as enabled with the four environment variables
- **AND** it lists the installed version of `claude_code`, `0.100.0` for the current archive

#### Scenario: Settings already set
- **GIVEN** the control codeg lists `claude_code` with the four environment variables and an installed version
- **WHEN** the user runs `docker compose up -d` again
- **THEN** the setup reports no change

#### Scenario: User changed the environment
- **GIVEN** the user removed `IS_SANDBOX` from the `claude_code` environment in the control codeg settings
- **WHEN** the user runs `docker compose up -d`
- **THEN** the control codeg lists the four variables again

#### Scenario: Server does not answer
- **GIVEN** `codeg-server` in the control codeg exits at start
- **WHEN** 60 seconds pass without an answer from `/api/health`
- **THEN** the setup fails and its output names the health URL
### Requirement: Control codeg front service
Compose SHALL run the service `control-codeg`. It SHALL listen on port 3080 in the Compose network and on port 3081, and Compose SHALL publish `CONTROL_CODEG_PORT` on port 3081. It SHALL forward every request on both ports to codeg in `control-codeg-backend`, WebSocket upgrades included. On port 3080 it SHALL forward each request unchanged. Compose SHALL restart the service after a crash.

#### Scenario: Backend polls the control codeg
- **WHEN** a polling cycle of the backend sends `list_opened_tabs` to `http://control-codeg:3080`
- **THEN** codeg in `control-codeg-backend` answers it

#### Scenario: Live chat in the browser
- **GIVEN** the user opened `http://localhost:3082/` with `CONTROL_CODEG_PORT=3082`
- **WHEN** an agent of the control codeg streams its answer
- **THEN** the chat shows the answer while the agent writes it

#### Scenario: codeg restarted
- **GIVEN** the `control-codeg-backend` container restarted after a crash
- **WHEN** the user reloads `http://localhost:3082/`
- **THEN** the page shows the codeg workspace

### Requirement: Control codeg published port
Compose SHALL build `control-codeg` with `CODEG_BEARER` as a build argument. On port 3081, the service SHALL set the `Authorization` header of each request to `Bearer <CODEG_BEARER>`, whatever the request carried. It SHALL answer 403 and forward nothing when `Host` is not `localhost` or an IPv4 address, each with an optional port. It SHALL also answer 403 when `Origin` is present and is not `http://<Host>`.

#### Scenario: Control tab without a token
- **GIVEN** `CONTROL_CODEG_URL` is `http://192.168.0.3:3082` and the browser holds no codeg token for it
- **WHEN** the user clicks the Control tab
- **THEN** the iframe shows the codeg workspace and asks for no token

#### Scenario: Local browser without a token
- **GIVEN** `CONTROL_CODEG_PORT` is `3082` and the browser holds no codeg token for `http://localhost:3082`
- **WHEN** the user opens `http://localhost:3082/`
- **THEN** the page shows the codeg workspace and asks for no token

#### Scenario: Wrong token replaced
- **GIVEN** `CODEG_BEARER` is `secret`
- **WHEN** a client sends `POST http://localhost:3082/api/health` with `Authorization: Bearer other`
- **THEN** codeg answers with status 200

#### Scenario: Page on another site
- **GIVEN** the user opened a page on `http://evil.example.test`
- **WHEN** that page sends `POST http://192.168.0.3:3082/api/health` or opens a WebSocket to `ws://192.168.0.3:3082/ws/events`
- **THEN** the service answers with status 403 and codeg gets no request

#### Scenario: Host name in the request
- **WHEN** a request to `192.168.0.3:3082` carries `Host: desktop.example.test:3082`
- **THEN** the service answers with status 403 and codeg gets no request

#### Scenario: Token change
- **GIVEN** the user changed `CODEG_BEARER` in `.env`
- **WHEN** the user runs `docker compose up -d --build`
- **THEN** `POST http://localhost:3082/api/health` without a token answers with status 200

### Requirement: Control codeg networks
`control-codeg-backend`, `control-codeg` and the backend SHALL share the internal network `control-codeg`. The only other network of `control-codeg-backend` SHALL be the bridge `control-codeg-outside`, which no other service uses. No port of `control-codeg-backend` SHALL be published. When `compose.override.yaml` redefines `control-codeg-outside`, codeg traffic SHALL leave through it, and the workspace, polling and MCP SHALL keep working.

#### Scenario: Internet without an override
- **GIVEN** `compose.override.yaml` does not exist
- **WHEN** an agent of the control codeg runs `git ls-remote https://github.com/git/git HEAD`
- **THEN** the command prints the commit of `HEAD`

#### Scenario: Traffic through a VLAN
- **GIVEN** `compose.override.yaml` redefines `control-codeg-outside` as an ipvlan network in L2 mode on `enp3s0.30` with the gateway `192.168.3.1`, and gives codeg the address `192.168.3.254` in it
- **WHEN** the user runs `docker compose up -d`
- **THEN** `control-codeg-backend` is on `control-codeg` and `control-codeg-outside` only
- **AND** its default route goes through `192.168.3.1`
- **AND** `192.168.0.1` sees requests of codeg from `192.168.3.254`, not from the workstation
- **AND** `curl 192.168.3.2:3080` from codeg reaches a VM that is bridged onto `enp3s0.30`
- **AND** `http://localhost:3082/` shows the codeg workspace
- **AND** a call of `list_organizations` by an agent of the control codeg returns the organizations of `config.yaml`
