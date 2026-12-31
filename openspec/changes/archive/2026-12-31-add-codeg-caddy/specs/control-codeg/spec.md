# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
