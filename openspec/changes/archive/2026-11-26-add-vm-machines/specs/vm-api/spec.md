# Spec Delta

## ADDED Requirements

### Requirement: List templates
The method `list_templates` with param `organization_id` SHALL return the templates of that organization, in daemon order. Each item SHALL have `name`, `cpus`, `memory`, `disks` and `disk_size`. For an unknown `organization_id` it SHALL answer with error code `-32602`. When the daemon answers an error, does not answer, or a template is incomplete, it SHALL answer with error code `-32000` and a message that names the cause.

#### Scenario: Two matching templates
- **GIVEN** organization 1 is `truenas` with `template` `TrueNAS-*`
- **AND** the daemon lists `TrueNAS-25.04` (2 CPUs, 4096 MB, 2 disks of 8 GB), `TrueNAS-25.10` (4 CPUs, 6144 MB, 6 disks of 16 GB) and `Ubuntu-CLI`
- **WHEN** a client calls `list_templates` with `{"organization_id": 1}`
- **THEN** the result is `[{"name": "TrueNAS-25.04", "cpus": 2, "memory": 4096, "disks": 2, "disk_size": 8}, {"name": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}]`

#### Scenario: Daemon down
- **GIVEN** nothing listens on `VM_HERD_VM_URL`
- **WHEN** a client calls `list_templates` with `{"organization_id": 1}`
- **THEN** the backend answers with error code `-32000` and a message that names the connection failure

#### Scenario: Unknown organization
- **WHEN** a client calls `list_templates` with an `organization_id` that is not in the table
- **THEN** the backend answers with error code `-32602`

### Requirement: Start VM
The method `start_vm` with param `id` SHALL start the machine of that VM and return `null`. On success, the VM SHALL have `running` `true`. When the daemon answers an error or does not answer, the backend SHALL answer with error code `-32000` and the daemon's message. For an unknown `id` it SHALL answer with error code `-32602`.

#### Scenario: Start
- **GIVEN** VM 1 has `running` `false` and the daemon answers `null`
- **WHEN** a client calls `start_vm` with `{"id": 1}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns `"running": true` for VM 1

#### Scenario: Daemon error
- **GIVEN** the daemon answers `start_vm` with error `-32602` and message `name: unknown machine 'truenas-192.168.0.254'`
- **WHEN** a client calls `start_vm` with `{"id": 1}`
- **THEN** the backend answers with error code `-32000` and message `name: unknown machine 'truenas-192.168.0.254'`
- **AND** a later `list_vms` returns `"running": false` for VM 1

#### Scenario: Unknown VM
- **WHEN** a client calls `start_vm` with an `id` that is not in the table
- **THEN** the backend answers with error code `-32602`

### Requirement: Stop VM
The method `stop_vm` with param `id` SHALL stop the machine of that VM and return `null`. On success, the VM SHALL have `running` `false` and `busy` `false`. When the daemon answers an error or does not answer, the backend SHALL answer with error code `-32000` and the daemon's message. For an unknown `id` it SHALL answer with error code `-32602`.

#### Scenario: Stop
- **GIVEN** VM 1 has `running` `true` and `busy` `true`, and the daemon answers `null`
- **WHEN** a client calls `stop_vm` with `{"id": 1}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns `"running": false` and `"busy": false` for VM 1

#### Scenario: Daemon error
- **GIVEN** VM 1 has `running` `true` and the daemon answers `stop_vm` with error `-32000` and message `VBoxManage: error`
- **WHEN** a client calls `stop_vm` with `{"id": 1}`
- **THEN** the backend answers with error code `-32000` and message `VBoxManage: error`
- **AND** a later `list_vms` returns `"running": true` for VM 1

### Requirement: Refresh VMs
The method `refresh_vms` without params SHALL read the machine states from the daemon, update `running` of every VM, and return `null`. When the daemon answers an error or does not answer, the backend SHALL answer with error code `-32000` and the daemon's message, and SHALL change nothing.

#### Scenario: Refresh
- **GIVEN** VM 1 has `running` `true` and the daemon now lists its machine with state `poweroff`
- **WHEN** a client calls `refresh_vms`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns `"running": false` for VM 1

#### Scenario: Daemon down
- **GIVEN** VM 1 has `running` `true` and nothing listens on `VM_HERD_VM_URL`
- **WHEN** a client calls `refresh_vms`
- **THEN** the backend answers with error code `-32000`
- **AND** a later `list_vms` returns `"running": true` for VM 1

## MODIFIED Requirements

### Requirement: List VMs
The method `list_vms` SHALL return every row of the `vm` table, ordered by `id`. Each item SHALL have `id`, `organization_id`, `name`, `ip`, `title`, `busy`, `mounted` and `running`. `ip` SHALL be `null` for a VM without an IP.

#### Scenario: Two VMs
- **GIVEN** the table has VM 1 (`192.168.0.254`, organization 1) and VM 2 (`192.168.0.198`, organization 2), both with `name` equal to `ip`
- **AND** VM 1 is running, busy and mounted, and VM 2 is not running
- **WHEN** a client calls `list_vms`
- **THEN** the result is `[{"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": true, "running": true}, {"id": 2, "organization_id": 2, "name": "192.168.0.198", "ip": "192.168.0.198", "title": "192.168.0.198", "busy": false, "mounted": false, "running": false}]`

#### Scenario: VM without IP
- **GIVEN** VM 3 was created through `create_vm`
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 3 has `"ip": null`

