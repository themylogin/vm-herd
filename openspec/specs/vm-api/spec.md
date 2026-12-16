# vm-api Specification

## Purpose

Defines the JSON-RPC 2.0 interface between the UI and the backend. It has methods to read and rename VMs and notifications that push VM changes.

## Requirements

### Requirement: Transport
The backend SHALL serve JSON-RPC 2.0 over a WebSocket at path `/rpc`. Each text frame SHALL hold one JSON-RPC message.

#### Scenario: Unknown method
- **WHEN** a client sends `{"jsonrpc": "2.0", "method": "nope", "id": 1}`
- **THEN** the backend answers with error code `-32601`

### Requirement: List VMs
The method `list_vms` SHALL return every row of the `vm` table, ordered by `order` and then by `id`. The backend SHALL keep the running states in memory. When they are older than 5 minutes, `list_vms` SHALL read them from the daemon first and send `vm_updated` for each changed VM. When that read fails, it SHALL log a warning and return the stored states. Each item SHALL have `id`, `organization_id`, `name`, `ip`, `title`, `template`, `busy`, `mounted`, `running`, `ip_pending` and `provision`. `ip` SHALL be `null` for a VM without an IP. `template` SHALL be the template name given to `create_vm`, or the empty string for a VM that was added without one. `ip_pending` SHALL be `true` while the backend resolves the IP of the VM. `provision` SHALL be the provision state of the VM: `null`, `"running"`, `"failed"` or `"done"`.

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

### Requirement: Rename VM
The method `rename_vm` with params `id` and `title` SHALL store `title` in the `title` column of that VM when the VM belongs to a `cattle` organization. For a VM of a `pet` organization it SHALL answer with error code `-32602` and change nothing.

#### Scenario: Rename
- **WHEN** a client calls `rename_vm` with `{"id": 1, "title": "build box"}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns `"title": "build box"` for VM 1

#### Scenario: Unknown VM
- **WHEN** a client calls `rename_vm` with an `id` that is not in the table
- **THEN** the backend answers with error code `-32602`

#### Scenario: Pet VM
- **GIVEN** VM 1 belongs to a `pet` organization and has `"title": "192.168.0.254"`
- **WHEN** a client calls `rename_vm` with `{"id": 1, "title": "build box"}`
- **THEN** the backend answers with error code `-32602`
- **AND** no client receives `vm_updated`
- **AND** a later `list_vms` returns `"title": "192.168.0.254"` for VM 1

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

#### Scenario: Stored states expire
- **GIVEN** VM 1 is running, the daemon now lists its machine with state `poweroff`, and the last read is 5 minutes old
- **WHEN** a client calls `list_vms`
- **THEN** every client receives `vm_updated` with `"running": false` for VM 1
- **AND** the result has `"running": false` for VM 1

#### Scenario: No change
- **WHEN** a polling cycle finds the same busy state as before
- **THEN** the backend sends no notification

#### Scenario: Provision run starts and ends
- **GIVEN** two clients are connected and VM 1 has `provision` `null`
- **WHEN** a provision run starts for VM 1 and later exits with 0
- **THEN** both clients receive `vm_updated` with `"provision": "running"` and then `vm_updated` with `"provision": "done"` for VM 1

### Requirement: List organizations
The method `list_organizations` SHALL return every row of the `organization` table, ordered by `order` and then by `id`. Each item SHALL have `id`, `name`, `title`, `type`, `template`, `active` and `active_vm_id`. `active` SHALL be `true` for the active organization and `false` for the others. `active_vm_id` SHALL be the id of the active VM of the organization, or `null` when it has none.

#### Scenario: Two organizations
- **GIVEN** the table has `truenas` (id 1, order 0, cattle, `TrueNAS-*`) and `personal` (id 2, order 1, pet, `Ubuntu-CLI`), and no organization or VM is active
- **WHEN** a client calls `list_organizations`
- **THEN** the result is `[{"id": 1, "name": "truenas", "title": "TrueNAS", "type": "cattle", "template": "TrueNAS-*", "active": false, "active_vm_id": null}, {"id": 2, "name": "personal", "title": "Personal", "type": "pet", "template": "Ubuntu-CLI", "active": false, "active_vm_id": null}]`

#### Scenario: Stored selection
- **GIVEN** a client called `activate_organization` with `{"id": 2}` and `activate_vm` with the id of VM 3 of organization 2
- **WHEN** a client calls `list_organizations`
- **THEN** the item of organization 2 has `"active": true` and `"active_vm_id": 3`
- **AND** the item of organization 1 has `"active": false` and `"active_vm_id": null`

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

### Requirement: VM name rules
`create_vm` SHALL answer with error code `-32602` and add nothing when `name` is empty, contains `/` or a NUL byte, is `.` or `..`, or is the `name` of another VM of the same organization. The message of the duplicate case SHALL name the VM.

#### Scenario: Duplicate name
- **GIVEN** organization 1 has the VM `suspicious-cartwright`
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "suspicious-cartwright"}`
- **THEN** the backend answers with error code `-32602` and a message that contains `suspicious-cartwright`
- **AND** the `vm` table still has one row for organization 1
- **AND** no directory was created

