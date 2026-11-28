# Spec Delta

## ADDED Requirements

### Requirement: Control codeg polling
In each polling cycle, the backend SHALL also check the control codeg at `http://control-codeg:3080` in the Compose network, with `CODEG_BEARER`. It SHALL not use `CONTROL_CODEG_URL` for this. The busy rule of a VM SHALL apply to the control codeg. A failed request SHALL make it not busy.

#### Scenario: Control codeg starts work
- **GIVEN** the control codeg is not busy
- **WHEN** one of its open codeg tabs changes to `in_progress`
- **THEN** the backend reports the control codeg as busy within 5 seconds

#### Scenario: Request goes inside the Compose network
- **GIVEN** `CONTROL_CODEG_URL` is `http://192.168.0.3:3082`
- **WHEN** a polling cycle runs
- **THEN** the backend sends its codeg requests for the control codeg to `http://control-codeg:3080`
- **AND** it sends no request to `http://192.168.0.3:3082`

#### Scenario: Control codeg down
- **GIVEN** the `control-codeg` container is stopped
- **WHEN** a polling cycle runs
- **THEN** the control codeg is not busy
- **AND** the polling of the VMs goes on
