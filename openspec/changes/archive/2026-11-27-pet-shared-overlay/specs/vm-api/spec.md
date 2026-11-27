## MODIFIED Requirements

### Requirement: Delete VM
The method `delete_vm` with param `id` SHALL destroy the machine of that VM, unmount its work directory when the daemon shows it, unbind the work directory, remove the work directory of a `cattle` VM, delete the row, and return `null`. When a step fails, it SHALL answer with error code `-32000` and the message of the failure, and the row SHALL stay. For an `id` that is not in the table it SHALL return `null`.

#### Scenario: Delete
- **GIVEN** VM 1 is `box` in the `cattle` organization `truenas`, and the daemons answer `destroy_vm` and `umount` with `null`
- **WHEN** a client calls `delete_vm` with `{"id": 1}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` has no item with `id` 1

#### Scenario: Step fails and the next call succeeds
- **GIVEN** VM 1 is mounted and the vm-herd-fs daemon answers `umount` with error `-32000` and message `unmount /home/themylogin/Dev/truenas: EBUSY`
- **WHEN** a client calls `delete_vm` with `{"id": 1}`
- **THEN** the backend answers with error code `-32000` and message `unmount /home/themylogin/Dev/truenas: EBUSY`
- **AND** a later `list_vms` still has VM 1
- **WHEN** the vm-herd-fs daemon answers `umount` with `null`, the vm-herd-vm daemon answers `destroy_vm` with error `-32602`, and the client calls `delete_vm` with `{"id": 1}` again
- **THEN** the call returns `null`
- **AND** a later `list_vms` has no VM 1

#### Scenario: Bound cattle VM
- **GIVEN** VM 1 is `box` in the `cattle` organization `truenas`, and vm-herd-fs lists a bind with `dst` the work directory of `box`
- **WHEN** a client calls `delete_vm` with `{"id": 1}`
- **THEN** the backend sends `unbind` for that work directory before it removes the directory
- **AND** the call returns `null`

#### Scenario: Bound pet VM
- **GIVEN** VM 2 is `workstation` in the `pet` organization `personal`, and vm-herd-fs lists a bind with `dst` the work directory of `workstation`
- **WHEN** a client calls `delete_vm` with `{"id": 2}`
- **THEN** the backend sends `unbind` for that work directory
- **AND** the work directory stays
- **AND** the call returns `null`

#### Scenario: Unknown VM
- **WHEN** a client calls `delete_vm` with `{"id": 99}`
- **THEN** the call returns `null`