#### Scenario: Name with a slash
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "a/b"}`
- **THEN** the backend answers with error code `-32602`

#### Scenario: Empty name
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": ""}`
- **THEN** the backend answers with error code `-32602`

### Requirement: Mount VM
The method `mount_vm` with param `id` SHALL mount that VM at the `dst` of its `cattle` organization and return `null`. When the daemon answers an error or does not answer, the backend SHALL answer with error code `-32000` and the daemon's message. For an unknown `id`, or a VM of a `pet` organization, it SHALL answer with error code `-32602`.

#### Scenario: Mount
- **GIVEN** VM 1 is in a `cattle` organization and the daemon answers `null`
- **WHEN** a client calls `mount_vm` with `{"id": 1}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns `"mounted": true` for VM 1

#### Scenario: Daemon error
- **GIVEN** the daemon answers `mount` with error `-32000` and message `foreign mount at /home/themylogin/Dev/truenas`
- **WHEN** a client calls `mount_vm` with `{"id": 1}`
- **THEN** the backend answers with error code `-32000` and message `foreign mount at /home/themylogin/Dev/truenas`

#### Scenario: Pet VM
- **WHEN** a client calls `mount_vm` for a VM of a `pet` organization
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
The method `start_vm` with param `id` SHALL start the machine of that VM and return `null`. On success, the VM SHALL have `running` `true` and `ip_pending` `true`. When the daemon answers an error or does not answer, the backend SHALL answer with error code `-32000` and the daemon's message. For an unknown `id` it SHALL answer with error code `-32602`.

#### Scenario: Start
- **GIVEN** VM 1 has `running` `false` and the daemon answers `null`
- **WHEN** a client calls `start_vm` with `{"id": 1}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns `"running": true` and `"ip_pending": true` for VM 1

#### Scenario: Daemon error
- **GIVEN** the daemon answers `start_vm` with error `-32602` and message `name: unknown machine 'truenas-192.168.0.254'`
- **WHEN** a client calls `start_vm` with `{"id": 1}`
- **THEN** the backend answers with error code `-32000` and message `name: unknown machine 'truenas-192.168.0.254'`
- **AND** a later `list_vms` returns `"running": false` and `"ip_pending": false` for VM 1

#### Scenario: Unknown VM
- **WHEN** a client calls `start_vm` with an `id` that is not in the table
- **THEN** the backend answers with error code `-32602`

### Requirement: Stop VM
The method `stop_vm` with param `id` SHALL stop the machine of that VM and return `null`. On success, the VM SHALL have `running` `false`, `busy` `false` and `ip_pending` `false`. When the daemon answers an error or does not answer, the backend SHALL answer with error code `-32000` and the daemon's message. For an unknown `id` it SHALL answer with error code `-32602`.

