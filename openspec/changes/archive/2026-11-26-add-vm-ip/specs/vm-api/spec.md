# Spec Delta

## MODIFIED Requirements

### Requirement: List VMs
The method `list_vms` SHALL return every row of the `vm` table, ordered by `id`. Each item SHALL have `id`, `organization_id`, `name`, `ip`, `title`, `busy`, `mounted`, `running` and `ip_pending`. `ip` SHALL be `null` for a VM without an IP. `ip_pending` SHALL be `true` while the backend resolves the IP of the VM.

#### Scenario: Two VMs
- **GIVEN** the table has VM 1 (`192.168.0.254`, organization 1) and VM 2 (`192.168.0.198`, organization 2), both with `name` equal to `ip`
- **AND** VM 1 is running, busy and mounted, and VM 2 is not running
- **WHEN** a client calls `list_vms`
- **THEN** the result is `[{"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": true, "running": true, "ip_pending": false}, {"id": 2, "organization_id": 2, "name": "192.168.0.198", "ip": "192.168.0.198", "title": "192.168.0.198", "busy": false, "mounted": false, "running": false, "ip_pending": false}]`

#### Scenario: VM without IP
- **GIVEN** VM 3 was created through `create_vm`
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 3 has `"ip": null`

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

### Requirement: VM change notification
The backend SHALL send the notification `vm_updated` to every connected client when the title, the busy state, the mounted state, the running state, the `ip` or the `ip_pending` state of a VM changes. Its params SHALL be the VM in the `list_vms` item shape.

#### Scenario: Busy change
- **GIVEN** two clients are connected and VM 1 is running
- **WHEN** VM 1 becomes busy
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_updated", "params": {"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": false, "running": true, "ip_pending": false}}`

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
