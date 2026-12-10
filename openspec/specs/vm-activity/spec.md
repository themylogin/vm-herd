# vm-activity Specification

## Purpose

Defines when a VM counts as busy and how fast the backend notices a change. The UI indicator shows this state.

## Requirements

### Requirement: Busy rule
A VM SHALL be busy when at least one of its open codeg tabs has status `in_progress`, or when the live session of an open tab has a background task with state `running`. In every other case the VM SHALL be not busy. This includes a VM with no open tabs and a VM whose codeg request fails to connect or gets an error status. A request that times out while it waits for the answer SHALL leave the busy state as it is.

#### Scenario: One tab in progress
- **GIVEN** a VM has open tabs with statuses `in_progress` and `pending_review`
- **THEN** the VM is busy

#### Scenario: No tab in progress
- **GIVEN** a VM has open tabs with statuses `pending_review`, `completed` and `cancelled`
- **AND** no open tab has a running background task
- **THEN** the VM is not busy

#### Scenario: Background task after the turn
- **GIVEN** a VM has one open tab with status `pending_review`
- **AND** the live session of that tab has a background task with state `running`
- **THEN** the VM is busy

#### Scenario: Background task finished
- **GIVEN** a VM has one open tab with status `pending_review`
- **AND** the only background task of its live session has state `completed`
- **THEN** the VM is not busy

#### Scenario: No open tabs
- **GIVEN** a VM has no open codeg tabs
- **THEN** the VM is not busy

#### Scenario: VM down
- **GIVEN** the codeg request of a VM fails with a connection error
- **THEN** the VM is not busy

#### Scenario: Slow answer while busy
- **GIVEN** a running VM is busy
- **WHEN** a polling request to its codeg times out while it waits for the answer
- **THEN** the VM is still busy

### Requirement: Polling
The backend SHALL check every running VM with an `ip` in the `vm` table about every 2 seconds. It SHALL not call codeg for a VM whose `ip` is `null` or that is not running, and that VM SHALL be not busy. Only the backend SHALL call the codeg API.

#### Scenario: Tab starts work
- **GIVEN** a running VM is not busy
- **WHEN** one of its open codeg tabs changes to `in_progress`
- **THEN** the backend reports the VM as busy within 5 seconds

#### Scenario: VM added to the table
- **WHEN** a row with an `ip` is added to the `vm` table while the backend runs
- **AND** the VM is running
- **THEN** the backend checks that VM in the next cycle

#### Scenario: VM without IP
- **GIVEN** the table has a VM with `ip` `null`
- **WHEN** a polling cycle runs
- **THEN** the backend sends no codeg request for that VM
- **AND** the VM is not busy

#### Scenario: Stopped VM
- **GIVEN** the table has a VM with an `ip` that is not running
- **WHEN** a polling cycle runs
- **THEN** the backend sends no codeg request for that VM
- **AND** the VM is not busy

#### Scenario: Stopped while busy
- **GIVEN** a running VM is busy
- **WHEN** the user stops it
- **THEN** the VM is not busy without a further polling cycle

### Requirement: Control codeg polling
In each polling cycle, the backend SHALL also check the control codeg at `http://control-codeg:3080` in the Compose network, with `CODEG_BEARER`. It SHALL not use `CONTROL_CODEG_URL` for this. The busy rule of a VM SHALL apply to the control codeg. A request that fails to connect or gets an error status SHALL make it not busy. A request that times out while it waits for the answer SHALL leave its busy state as it is.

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

#### Scenario: Control codeg answers slowly
- **GIVEN** the control codeg is busy
- **WHEN** its polling request times out while it waits for the answer
- **THEN** the control codeg is still busy

### Requirement: Codeg reachable state
For each running VM with an `ip`, the backend SHALL remember whether the last polling request to its codeg succeeded. A request that fails to connect or gets an error status SHALL make the VM unreachable. A request that succeeds SHALL make it reachable. A request that times out while it waits for the answer SHALL leave the state as it is. A VM that is not running SHALL be unreachable.

#### Scenario: Connection refused
- **GIVEN** a running VM is reachable
- **WHEN** a polling request to its codeg fails with a connection error
- **THEN** the VM is unreachable

#### Scenario: Error status
- **GIVEN** a running VM is reachable
- **WHEN** its codeg answers a polling request with status `401`
- **THEN** the VM is unreachable

#### Scenario: Slow answer
- **GIVEN** a running VM is reachable and not busy
- **WHEN** a polling request to its codeg times out while it waits for the answer
- **THEN** the VM is still reachable
- **AND** the VM is not busy

#### Scenario: Stopped VM
- **GIVEN** a running VM is reachable
- **WHEN** the user stops it
- **THEN** the VM is unreachable without a further polling cycle

### Requirement: Codeg returns
When a polling request to the codeg of a VM succeeds and the VM was unreachable, the backend SHALL send the notification `codeg_reachable` with the id of that VM to every connected client. It SHALL send the notification once per return. The control codeg SHALL send no such notification.

#### Scenario: Codeg comes up after a boot
- **GIVEN** a running VM is unreachable
- **WHEN** a polling request to its codeg succeeds
- **THEN** the backend sends `codeg_reachable` with the id of that VM
- **AND** the next polling cycle with a successful request sends no further `codeg_reachable`

#### Scenario: Restart after a stop
- **GIVEN** a VM was reachable, and the user stopped it
- **WHEN** the user starts it, and a polling request to its codeg succeeds
- **THEN** the backend sends `codeg_reachable` with the id of that VM

#### Scenario: Control codeg comes back
- **GIVEN** the control codeg request failed in the last cycle
- **WHEN** the control codeg request succeeds
- **THEN** the backend sends no `codeg_reachable`