#### Scenario: Stop
- **GIVEN** VM 1 has `running` `true`, `busy` `true` and `ip_pending` `true`, and the daemon answers `null`
- **WHEN** a client calls `stop_vm` with `{"id": 1}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns `"running": false`, `"busy": false` and `"ip_pending": false` for VM 1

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

### Requirement: Provision VM
The method `provision_vm` with param `id` SHALL start a provision run for that VM and return `null` as soon as the run started. For an unknown `id` it SHALL answer with error code `-32602`. When the VM has no `ip`, or its provision state is `running`, it SHALL answer with error code `-32000` and a message that names the cause.

#### Scenario: Run started
- **GIVEN** VM 1 has `ip` `192.168.0.42` and `provision` `failed`
- **WHEN** a client calls `provision_vm` with `{"id": 1}`
- **THEN** the result is `null`
- **AND** VM 1 has `provision` `running`

#### Scenario: Unknown VM
- **WHEN** a client calls `provision_vm` with `{"id": 99}`
- **THEN** the answer is an error with code `-32602`

#### Scenario: No IP
- **GIVEN** VM 3 has `ip` `null`
- **WHEN** a client calls `provision_vm` with `{"id": 3}`
- **THEN** the answer is an error with code `-32000` and a message that contains `no IP`

#### Scenario: Run active
- **GIVEN** VM 1 has `provision` `running`
- **WHEN** a client calls `provision_vm` with `{"id": 1}`
- **THEN** the answer is an error with code `-32000` and a message that contains `running`

### Requirement: Provision output
The method `provision_output` with param `id` SHALL return the stored output of the last provision run of that VM as one string. A VM that never had a run SHALL give an empty string. For an unknown `id` it SHALL answer with error code `-32602`.

#### Scenario: Output of a finished run
- **GIVEN** the last run of VM 1 printed `PLAY RECAP` as its last block
- **WHEN** a client calls `provision_output` with `{"id": 1}`
- **THEN** the result is a string that contains `PLAY RECAP`

#### Scenario: Never provisioned
- **GIVEN** VM 2 has `provision` `null`
- **WHEN** a client calls `provision_output` with `{"id": 2}`
- **THEN** the result is `""`

#### Scenario: Unknown VM
- **WHEN** a client calls `provision_output` with `{"id": 99}`
- **THEN** the answer is an error with code `-32602`

### Requirement: Provision output notification
The backend SHALL send the notification `provision_output` to every connected client each time output of a provision run arrives. Its params SHALL be `id` of the VM and `text`, the new output since the last notification. The stored output SHALL be the concatenation of all `text` values of the run.

#### Scenario: Line arrives
- **GIVEN** two clients are connected and a run for VM 1 is active
- **WHEN** the playbook prints `TASK [Mount the work directory]`
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "provision_output", "params": {"id": 1, "text": "<the new output>"}}` where the text contains `TASK [Mount the work directory]`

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

### Requirement: Reorder organizations
The method `reorder_organizations` with param `ids` SHALL store the position of each id in `ids` as the `order` of that organization, from 0, and SHALL return `null`. `ids` SHALL hold every organization id of the table exactly once. Otherwise the backend SHALL answer with error code `-32602` and SHALL change no row.

#### Scenario: Move the second organization to the front
- **GIVEN** the table has `truenas` (id 1, order 0) and `personal` (id 2, order 1)
- **WHEN** a client calls `reorder_organizations` with `{"ids": [2, 1]}`
- **THEN** the call returns `null`
- **AND** a later `list_organizations` returns `personal` and then `truenas`

#### Scenario: Missing id
- **GIVEN** the table has organizations 1 and 2
- **WHEN** a client calls `reorder_organizations` with `{"ids": [2]}`
- **THEN** the backend answers with error code `-32602`
- **AND** a later `list_organizations` returns organization 1 and then organization 2

#### Scenario: Unknown or repeated id
- **GIVEN** the table has organizations 1 and 2
- **WHEN** a client calls `reorder_organizations` with `{"ids": [1, 2, 9]}` or `{"ids": [1, 1]}`
- **THEN** the backend answers with error code `-32602`

### Requirement: Reorder VMs
The method `reorder_vms` with params `organization_id` and `ids` SHALL store the position of each id in `ids` as the `order` of that VM, from 0, and SHALL return `null`. `ids` SHALL hold every VM id of that organization exactly once. Otherwise, or for an unknown `organization_id`, the backend SHALL answer with error code `-32602` and SHALL change no row.

#### Scenario: Move the last VM to the front
- **GIVEN** organization 1 has VMs 1, 2 and 3 in this order
- **WHEN** a client calls `reorder_vms` with `{"organization_id": 1, "ids": [3, 1, 2]}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns VM 3, VM 1 and VM 2 in this order

#### Scenario: VM of another organization
- **GIVEN** organization 1 has VM 1 and organization 2 has VM 2
- **WHEN** a client calls `reorder_vms` with `{"organization_id": 1, "ids": [1, 2]}`
- **THEN** the backend answers with error code `-32602`

#### Scenario: VM created in the meantime
- **GIVEN** a page saw VMs 1 and 2 of organization 1, and another page then created VM 3 in it
- **WHEN** the first page calls `reorder_vms` with `{"organization_id": 1, "ids": [2, 1]}`
- **THEN** the backend answers with error code `-32602`
- **AND** the order of VMs 1, 2 and 3 is unchanged

#### Scenario: Unknown organization
- **WHEN** a client calls `reorder_vms` with `{"organization_id": 99, "ids": []}`
- **THEN** the backend answers with error code `-32602`

### Requirement: Reorder notifications
After `reorder_organizations` succeeds, the backend SHALL send `organizations_reordered` with param `ids` to every connected client. After `reorder_vms` succeeds, it SHALL send `vms_reordered` with params `organization_id` and `ids`. The params SHALL hold the ids of the call. A failed call SHALL send no notification.

#### Scenario: Organizations reordered
- **GIVEN** two clients are connected
- **WHEN** one client calls `reorder_organizations` with `{"ids": [2, 1]}`
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "organizations_reordered", "params": {"ids": [2, 1]}}`

