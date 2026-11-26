# Spec Delta

## ADDED Requirements

### Requirement: Delete VM
The method `delete_vm` with param `id` SHALL destroy the machine of that VM, unmount its work directory when the daemon shows it, remove the work directory of a `cattle` VM, delete the row, and return `null`. When a step fails, it SHALL answer with error code `-32000` and the message of the failure, and the row SHALL stay. A later `delete_vm` for the same `id` SHALL run every step again; a step whose work is already done SHALL succeed. For an `id` that is not in the table it SHALL return `null`.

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

#### Scenario: Unknown VM
- **WHEN** a client calls `delete_vm` with `{"id": 99}`
- **THEN** the call returns `null`

### Requirement: VM deleted notification
The backend SHALL send the notification `vm_deleted` to every connected client when the row of a VM is gone. Its params SHALL be `{"id": <VM id>}`.

#### Scenario: Delete reaches other clients
- **GIVEN** two clients are connected
- **WHEN** one client deletes VM 1 and every step succeeds
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_deleted", "params": {"id": 1}}`

#### Scenario: Failed delete sends nothing
- **GIVEN** two clients are connected and the vm-herd-vm daemon answers `destroy_vm` with error `-32000`
- **WHEN** one client deletes VM 1
- **THEN** no client receives `vm_deleted`

## MODIFIED Requirements

### Requirement: Create VM
The method `create_vm` with params `organization_id`, `name`, `template`, `cpus`, `memory`, `disks` and `disk_size` SHALL add a VM with `title` equal to `name` and `ip` `null`, create its work directory, create its machine at the daemon, and send `vm_created`. For a `pet` organization it SHALL then mount the VM. It SHALL then start the machine. On success it SHALL return the VM in the `list_vms` item shape with `running` `true` and `ip_pending` `true`. When the machine creation fails, it SHALL answer with error code `-32000` and the daemon's message, and the VM SHALL not exist. When the mount fails, it SHALL answer with error code `-32000` and the daemon's message, the VM SHALL stay, and the machine SHALL not be started. When the start fails, it SHALL answer with error code `-32000` and the daemon's message, and the VM SHALL stay with `running` `false`.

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

### Requirement: VM created notification
The backend SHALL send the notification `vm_created` to every connected client when a VM and its machine exist. Its params SHALL be the VM in the `list_vms` item shape with `running` `false`. The start that follows SHALL send `vm_updated` with `running` `true` and `ip_pending` `true`.

#### Scenario: Creation reaches other clients
- **GIVEN** two clients are connected
- **WHEN** one client creates the VM `suspicious-cartwright` in organization 1 and the daemon creates the machine
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_created", "params": {"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "ip": null, "title": "suspicious-cartwright", "busy": false, "mounted": false, "running": false, "ip_pending": false, "provision": null}}`

#### Scenario: Start follows the creation
- **GIVEN** two clients are connected and the daemon answers `start_vm` with `null`
- **WHEN** one client creates the VM `suspicious-cartwright` in organization 1
- **THEN** both clients receive `vm_created` and then `vm_updated` with `"running": true` and `"ip_pending": true` for that VM

#### Scenario: Failed machine sends nothing
- **GIVEN** two clients are connected
- **WHEN** one client creates a VM and the daemon answers `create_vm` with an error
- **THEN** no client receives `vm_created`
