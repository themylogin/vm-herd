# organizations Specification

## Purpose

Defines where vm-herd keeps its data, how the organizations are configured and validated, and how each VM belongs to one organization.

## Requirements

### Requirement: Data directory
`DATA_DIR` in `.env` SHALL be required. The directory SHALL hold the database file `vm-herd.db` and the file `config.yaml`.

#### Scenario: DATA_DIR missing
- **WHEN** `.env` has no `DATA_DIR` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `DATA_DIR`

### Requirement: Config file format
`config.yaml` SHALL have one key `organizations`. It maps each organization name to `title`, `type`, `template` and `dst`. `type` SHALL be `cattle` or `pet`. All four fields SHALL be required, non-empty strings.

#### Scenario: Example file
- **GIVEN** `config.yaml` is
  ```yaml
  organizations:
    truenas:
      title: TrueNAS
      type: cattle
      template: "TrueNAS-*"
      dst: /home/themylogin/Dev/truenas
    personal:
      title: Personal
      type: pet
      template: Ubuntu-CLI
      dst: /home/themylogin/Dev/%s
  ```
- **WHEN** the backend starts
- **THEN** the backend accepts the file

### Requirement: Config validation
The backend SHALL validate `config.yaml` on start and SHALL not start when the file is invalid. The error SHALL name the problem. A file is invalid when it has no organization, an unknown key, a duplicate organization name, or an unknown `type`. It is also invalid when `dst` is not an absolute path, contains a NUL byte, or is a `pet` `dst` without `%s`. The backend SHALL not check that `dst` exists.

#### Scenario: No organization
- **WHEN** `config.yaml` has `organizations: {}`
- **THEN** the backend does not start

#### Scenario: Pet without placeholder
- **WHEN** an organization has `type: pet` and `dst: /home/themylogin/Dev`
- **THEN** the backend does not start, and the error names `%s`

#### Scenario: Relative dst
- **WHEN** an organization has `dst: Dev/truenas`
- **THEN** the backend does not start

#### Scenario: Duplicate name
- **WHEN** `config.yaml` has the key `truenas` two times under `organizations`
- **THEN** the backend does not start

#### Scenario: Missing dst directory
- **WHEN** `dst` is `/nonexistent/%s` for a `pet` organization
- **THEN** the backend starts

### Requirement: Organization table sync
On each start, the backend SHALL store every organization of `config.yaml` in the `organization` table with `name`, `title` and `order`. `order` is the position in the file, from 0. A known name SHALL keep its `id`. Its `title` and `order` SHALL follow the file. A row whose name is no longer in the file SHALL stay unchanged.

#### Scenario: New organization
- **GIVEN** the table has `truenas` with id 1
- **WHEN** the backend starts with `personal` added to the file
- **THEN** the table has `truenas` with id 1 and `personal` with a new id

#### Scenario: Title and order change
- **WHEN** the file renames `truenas` to `title: iX` and moves it to the second position
- **THEN** after the next start, `truenas` has title `iX` and order 1

#### Scenario: Organization removed from the file
- **GIVEN** the table has `personal`
- **WHEN** the backend starts with a file without `personal`
- **THEN** the `personal` row is unchanged

### Requirement: VM membership
Each VM SHALL belong to exactly one organization through `vm.organization_id`.

#### Scenario: Dev seed
- **WHEN** the user runs the dev seed with `truenas=192.168.0.254 personal=192.168.0.198`
- **THEN** VM `192.168.0.254` belongs to `truenas` and VM `192.168.0.198` belongs to `personal`

#### Scenario: Unknown organization in the seed
- **WHEN** the dev seed gets `nope=192.168.0.1`
- **THEN** the seed fails and adds no VM