#### Scenario: VMs reordered
- **GIVEN** two clients are connected
- **WHEN** one client calls `reorder_vms` with `{"organization_id": 1, "ids": [2, 1]}`
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vms_reordered", "params": {"organization_id": 1, "ids": [2, 1]}}`

#### Scenario: Rejected reorder
- **GIVEN** two clients are connected
- **WHEN** one client calls `reorder_organizations` with `{"ids": [1]}` and the table has two organizations
- **THEN** no client receives `organizations_reordered`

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

### Requirement: Activate organization
The method `activate_organization` with param `id` SHALL make that organization the only active one and SHALL return `null`. It SHALL send no notification. An unknown `id` SHALL fail with error code `-32602` and SHALL change no row. The flag SHALL stay after a backend restart.

#### Scenario: Switch the active organization
- **GIVEN** organization 1 is active
- **WHEN** a client calls `activate_organization` with `{"id": 2}`
- **THEN** the call returns `null`
- **AND** a later `list_organizations` has `"active": true` for organization 2 only
- **AND** no client receives a notification

#### Scenario: Unknown organization
- **GIVEN** organization 1 is active
- **WHEN** a client calls `activate_organization` with `{"id": 9}`
- **THEN** the backend answers with error code `-32602`
- **AND** organization 1 stays active

#### Scenario: Restart
- **GIVEN** a client called `activate_organization` with `{"id": 2}`
- **WHEN** the backend restarts and syncs `config.yaml`
- **THEN** `list_organizations` has `"active": true` for organization 2

### Requirement: Activate VM
The method `activate_vm` with param `id` SHALL make that VM the only active VM of its organization and SHALL return `null`. It SHALL not change the active VM of another organization or the active organization. It SHALL send no notification. An unknown `id` SHALL fail with error code `-32602` and SHALL change no row. A deleted VM SHALL leave its organization without an active VM.

#### Scenario: Switch the active VM
- **GIVEN** organization 1 has VMs 1 and 2, VM 1 is active, and VM 3 of organization 2 is active
- **WHEN** a client calls `activate_vm` with `{"id": 2}`
- **THEN** the call returns `null`
- **AND** a later `list_organizations` has `"active_vm_id": 2` for organization 1 and `"active_vm_id": 3` for organization 2

#### Scenario: Unknown VM
- **WHEN** a client calls `activate_vm` with `{"id": 99}`
- **THEN** the backend answers with error code `-32602`

#### Scenario: Active VM deleted
- **GIVEN** VM 2 is the active VM of organization 1
- **WHEN** a client calls `delete_vm` with `{"id": 2}`
- **THEN** a later `list_organizations` has `"active_vm_id": null` for organization 1

### Requirement: Control codeg URL
`.env` SHALL require `CONTROL_CODEG_URL`. It is the address of the control codeg as the browser sees it, for example `http://192.168.0.3:3082`. Compose SHALL pass it to the backend.

#### Scenario: URL missing
- **WHEN** `.env` has no `CONTROL_CODEG_URL` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `CONTROL_CODEG_URL`

### Requirement: Get control
The method `get_control` without params SHALL return `{"url": <CONTROL_CODEG_URL>, "busy": <bool>}`. `busy` SHALL be the busy state of the control codeg.

#### Scenario: Idle control codeg
- **GIVEN** `CONTROL_CODEG_URL` is `http://192.168.0.3:3082` and the control codeg is not busy
- **WHEN** a client calls `get_control`
- **THEN** the result is `{"url": "http://192.168.0.3:3082", "busy": false}`

### Requirement: Control change notification
When the busy state of the control codeg changes, the backend SHALL send `control_updated` with params `{"busy": <bool>}` to every connected client. It SHALL send nothing while the state stays the same.

#### Scenario: Control codeg starts work
- **GIVEN** two clients are connected and the control codeg is not busy
- **WHEN** the control codeg becomes busy
- **THEN** both clients receive `control_updated` with `{"busy": true}`

#### Scenario: No change
- **GIVEN** the control codeg is busy
- **WHEN** the next polling cycle finds it busy again
- **THEN** no client receives `control_updated`

### Requirement: Codeg reachable notification
The backend SHALL send the notification `codeg_reachable` to every connected client when a polling request to the codeg of a VM succeeds after the VM was unreachable. Its params SHALL be `{"id": <VM id>}`.

#### Scenario: Two clients see the return
- **GIVEN** two clients are connected, and VM 1 is running and unreachable
- **WHEN** a polling request to the codeg of VM 1 succeeds
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "codeg_reachable", "params": {"id": 1}}`
