# Spec Delta

## ADDED Requirements

### Requirement: IP resolution after Start
After a successful Start, the backend SHALL call `vm_ip` at the daemon with the machine name about every 5 seconds until the daemon answers an address. It SHALL then store the address as the `ip` of the VM. A failed call SHALL log a warning and SHALL not end the resolution.

#### Scenario: Address arrives
- **GIVEN** the user started the VM `box` of `truenas` and it has no `ip`
- **WHEN** the daemon answers `vm_ip` for `truenas-box` with `192.168.0.42`
- **THEN** the VM has `ip` `192.168.0.42` within 10 seconds

#### Scenario: No lease yet
- **GIVEN** the user started the VM `box` and the daemon answers `vm_ip` with `null`
- **WHEN** a resolution cycle runs
- **THEN** the `ip` of the VM is unchanged
- **AND** the backend asks again in the next cycle

#### Scenario: Known IP is checked again
- **GIVEN** the VM `box` has `ip` `192.168.0.42` and the user starts it
- **WHEN** the daemon answers `vm_ip` with `192.168.0.43`
- **THEN** the VM has `ip` `192.168.0.43`

#### Scenario: Daemon fails
- **GIVEN** the user started the VM `box` and the daemon answers `vm_ip` with error `-32000` and message `ssh: connect to host 192.168.0.1 port 22: Connection refused`
- **WHEN** a resolution cycle runs
- **THEN** the log has a warning that names vm-herd-vm and the machine
- **AND** the backend asks again in the next cycle

### Requirement: IP resolution ends with the VM
The backend SHALL stop the resolution of a VM when the VM stops: after `stop_vm`, or when a refresh finds its machine not running. The backend SHALL not resolve a VM that it did not start.

#### Scenario: Stopped while resolving
- **GIVEN** the resolution of the VM `box` runs
- **WHEN** the user stops `box`
- **THEN** the backend sends no further `vm_ip` for `truenas-box`

#### Scenario: Refresh finds it stopped
- **GIVEN** the resolution of the VM `box` runs and the daemon lists `truenas-box` with state `poweroff`
- **WHEN** the user refreshes
- **THEN** the backend sends no further `vm_ip` for `truenas-box`

#### Scenario: Running on backend start
- **GIVEN** the VM `box` has no `ip` and the daemon lists `truenas-box` with state `running`
- **WHEN** the backend starts
- **THEN** the backend sends no `vm_ip` for `truenas-box`
