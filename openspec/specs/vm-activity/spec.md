# vm-activity Specification

## Purpose

Defines when a VM counts as busy and how fast the backend notices a change. The UI indicator shows this state.

## Requirements

### Requirement: Busy rule
A VM SHALL be busy when at least one of its open codeg tabs has status `in_progress`. In every other case the VM SHALL be not busy. This includes a VM with no open tabs and a VM whose codeg request fails.

#### Scenario: One tab in progress
- **GIVEN** a VM has open tabs with statuses `in_progress` and `pending_review`
- **THEN** the VM is busy

#### Scenario: No tab in progress
- **GIVEN** a VM has open tabs with statuses `pending_review`, `completed` and `cancelled`
- **THEN** the VM is not busy

#### Scenario: No open tabs
- **GIVEN** a VM has no open codeg tabs
- **THEN** the VM is not busy

#### Scenario: VM down
- **GIVEN** the codeg request of a VM fails
- **THEN** the VM is not busy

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
