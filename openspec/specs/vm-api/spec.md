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
The method `list_vms` SHALL return every row of the `vm` table, ordered by `id`. Each item SHALL have `id`, `organization_id`, `name`, `ip`, `title`, `busy` and `mounted`. `ip` SHALL be `null` for a VM without an IP.

#### Scenario: Two VMs
- **GIVEN** the table has VM 1 (`192.168.0.254`, organization 1) and VM 2 (`192.168.0.198`, organization 2), both with `name` equal to `ip`
- **AND** VM 1 is busy and mounted
- **WHEN** a client calls `list_vms`
- **THEN** the result is `[{"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": true}, {"id": 2, "organization_id": 2, "name": "192.168.0.198", "ip": "192.168.0.198", "title": "192.168.0.198", "busy": false, "mounted": false}]`

#### Scenario: VM without IP
- **GIVEN** VM 3 was created through `create_vm`
- **WHEN** a client calls `list_vms`
- **THEN** the item of VM 3 has `"ip": null`

### Requirement: Rename VM
The method `rename_vm` with params `id` and `title` SHALL store `title` in the `title` column of that VM.

#### Scenario: Rename
- **WHEN** a client calls `rename_vm` with `{"id": 1, "title": "build box"}`
- **THEN** the call returns `null`
- **AND** a later `list_vms` returns `"title": "build box"` for VM 1

#### Scenario: Unknown VM
- **WHEN** a client calls `rename_vm` with an `id` that is not in the table
- **THEN** the backend answers with error code `-32602`

### Requirement: VM change notification
The backend SHALL send the notification `vm_updated` to every connected client when the title, the busy state or the mounted state of a VM changes. Its params SHALL be the VM in the `list_vms` item shape.

#### Scenario: Busy change
- **GIVEN** two clients are connected
- **WHEN** VM 1 becomes busy
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_updated", "params": {"id": 1, "organization_id": 1, "name": "192.168.0.254", "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true, "mounted": false}}`

#### Scenario: Rename reaches other clients
- **GIVEN** two clients are connected
- **WHEN** one client renames VM 1
- **THEN** both clients receive `vm_updated` with the new title

#### Scenario: Mount change
- **GIVEN** VM 1 is the mounted VM of its organization and two clients are connected
- **WHEN** one client mounts VM 2 of the same organization
- **THEN** both clients receive `vm_updated` with `"mounted": false` for VM 1 and `vm_updated` with `"mounted": true` for VM 2

#### Scenario: No change
- **WHEN** a polling cycle finds the same busy state as before
- **THEN** the backend sends no notification

### Requirement: List organizations
The method `list_organizations` SHALL return every row of the `organization` table, ordered by `order` and then by `id`. Each item SHALL have `id`, `name`, `title` and `type`.

#### Scenario: Two organizations
- **GIVEN** the table has `truenas` (id 1, order 0, cattle) and `personal` (id 2, order 1, pet)
- **WHEN** a client calls `list_organizations`
- **THEN** the result is `[{"id": 1, "name": "truenas", "title": "TrueNAS", "type": "cattle"}, {"id": 2, "name": "personal", "title": "Personal", "type": "pet"}]`

### Requirement: Create VM
The method `create_vm` with params `organization_id` and `name` SHALL add a VM with `title` equal to `name` and `ip` `null`, create its work directory, and send `vm_created`. For a `pet` organization it SHALL then mount the VM. On success it SHALL return the VM in the `list_vms` item shape. When the mount fails, it SHALL answer with error code `-32000` and the daemon's message, and the VM SHALL stay.

#### Scenario: Create a cattle VM
- **GIVEN** organization 1 is `truenas` with `type` `cattle` and has no VMs
- **WHEN** a client calls `create_vm` with `{"organization_id": 1, "name": "suspicious-cartwright"}`
- **THEN** the result is `{"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "ip": null, "title": "suspicious-cartwright", "busy": false, "mounted": false}`
- **AND** a later `list_vms` contains that item

#### Scenario: Pet mount fails
- **GIVEN** organization 2 is `personal` with `type` `pet` and the daemon answers `mount` with an error with message `dst: not a directory`
- **WHEN** a client calls `create_vm` with `{"organization_id": 2, "name": "workstation"}`
- **THEN** the backend answers with error code `-32000` and message `dst: not a directory`
- **AND** a later `list_vms` contains `workstation` with `"mounted": false`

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
The backend SHALL send the notification `vm_created` to every connected client when a VM is added. Its params SHALL be the VM in the `list_vms` item shape.

#### Scenario: Creation reaches other clients
- **GIVEN** two clients are connected
- **WHEN** one client creates the VM `suspicious-cartwright` in organization 1
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_created", "params": {"id": 1, "organization_id": 1, "name": "suspicious-cartwright", "ip": null, "title": "suspicious-cartwright", "busy": false, "mounted": false}}`
