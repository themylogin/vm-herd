# Spec Delta

## MODIFIED Requirements

### Requirement: List VMs
The method `list_vms` SHALL return every row of the `vm` table, ordered by `order` and then by `id`. Each item SHALL have `id`, `organization_id`, `name`, `ip`, `title`, `busy`, `mounted`, `running`, `ip_pending` and `provision`. `ip` SHALL be `null` for a VM without an IP. `ip_pending` SHALL be `true` while the backend resolves the IP of the VM. `provision` SHALL be the provision state of the VM: `null`, `"running"`, `"failed"` or `"done"`.

#### Scenario: Two VMs
- **GIVEN** the table has VM 1 (`192.168.0.254`, organization 1) and VM 2 (`192.168.0.198`, organization 2), both with `name` equal to `ip`
- **AND** VM 1 is running, busy and mounted, and VM 2 is not running
- **WHEN** a client calls `list_vms`
- **THEN** the result is `[{"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": true, "running": true, "ip_pending": false, "provision": null}, {"id": 2, "organization_id": 2, "name": "192.168.0.198", "ip": "192.168.0.198", "title": "192.168.0.198", "busy": false, "mounted": false, "running": false, "ip_pending": false, "provision": null}]`

#### Scenario: Reordered VMs
- **GIVEN** organization 1 has VM 1 and VM 2
- **WHEN** a client calls `reorder_vms` with `{"organization_id": 1, "ids": [2, 1]}` and then `list_vms`
- **THEN** VM 2 comes before VM 1 in the result

#### Scenario: VM without IP
- **GIVEN** VM 3 was created through `create_vm`
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 3 has `"ip": null`

#### Scenario: Provisioned VM
- **GIVEN** the last provision run of VM 1 ended with success
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 1 has `"provision": "done"`

## ADDED Requirements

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
