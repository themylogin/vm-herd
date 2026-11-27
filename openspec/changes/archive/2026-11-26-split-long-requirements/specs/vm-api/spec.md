## MODIFIED Requirements

### Requirement: Create VM
The method `create_vm` with params `organization_id`, `name`, `template`, `cpus`, `memory`, `disks` and `disk_size` SHALL add a VM with `title` equal to `name` and `ip` `null`, create its work directory, bind the shared store when the organization has `overlay.shared`, create its machine at the daemon, and send `vm_created`. For a `pet` organization it SHALL then mount the VM. It SHALL then start the machine.

#### Scenario: Create a cattle VM
- **GIVEN** organization 1 is `truenas` with `type` `cattle`, `template` `TrueNAS-*` and no VMs
- **AND** the daemon lists `TrueNAS-25.10`, answers `create_vm` with its item and `start_vm` with `null`
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "suspicious-cartwright", "template": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}`
- **THEN** the result is `{"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "ip": null, "title": "suspicious-cartwright", "busy": false, "mounted": false, "running": true, "ip_pending": true, "provision": null}`
- **AND** the daemon received `create_vm` and then `start_vm` with `{"name": "truenas-suspicious-cartwright"}`
- **AND** a later `list_vms` contains that item

#### Scenario: Machine creation fails
- **GIVEN** the daemon answers `create_vm` with error `-32000` and message `VBoxManage: error: Could not create the medium`
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "suspicious-cartwright", "template": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}`
- **THEN** the backend answers with error code `-32000` and message `VBoxManage: error: Could not create the medium`
- **AND** no client receives `vm_created`
- **AND** a later `list_vms` has no `suspicious-cartwright`

#### Scenario: Bind fails
- **GIVEN** organization 1 has `overlay` with `shared` and the vm-herd-fs daemon answers `bind` with error `-32000` and message `.claude: is a symlink`
- **WHEN** a client calls `create_vm` for `suspicious-cartwright` in organization 1
- **THEN** the backend answers with error code `-32000` and message `.claude: is a symlink`
- **AND** no client receives `vm_created`
- **AND** a later `list_vms` has no `suspicious-cartwright`

#### Scenario: Start fails
- **GIVEN** the daemon creates the machine and answers `start_vm` with error `-32000` and message `VBoxManage: error`
- **WHEN** a client calls `create_vm` for `suspicious-cartwright` in organization 1
- **THEN** the backend answers with error code `-32000` and message `VBoxManage: error`
- **AND** a later `list_vms` contains `suspicious-cartwright` with `"running": false` and `"ip_pending": false`

#### Scenario: Unknown template
- **GIVEN** organization 1 has `template` `TrueNAS-*` and the daemon lists `TrueNAS-25.10` and `Ubuntu-CLI`
- **WHEN** a client calls `create_vm` with `"template": "Ubuntu-CLI"`
- **THEN** the backend answers with error code `-32602` and a message that contains `Ubuntu-CLI`
- **AND** the daemon receives no `create_vm`

#### Scenario: Pet mount fails
- **GIVEN** organization 2 is `personal` with `type` `pet`, the machine creation succeeds, and the vm-herd-fs daemon answers `mount` with an error with message `dst: not a directory`
- **WHEN** a client calls `create_vm` for `workstation` in organization 2
- **THEN** the backend answers with error code `-32000` and message `dst: not a directory`
- **AND** the vm-herd-vm daemon receives no `start_vm`
- **AND** a later `list_vms` contains `workstation` with `"mounted": false` and `"running": false`

#### Scenario: Unknown organization
- **WHEN** a client calls `create_vm` with an `organization_id` that is not in the table
- **THEN** the backend answers with error code `-32602`

### Requirement: Delete VM
The method `delete_vm` with param `id` SHALL destroy the machine of that VM, unmount its work directory when the daemon shows it, unbind and then remove the work directory of a `cattle` VM, delete the row, and return `null`. When a step fails, it SHALL answer with error code `-32000` and the message of the failure, and the row SHALL stay. For an `id` that is not in the table it SHALL return `null`.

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

#### Scenario: Unknown VM
- **WHEN** a client calls `delete_vm` with `{"id": 99}`
- **THEN** the call returns `null`

## ADDED Requirements

### Requirement: Create VM result
On success, `create_vm` SHALL return the VM in the `list_vms` item shape with `running` `true` and `ip_pending` `true`.

#### Scenario: Create a pet VM
- **GIVEN** organization 2 is `personal` with `type` `pet` and `template` `Ubuntu-CLI`
- **AND** the daemon lists `Ubuntu-CLI` and answers `create_vm` with its item and `start_vm` with `null`
- **WHEN** a client calls `create_vm` for `workstation` in organization 2 with `"template": "Ubuntu-CLI"`
- **THEN** the result has `"name": "workstation"`, `"running": true` and `"ip_pending": true`

### Requirement: Create VM errors
When the bind or the machine creation fails, `create_vm` SHALL answer with error code `-32000` and the daemon's message, and the VM SHALL not exist. When the mount fails, it SHALL answer the same way, the VM SHALL stay, and the machine SHALL not be started. When the start fails, it SHALL answer the same way, and the VM SHALL stay with `running` `false`.

#### Scenario: Daemon unreachable
- **GIVEN** nothing listens on `VM_HERD_VM_URL`
- **WHEN** a client calls `create_vm` for `suspicious-cartwright` in organization 1
- **THEN** the backend answers with error code `-32000` and a message that names the connection failure
- **AND** a later `list_vms` has no `suspicious-cartwright`

### Requirement: Delete VM retry
A later `delete_vm` for the same `id` SHALL run every step again. A step whose work is already done SHALL succeed.

#### Scenario: Machine already gone
- **GIVEN** VM 1 is `box` of `truenas`, and the daemon answers `destroy_vm` for `truenas-box` with error `-32602`
- **WHEN** a client calls `delete_vm` with `{"id": 1}`
- **THEN** the result is `null`
- **AND** a later `list_vms` has no `box`
