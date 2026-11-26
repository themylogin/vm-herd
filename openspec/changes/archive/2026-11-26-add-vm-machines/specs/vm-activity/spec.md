# Spec Delta

## MODIFIED Requirements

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
