## MODIFIED Requirements

### Requirement: Backend user
`.env` SHALL require `UID` and `GID`. The backend, the migration and the seed processes SHALL run as root in their containers. Each directory that the creation of a VM adds under `DATA_DIR` SHALL belong to `UID` and `GID`. The work directory of the new VM SHALL belong to them too. The database file SHALL have no fixed owner.

#### Scenario: UID missing
- **WHEN** `.env` has no `UID` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `UID`

#### Scenario: Work directory owner
- **GIVEN** `.env` has `UID=1000` and `GID=1000`
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** `DATA_DIR/workdir/truenas/suspicious-cartwright` belongs to user 1000 and group 1000 on the workstation

#### Scenario: First VM of the data directory
- **GIVEN** `.env` has `UID=1000` and `GID=1000`, and `DATA_DIR/workdir` does not exist
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** `DATA_DIR/workdir` and `DATA_DIR/workdir/truenas` belong to user 1000 and group 1000 on the workstation

#### Scenario: Processes run as root
- **WHEN** the backend, the migration or the seed container runs
- **THEN** its process has user id 0
