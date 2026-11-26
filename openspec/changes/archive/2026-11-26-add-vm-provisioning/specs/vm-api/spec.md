# Spec Delta

## MODIFIED Requirements

### Requirement: List VMs
The method `list_vms` SHALL return every row of the `vm` table, ordered by `id`. Each item SHALL have `id`, `organization_id`, `name`, `ip`, `title`, `busy`, `mounted`, `running`, `ip_pending` and `provision`. `ip` SHALL be `null` for a VM without an IP. `ip_pending` SHALL be `true` while the backend resolves the IP of the VM. `provision` SHALL be the provision state of the VM: `null`, `"running"`, `"failed"` or `"done"`.

#### Scenario: Two VMs
- **GIVEN** the table has VM 1 (`192.168.0.254`, organization 1) and VM 2 (`192.168.0.198`, organization 2), both with `name` equal to `ip`
- **AND** VM 1 is running, busy and mounted, and VM 2 is not running
- **WHEN** a client calls `list_vms`
- **THEN** the result is `[{"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": true, "running": true, "ip_pending": false, "provision": null}, {"id": 2, "organization_id": 2, "name": "192.168.0.198", "ip": "192.168.0.198", "title": "192.168.0.198", "busy": false, "mounted": false, "running": false, "ip_pending": false, "provision": null}]`

#### Scenario: VM without IP
- **GIVEN** VM 3 was created through `create_vm`
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 3 has `"ip": null`

#### Scenario: Provisioned VM
- **GIVEN** the last provision run of VM 1 ended with success
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 1 has `"provision": "done"`

### Requirement: VM change notification
The backend SHALL send the notification `vm_updated` to every connected client when the title, the busy state, the mounted state, the running state, the `ip`, the `ip_pending` state or the `provision` state of a VM changes. Its params SHALL be the VM in the `list_vms` item shape.

#### Scenario: Busy change
- **GIVEN** two clients are connected and VM 1 is running
- **WHEN** VM 1 becomes busy
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_updated", "params": {"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": false, "running": true, "ip_pending": false, "provision": null}}`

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

## ADDED Requirements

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
