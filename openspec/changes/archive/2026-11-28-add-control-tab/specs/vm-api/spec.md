# Spec Delta

## ADDED Requirements

### Requirement: Control codeg URL
`.env` SHALL require `CONTROL_CODEG_URL`. It is the address of the control codeg as the browser sees it, for example `http://192.168.0.3:3082`. Compose SHALL pass it to the backend.

#### Scenario: URL missing
- **WHEN** `.env` has no `CONTROL_CODEG_URL` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `CONTROL_CODEG_URL`

### Requirement: Get control
The method `get_control` without params SHALL return `{"url": <CONTROL_CODEG_URL>, "busy": <bool>}`. `busy` SHALL be the busy state of the control codeg.

#### Scenario: Idle control codeg
- **GIVEN** `CONTROL_CODEG_URL` is `http://192.168.0.3:3082` and the control codeg is not busy
- **WHEN** a client calls `get_control`
- **THEN** the result is `{"url": "http://192.168.0.3:3082", "busy": false}`

### Requirement: Control change notification
When the busy state of the control codeg changes, the backend SHALL send `control_updated` with params `{"busy": <bool>}` to every connected client. It SHALL send nothing while the state stays the same.

#### Scenario: Control codeg starts work
- **GIVEN** two clients are connected and the control codeg is not busy
- **WHEN** the control codeg becomes busy
- **THEN** both clients receive `control_updated` with `{"busy": true}`

#### Scenario: No change
- **GIVEN** the control codeg is busy
- **WHEN** the next polling cycle finds it busy again
- **THEN** no client receives `control_updated`
