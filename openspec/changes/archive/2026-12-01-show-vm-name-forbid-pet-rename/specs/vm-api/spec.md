# Spec Delta

## MODIFIED Requirements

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
