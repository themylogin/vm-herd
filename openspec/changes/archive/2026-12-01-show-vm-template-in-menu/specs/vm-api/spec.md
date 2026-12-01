# Spec Delta

## MODIFIED Requirements

### Requirement: List VMs
The method `list_vms` SHALL return every row of the `vm` table, ordered by `order` and then by `id`. Each item SHALL have `id`, `organization_id`, `name`, `ip`, `title`, `template`, `busy`, `mounted`, `running`, `ip_pending` and `provision`. `ip` SHALL be `null` for a VM without an IP. `template` SHALL be the template name given to `create_vm`, or the empty string for a VM that was added without one. `ip_pending` SHALL be `true` while the backend resolves the IP of the VM. `provision` SHALL be the provision state of the VM: `null`, `"running"`, `"failed"` or `"done"`.

#### Scenario: Two VMs
- **GIVEN** the table has VM 1 (`192.168.0.254`, organization 1) and VM 2 (`192.168.0.198`, organization 2), both with `name` equal to `ip` and no template
- **AND** VM 1 is running, busy and mounted, and VM 2 is not running
- **WHEN** a client calls `list_vms`
- **THEN** the result is `[{"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "template": "", "busy": true, "mounted": true, "running": true, "ip_pending": false, "provision": null}, {"id": 2, "organization_id": 2, "name": "192.168.0.198", "ip": "192.168.0.198", "title": "192.168.0.198", "template": "", "busy": false, "mounted": false, "running": false, "ip_pending": false, "provision": null}]`

#### Scenario: Reordered VMs
- **GIVEN** organization 1 has VM 1 and VM 2
- **WHEN** a client calls `reorder_vms` with `{"organization_id": 1, "ids": [2, 1]}` and then `list_vms`
- **THEN** VM 2 comes before VM 1 in the result

#### Scenario: VM without IP
- **GIVEN** VM 3 was created through `create_vm`
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 3 has `"ip": null`

#### Scenario: Created VM keeps its template
- **GIVEN** VM 3 was created through `create_vm` with `"template": "TrueNAS-25.10"`
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 3 has `"template": "TrueNAS-25.10"`

#### Scenario: Provisioned VM
- **GIVEN** the last provision run of VM 1 ended with success
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 1 has `"provision": "done"`

### Requirement: Create VM
The method `create_vm` with params `organization_id`, `name`, `template`, `cpus`, `memory`, `disks` and `disk_size` SHALL add a VM with `title` equal to `name`, `ip` `null` and `template` equal to the `template` param, create its work directory, bind the shared store when the organization has `overlay.shared`, create its machine at the daemon, and send `vm_created`. For a `pet` organization it SHALL then mount the VM. It SHALL then start the machine.

#### Scenario: Create a cattle VM
- **GIVEN** organization 1 is `truenas` with `type` `cattle`, `template` `TrueNAS-*` and no VMs
- **AND** the daemon lists `TrueNAS-25.10`, answers `create_vm` with its item and `start_vm` with `null`
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "suspicious-cartwright", "template": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}`
- **THEN** the result is `{"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "ip": null, "title": "suspicious-cartwright", "template": "TrueNAS-25.10", "busy": false, "mounted": false, "running": true, "ip_pending": true, "provision": null}`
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

### Requirement: VM created notification
The backend SHALL send the notification `vm_created` to every connected client when a VM and its machine exist. Its params SHALL be the VM in the `list_vms` item shape with `running` `false`. The start that follows SHALL send `vm_updated` with `running` `true` and `ip_pending` `true`.

#### Scenario: Creation reaches other clients
- **GIVEN** two clients are connected
- **WHEN** one client creates the VM `suspicious-cartwright` with template `TrueNAS-25.10` in organization 1 and the daemon creates the machine
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_created", "params": {"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "ip": null, "title": "suspicious-cartwright", "template": "TrueNAS-25.10", "busy": false, "mounted": false, "running": false, "ip_pending": false, "provision": null}}`

#### Scenario: Start follows the creation
- **GIVEN** two clients are connected and the daemon answers `start_vm` with `null`
- **WHEN** one client creates the VM `suspicious-cartwright` in organization 1
- **THEN** both clients receive `vm_created` and then `vm_updated` with `"running": true` and `"ip_pending": true` for that VM

#### Scenario: Failed machine sends nothing
- **GIVEN** two clients are connected
- **WHEN** one client creates a VM and the daemon answers `create_vm` with an error
- **THEN** no client receives `vm_created`

### Requirement: VM change notification
The backend SHALL send the notification `vm_updated` to every connected client when the title, the busy state, the mounted state, the running state, the `ip`, the `ip_pending` state or the `provision` state of a VM changes. Its params SHALL be the VM in the `list_vms` item shape.

#### Scenario: Busy change
- **GIVEN** two clients are connected and VM 1 is running and has no template
- **WHEN** VM 1 becomes busy
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_updated", "params": {"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "template": "", "busy": true, "mounted": false, "running": true, "ip_pending": false, "provision": null}}`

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
- **THEN** both clients receive `vm_updated` with `"running": true` and `"ip_pending": true` for VM 1

#### Scenario: IP arrives
- **GIVEN** two clients are connected and VM 1 has `ip` `null` and `ip_pending` `true`
- **WHEN** the daemon answers `vm_ip` with `192.168.0.42`
- **THEN** both clients receive `vm_updated` with `"ip": "192.168.0.42"` and `"ip_pending": false` for VM 1

#### Scenario: Refresh notifies changed VMs only
- **GIVEN** VM 1 and VM 2 are running, and the daemon now lists the machine of VM 2 with state `poweroff`
- **WHEN** a client calls `refresh_vms`
- **THEN** every client receives `vm_updated` with `"running": false` for VM 2
- **AND** no client receives `vm_updated` for VM 1

#### Scenario: No change
- **WHEN** a polling cycle finds the same busy state as before
- **THEN** the backend sends no notification

#### Scenario: Provision run starts and ends
- **GIVEN** two clients are connected and VM 1 has `provision` `null`
- **WHEN** a provision run starts for VM 1 and later exits with 0
- **THEN** both clients receive `vm_updated` with `"provision": "running"` and then `vm_updated` with `"provision": "done"` for VM 1