### Requirement: VM change notification
The backend SHALL send the notification `vm_updated` to every connected client when the title, the busy state, the mounted state or the running state of a VM changes. Its params SHALL be the VM in the `list_vms` item shape.

#### Scenario: Busy change
- **GIVEN** two clients are connected and VM 1 is running
- **WHEN** VM 1 becomes busy
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_updated", "params": {"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": false, "running": true}}`

#### Scenario: Rename reaches other clients
- **GIVEN** two clients are connected
- **WHEN** one client renames VM 1
- **THEN** both clients receive `vm_updated` with the new title

#### Scenario: Mount change
- **GIVEN** VM 1 is the mounted VM of its organization and two clients are connected
- **WHEN** one client mounts VM 2 of the same organization
- **THEN** both clients receive `vm_updated` with `"mounted": false` for VM 1 and `vm_updated` with `"mounted": true` for VM 2

#### Scenario: Start reaches other clients
- **GIVEN** two clients are connected and VM 1 has `running` `false`
- **WHEN** one client calls `start_vm` for VM 1 and the daemon answers `null`
- **THEN** both clients receive `vm_updated` with `"running": true` for VM 1

#### Scenario: Refresh notifies changed VMs only
- **GIVEN** VM 1 and VM 2 are running, and the daemon now lists the machine of VM 2 with state `poweroff`
- **WHEN** a client calls `refresh_vms`
- **THEN** every client receives `vm_updated` with `"running": false` for VM 2
- **AND** no client receives `vm_updated` for VM 1

#### Scenario: No change
- **WHEN** a polling cycle finds the same busy state as before
- **THEN** the backend sends no notification

### Requirement: List organizations
The method `list_organizations` SHALL return every row of the `organization` table, ordered by `order` and then by `id`. Each item SHALL have `id`, `name`, `title`, `type` and `template`.

#### Scenario: Two organizations
- **GIVEN** the table has `truenas` (id 1, order 0, cattle, `TrueNAS-*`) and `personal` (id 2, order 1, pet, `Ubuntu-CLI`)
- **WHEN** a client calls `list_organizations`
- **THEN** the result is `[{"id": 1, "name": "truenas", "title": "TrueNAS", "type": "cattle", "template": "TrueNAS-*"}, {"id": 2, "name": "personal", "title": "Personal", "type": "pet", "template": "Ubuntu-CLI"}]`

### Requirement: Create VM
The method `create_vm` with params `organization_id`, `name`, `template`, `cpus`, `memory`, `disks` and `disk_size` SHALL add a VM with `title` equal to `name` and `ip` `null`, create its work directory, create its machine at the daemon, and send `vm_created`. For a `pet` organization it SHALL then mount the VM. On success it SHALL return the VM in the `list_vms` item shape with `running` `false`. When the machine creation fails, it SHALL answer with error code `-32000` and the daemon's message, and the VM SHALL not exist. When the mount fails, it SHALL answer with error code `-32000` and the daemon's message, and the VM SHALL stay.

#### Scenario: Create a cattle VM
- **GIVEN** organization 1 is `truenas` with `type` `cattle`, `template` `TrueNAS-*` and no VMs
- **AND** the daemon lists `TrueNAS-25.10` and answers `create_vm` with its item
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "suspicious-cartwright", "template": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}`
- **THEN** the result is `{"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "ip": null, "title": "suspicious-cartwright", "busy": false, "mounted": false, "running": false}`
- **AND** a later `list_vms` contains that item

#### Scenario: Machine creation fails
- **GIVEN** the daemon answers `create_vm` with error `-32000` and message `VBoxManage: error: Could not create the medium`
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "suspicious-cartwright", "template": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}`
- **THEN** the backend answers with error code `-32000` and message `VBoxManage: error: Could not create the medium`
- **AND** no client receives `vm_created`
- **AND** a later `list_vms` has no `suspicious-cartwright`

#### Scenario: Unknown template
- **GIVEN** organization 1 has `template` `TrueNAS-*` and the daemon lists `TrueNAS-25.10` and `Ubuntu-CLI`
- **WHEN** a client calls `create_vm` with `"template": "Ubuntu-CLI"`
- **THEN** the backend answers with error code `-32602` and a message that contains `Ubuntu-CLI`
- **AND** the daemon receives no `create_vm`

#### Scenario: Pet mount fails
- **GIVEN** organization 2 is `personal` with `type` `pet`, the machine creation succeeds, and the vm-herd-fs daemon answers `mount` with an error with message `dst: not a directory`
- **WHEN** a client calls `create_vm` for `workstation` in organization 2
- **THEN** the backend answers with error code `-32000` and message `dst: not a directory`
- **AND** a later `list_vms` contains `workstation` with `"mounted": false`

#### Scenario: Unknown organization
- **WHEN** a client calls `create_vm` with an `organization_id` that is not in the table
- **THEN** the backend answers with error code `-32602`

### Requirement: VM created notification
The backend SHALL send the notification `vm_created` to every connected client when a VM and its machine exist. Its params SHALL be the VM in the `list_vms` item shape.

#### Scenario: Creation reaches other clients
- **GIVEN** two clients are connected
- **WHEN** one client creates the VM `suspicious-cartwright` in organization 1 and the daemon creates the machine
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_created", "params": {"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "ip": null, "title": "suspicious-cartwright", "busy": false, "mounted": false, "running": false}}`

#### Scenario: Failed machine sends nothing
- **GIVEN** two clients are connected
- **WHEN** one client creates a VM and the daemon answers `create_vm` with an error
- **THEN** no client receives `vm_created`
