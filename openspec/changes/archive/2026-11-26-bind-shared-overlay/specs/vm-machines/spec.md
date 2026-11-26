## MODIFIED Requirements

### Requirement: Failed machine creation leaves nothing
When the daemon answers `create_vm` with an error or does not answer, the backend SHALL delete the new row and its work directory and SHALL report the daemon's message to the caller. When the creation sent `bind`, the backend SHALL first call `unbind` for the work directory. When that `unbind` fails, the backend SHALL keep the work directory and still report the `create_vm` message. No client SHALL learn about the VM.

#### Scenario: Daemon rejects the name
- **GIVEN** the daemon answers `create_vm` with error `-32602` and message `name: taken`
- **WHEN** the user creates `suspicious-cartwright` in `truenas`
- **THEN** the caller gets an error with message `name: taken`
- **AND** the `vm` table has no row `suspicious-cartwright` in `truenas`
- **AND** `workdir/truenas/suspicious-cartwright` does not exist

#### Scenario: Daemon down
- **GIVEN** nothing listens on `VM_HERD_VM_URL`
- **WHEN** the user creates a VM
- **THEN** the caller gets an error that names the connection failure
- **AND** the `vm` table has no new row

#### Scenario: Bound work directory
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `truenas` has `overlay` with `shared`, and the daemon answers `create_vm` with error `-32602` and message `name: taken`
- **WHEN** the user creates `suspicious-cartwright` in `truenas`
- **THEN** the backend sends `unbind` with params `{"dst": "/srv/vm-herd/workdir/truenas/suspicious-cartwright"}`
- **AND** then `workdir/truenas/suspicious-cartwright` does not exist
- **AND** the caller gets an error with message `name: taken`

#### Scenario: Unbind fails after a failed creation
- **GIVEN** `truenas` has `overlay` with `shared`, the daemon answers `create_vm` with error message `name: taken`, and vm-herd-fs answers `unbind` with an error
- **WHEN** the user creates `suspicious-cartwright` in `truenas`
- **THEN** the caller gets an error with message `name: taken`
- **AND** the `vm` table has no row `suspicious-cartwright` in `truenas`
- **AND** `workdir/truenas/suspicious-cartwright` still exists
