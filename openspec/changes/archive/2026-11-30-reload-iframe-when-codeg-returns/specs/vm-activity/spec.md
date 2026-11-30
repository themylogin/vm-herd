# Spec Delta

## ADDED Requirements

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
- **GIVEN** a running VM is reachable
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
