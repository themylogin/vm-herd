# Spec Delta

## MODIFIED Requirements

### Requirement: Contrib directory
The repository SHALL hold a `contrib` directory with `codeg/codeg.tar` and `claude-agent-acp/claude-agent-acp.tar`, next to the playbook that builds each archive, and the Caddy binary `caddy/caddy`. git SHALL ignore the archives and the binary. Compose SHALL mount `contrib` read-only into the backend container at `/app/contrib`, so the playbook at `/app/ansible/playbook.yml` finds them at `../contrib` in the image as in the repository.

#### Scenario: Archives in the container
- **GIVEN** `contrib/codeg/codeg.tar` exists on the workstation
- **WHEN** the backend container runs
- **THEN** it reads `/app/contrib/codeg/codeg.tar` and cannot write it

#### Scenario: Archives stay out of git
- **GIVEN** `contrib/codeg/codeg.tar`, `contrib/claude-agent-acp/claude-agent-acp.tar` and `contrib/caddy/caddy` exist
- **WHEN** the user runs `git status`
- **THEN** none of the three files is listed

#### Scenario: Archive missing
- **GIVEN** `contrib/claude-agent-acp/claude-agent-acp.tar` does not exist
- **WHEN** a run starts
- **THEN** the run fails and its output names `claude-agent-acp.tar`

#### Scenario: Caddy binary missing
- **GIVEN** `contrib/caddy/caddy` does not exist
- **WHEN** a run starts
- **THEN** the run fails and its output names `contrib/caddy/caddy`

### Requirement: codeg server unit
The playbook SHALL write `/etc/systemd/system/codeg-server.service` after the archives. The unit SHALL run `/opt/codeg/codeg-server` with `CODEG_TOKEN` set to `CODEG_BEARER`, `CODEG_STATIC_DIR` set to `/opt/codeg/web` and `CODEG_BRIDGE_PORTS` set to `3082-3091`. It SHALL start with `multi-user.target`, restart always after 5 seconds, and set `StartLimitIntervalSec=0`. On a VM without `middlewared.service`, the unit SHALL want and order itself after `network-online.target` and order itself after `remote-fs.target`. It SHALL not require the mount units, because `RequiresMountsFor` starts a mount unit directly at boot and bypasses the automount; when the network is not up yet, the mount fails and the server never starts. The first access from the server triggers the automount. On a VM with `/usr/lib/systemd/system/middlewared.service`, the unit SHALL order itself after the work directory mount unit without requiring it, and SHALL require the `/root/.claude` mount. The playbook SHALL enable and start the unit, and SHALL restart it when the unit file or an archive changed.

#### Scenario: Unit after a run
- **GIVEN** `CODEG_BEARER` is `secret` and `workdir` is `/root/work` on a VM without `middlewared.service`
- **WHEN** a run ends with success
- **THEN** `systemctl is-active codeg-server` prints `active` on the VM
- **AND** `systemctl is-enabled codeg-server` prints `enabled`
- **AND** the unit holds `ExecStart=/opt/codeg/codeg-server`, `CODEG_TOKEN=secret`, `CODEG_STATIC_DIR=/opt/codeg/web`, `CODEG_BRIDGE_PORTS=3082-3091`, `Wants=network-online.target` and `After=network-online.target remote-fs.target`
- **AND** the unit holds no `RequiresMountsFor`

#### Scenario: Unit after a run on a TrueNAS VM
- **GIVEN** `workdir` is `/root/work` on a VM with `/usr/lib/systemd/system/middlewared.service`
- **WHEN** a run ends with success
- **THEN** the unit holds `After=network.target root-work.mount` and `RequiresMountsFor=/root/.claude`

#### Scenario: Server comes back after a crash
- **WHEN** the codeg server exits with an error on a running VM
- **THEN** systemd starts it again after 5 seconds, however often it crashes

#### Scenario: Server starts at boot
- **WHEN** the VM reboots
- **THEN** the codeg server runs with no action by the user
- **AND** the VM tab shows the codeg workspace once the backend knows the IP

#### Scenario: New archive restarts the server
- **GIVEN** the codeg server runs on the VM
- **WHEN** a run unpacks a changed `codeg.tar`
- **THEN** the run restarts `codeg-server.service`

