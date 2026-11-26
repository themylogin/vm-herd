# Spec Delta

## ADDED Requirements

### Requirement: Start after creation
After the machine of a new VM exists and the pet mount, if any, succeeded, the backend SHALL call `start_vm` at the daemon with the machine name. When the daemon answers `null`, the VM SHALL be running and its IP resolution SHALL begin. When the daemon answers an error or does not answer, the backend SHALL report the daemon's message, the VM SHALL stay, and the VM SHALL be not running.

#### Scenario: New VM boots
- **GIVEN** the daemon answers `create_vm` with `{"name": "truenas-suspicious-cartwright", "state": "poweroff", "mac": "08:00:27:5e:1a:9f"}`
- **WHEN** the user creates `suspicious-cartwright` in `truenas` and the daemon answers `start_vm` with `null`
- **THEN** the backend sent `start_vm` with params `{"name": "truenas-suspicious-cartwright"}` after `create_vm`
- **AND** the VM is running and its IP resolution runs

#### Scenario: Start fails
- **GIVEN** the daemon creates the machine and answers `start_vm` with error `-32000` and message `VBoxManage: error`
- **WHEN** the user creates `suspicious-cartwright` in `truenas`
- **THEN** the caller gets an error with message `VBoxManage: error`
- **AND** the VM `suspicious-cartwright` exists and is not running

#### Scenario: Pet mount fails before the start
- **GIVEN** `personal` is a `pet` organization and vm-herd-fs answers `mount` with an error
- **WHEN** the user creates `workstation` in `personal`
- **THEN** the backend sends no `start_vm`
- **AND** the VM exists and is not running

### Requirement: Machine destruction
When the user deletes a VM, the backend SHALL call `destroy_vm` at the daemon with the machine name before any other delete step. The daemon powers the machine off, so the backend SHALL send no separate `stop_vm`. An answer `null`, or error `-32602` (no such machine), SHALL count as done. Another error, or no answer, SHALL stop the delete with the daemon's message, and the VM SHALL stay.

#### Scenario: Running machine
- **GIVEN** the VM `box` of `truenas` is running
- **WHEN** the user deletes `box` and the daemon answers `destroy_vm` with `null`
- **THEN** the backend sent `destroy_vm` with params `{"name": "truenas-box"}` and no `stop_vm`

#### Scenario: Machine already gone
- **GIVEN** the daemon answers `destroy_vm` with error `-32602` and message `No VM named 'truenas-box'`
- **WHEN** the user deletes `box`
- **THEN** the delete goes on with the next step

#### Scenario: Daemon fails
- **GIVEN** the daemon answers `destroy_vm` with error `-32000` and message `VBoxManage: error`
- **WHEN** the user deletes `box`
- **THEN** the caller gets an error with message `VBoxManage: error`
- **AND** the VM `box` exists
- **AND** the backend sent no request to vm-herd-fs and removed no directory

#### Scenario: Daemon down
- **GIVEN** nothing listens on `VM_HERD_VM_URL`
- **WHEN** the user deletes `box`
- **THEN** the caller gets an error that names the connection failure
- **AND** the VM `box` exists

### Requirement: Delete ends the states of the VM
A deleted VM SHALL be not running, not busy and not mounted, and the backend SHALL not poll codeg on it.

#### Scenario: Busy VM deleted
- **GIVEN** the VM `box` is running and busy
- **WHEN** the user deletes `box` and every step succeeds
- **THEN** no later `list_vms` has `box`
- **AND** the backend sends no further codeg request to the `ip` of `box`

## MODIFIED Requirements

### Requirement: Machine name
The daemon machine of a VM SHALL be named `<organization name>-<VM name>`. The backend SHALL use this name in every `create_vm`, `start_vm`, `stop_vm`, `destroy_vm` and `vm_ip` call, and SHALL match `list_vms` items of the daemon by this name.

#### Scenario: Name of a new machine
- **WHEN** the user creates the VM `suspicious-cartwright` in the organization `truenas`
- **THEN** the backend sends `create_vm` with `"name": "truenas-suspicious-cartwright"`

#### Scenario: Same VM name in two organizations
- **GIVEN** `truenas` and `other` both have the VM `box`
- **THEN** their machines are `truenas-box` and `other-box`

#### Scenario: Name of a destroyed machine
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends `destroy_vm` with `"name": "truenas-box"`

### Requirement: IP resolution ends with the VM
The backend SHALL stop the resolution of a VM when the VM stops: after `stop_vm`, when a refresh finds its machine not running, or when the user deletes the VM. The backend SHALL not resolve a VM that it did not start.

#### Scenario: Stopped while resolving
- **GIVEN** the resolution of the VM `box` runs
- **WHEN** the user stops `box`
- **THEN** the backend sends no further `vm_ip` for `truenas-box`

#### Scenario: Refresh finds it stopped
- **GIVEN** the resolution of the VM `box` runs and the daemon lists `truenas-box` with state `poweroff`
- **WHEN** the user refreshes
- **THEN** the backend sends no further `vm_ip` for `truenas-box`

#### Scenario: Deleted while resolving
- **GIVEN** the resolution of the VM `box` runs
- **WHEN** the user deletes `box` and every step succeeds
- **THEN** the backend sends no further `vm_ip` for `truenas-box`

#### Scenario: Running on backend start
- **GIVEN** the VM `box` has no `ip` and the daemon lists `truenas-box` with state `running`
- **WHEN** the backend starts
- **THEN** the backend sends no `vm_ip` for `truenas-box`

## REMOVED Requirements

### Requirement: New machine is stopped
**Reason**: The user wants a new VM to boot right after its creation, so the IP resolution and the first provision run follow on their own.
**Migration**: See the requirement "Start after creation". A VM whose start failed stays stopped; the user starts it from the right-click menu.
