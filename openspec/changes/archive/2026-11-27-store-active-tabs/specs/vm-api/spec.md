# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
