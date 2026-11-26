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
The method `list_vms` SHALL return every row of the `vm` table, ordered by `id`. Each item SHALL have `id`, `organization_id`, `ip`, `title` and `busy`.

#### Scenario: Two VMs
- **GIVEN** the table has VM 1 (`192.168.0.254`, organization 1) and VM 2 (`192.168.0.198`, organization 2)
- **AND** VM 1 is busy
- **WHEN** a client calls `list_vms`
- **THEN** the result is `[{"id": 1, "organization_id": 1, "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true}, {"id": 2, "organization_id": 2, "ip": "192.168.0.198", "title": "192.168.0.198", "busy": false}]`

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
The backend SHALL send the notification `vm_updated` to every connected client when the title or the busy state of a VM changes. Its params SHALL be the VM in the `list_vms` item shape.

#### Scenario: Busy change
- **GIVEN** two clients are connected
- **WHEN** VM 1 becomes busy
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "vm_updated", "params": {"id": 1, "organization_id": 1, "ip": "192.168.0.254", "title": "192.168.0.254", "busy": true}}`

#### Scenario: Rename reaches other clients
- **GIVEN** two clients are connected
- **WHEN** one client renames VM 1
- **THEN** both clients receive `vm_updated` with the new title

#### Scenario: No change
- **WHEN** a polling cycle finds the same busy state as before
- **THEN** the backend sends no notification

### Requirement: List organizations
The method `list_organizations` SHALL return every row of the `organization` table, ordered by `order` and then by `id`. Each item SHALL have `id`, `name` and `title`.

#### Scenario: Two organizations
- **GIVEN** the table has `truenas` (id 1, order 0) and `personal` (id 2, order 1)
- **WHEN** a client calls `list_organizations`
- **THEN** the result is `[{"id": 1, "name": "truenas", "title": "TrueNAS"}, {"id": 2, "name": "personal", "title": "Personal"}]`