#### Scenario: Token with special characters
- **GIVEN** `CODEG_BEARER` contains `"`, `\` or `%`
- **WHEN** a run ends with success
- **THEN** `systemctl show -p Environment codeg-server` shows the exact token

#### Scenario: Dev server bridge stays off the Caddy port
- **GIVEN** Caddy listens on port 3081 of the VM
- **WHEN** an agent starts a dev server on port 3000 and the user opens it in the codeg browser
- **THEN** codeg serves it on a port from 3082 to 3091
- **AND** codeg binds nothing on port 3081

## ADDED Requirements

### Requirement: codeg Caddy unit
After the codeg server unit, the playbook SHALL copy `contrib/caddy/caddy` to `/usr/local/bin/caddy` and write `/etc/systemd/system/codeg-caddy.service`. The unit SHALL run Caddy on port 3081 of every VM address, start with `multi-user.target`, restart always after 5 seconds, and set `StartLimitIntervalSec=0`. The playbook SHALL enable and start the unit. It SHALL restart the unit when the binary, the Caddy configuration or the unit file changed.

#### Scenario: Caddy after a run
- **WHEN** a run ends with success
- **THEN** `systemctl is-active codeg-caddy` prints `active` on the VM
- **AND** `systemctl is-enabled codeg-caddy` prints `enabled`
- **AND** Caddy listens on `0.0.0.0:3081`

#### Scenario: Second run
- **GIVEN** a run installed Caddy
- **WHEN** the same run executes again with an unchanged `contrib/caddy/caddy`
- **THEN** the Caddy tasks report no change

#### Scenario: New binary restarts Caddy
- **GIVEN** the user replaced `contrib/caddy/caddy` with another release
- **WHEN** the user clicks "Provision again"
- **THEN** the run restarts `codeg-caddy.service` with the new binary

#### Scenario: Caddy comes back after a crash
- **WHEN** Caddy exits with an error on a running VM
- **THEN** systemd starts it again after 5 seconds, however often it crashes

### Requirement: codeg Caddy requests
Caddy SHALL forward each request it admits to codeg on `127.0.0.1:3080`, WebSocket upgrades included. It SHALL set the `Authorization` header to `Bearer <CODEG_BEARER>`, whatever the request carried. It SHALL answer 403 and forward nothing when `Host` is not `localhost` or an IPv4 address, each with an optional port. It SHALL also answer 403 when `Origin` is present and is not `http://<Host>`.

#### Scenario: Workspace without a token
- **GIVEN** the browser holds no codeg token for `http://192.168.3.2:3081`
- **WHEN** the user opens `http://192.168.3.2:3081/workspace`
- **THEN** the page shows the codeg workspace and asks for no token

#### Scenario: Request without a token
- **WHEN** a client sends `POST http://192.168.3.2:3081/api/health` without `Authorization`
- **THEN** codeg answers with status 200

#### Scenario: Wrong token replaced
- **GIVEN** `CODEG_BEARER` is `secret`
- **WHEN** a client sends `POST http://192.168.3.2:3081/api/health` with `Authorization: Bearer other`
- **THEN** codeg answers with status 200

#### Scenario: Token with special characters
- **GIVEN** `CODEG_BEARER` contains `"`, `\` or `%`
- **WHEN** a client sends `POST http://192.168.3.2:3081/api/health` without `Authorization`
- **THEN** codeg answers with status 200

#### Scenario: Page on another site
- **GIVEN** the user opened a page on `http://evil.example.test`
- **WHEN** that page sends `POST http://192.168.3.2:3081/api/health` or opens a WebSocket to `ws://192.168.3.2:3081/ws/events`
- **THEN** Caddy answers with status 403 and codeg gets no request

#### Scenario: Host name in the request
- **WHEN** a request to `192.168.3.2:3081` carries `Host: evil.example.test:3081`
- **THEN** Caddy answers with status 403 and codeg gets no request

#### Scenario: Silent chat stays open
- **GIVEN** the user opened a chat through Caddy
- **WHEN** a tool call of the agent sends nothing for 10 minutes
- **THEN** the chat WebSocket stays open and shows the answer after the tool call

#### Scenario: codeg port keeps the token
- **WHEN** a client sends `POST http://192.168.3.2:3080/api/health` with `Authorization: Bearer other`
- **THEN** codeg rejects the request
