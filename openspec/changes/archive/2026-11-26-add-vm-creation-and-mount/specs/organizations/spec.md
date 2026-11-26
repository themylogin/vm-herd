# Spec Delta

## MODIFIED Requirements

### Requirement: Data directory
`DATA_DIR` in `.env` SHALL be required and SHALL be an absolute path. The directory SHALL hold the database file `vm-herd.db`, the file `config.yaml` and the directory `workdir`. The backend SHALL know the value of `DATA_DIR`, and SHALL use it in every path it sends to vm-herd-fs.

#### Scenario: DATA_DIR missing
- **WHEN** `.env` has no `DATA_DIR` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `DATA_DIR`

#### Scenario: Relative DATA_DIR
- **WHEN** `.env` has `DATA_DIR=./data`
- **THEN** the backend does not start, and the error names `DATA_DIR`

### Requirement: Organization table sync
On each start, the backend SHALL store every organization of `config.yaml` in the `organization` table with `name`, `title`, `order`, `type` and `dst`. `order` is the position in the file, from 0. A known name SHALL keep its `id`. Its `title`, `order`, `type` and `dst` SHALL follow the file. A row whose name is no longer in the file SHALL stay unchanged.

#### Scenario: New organization
- **GIVEN** the table has `truenas` with id 1
- **WHEN** the backend starts with `personal` added to the file
- **THEN** the table has `truenas` with id 1 and `personal` with a new id, `type` `pet` and `dst` `/home/themylogin/Dev/%s`

#### Scenario: Title and order change
- **WHEN** the file renames `truenas` to `title: iX` and moves it to the second position
- **THEN** after the next start, `truenas` has title `iX` and order 1

#### Scenario: dst change
- **WHEN** the file changes the `dst` of `truenas` to `/home/themylogin/Dev/ix`
- **THEN** after the next start, `truenas` has `dst` `/home/themylogin/Dev/ix`

#### Scenario: Organization removed from the file
- **GIVEN** the table has `personal`
- **WHEN** the backend starts with a file without `personal`
- **THEN** the `personal` row is unchanged

### Requirement: VM membership
Each VM SHALL belong to exactly one organization through `vm.organization_id`. Each VM SHALL have a `name` that is unique within its organization.

#### Scenario: Dev seed
- **WHEN** the user runs the dev seed with `truenas=192.168.0.254 personal=192.168.0.198`
- **THEN** VM `192.168.0.254` belongs to `truenas` and VM `192.168.0.198` belongs to `personal`
- **AND** each VM has `name` equal to its `ip`

#### Scenario: Unknown organization in the seed
- **WHEN** the dev seed gets `nope=192.168.0.1`
- **THEN** the seed fails and adds no VM

#### Scenario: Same name in two organizations
- **GIVEN** `truenas` has the VM `box`
- **WHEN** the user creates the VM `box` in `personal`
- **THEN** both VMs exist
