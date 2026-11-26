## ADDED Requirements

### Requirement: Shared store bind on creation
When a `cattle` organization has `overlay.shared`, the creation of a VM SHALL call `bind` once, after the work directory exists and before `create_vm`. Its params SHALL be `src` the `shared` `src` and `dst` the work directory of the VM. A failed `bind` SHALL delete the row and the work directory, SHALL send no `create_vm`, and SHALL report the daemon's message. No client SHALL learn about the VM. No other call SHALL send `bind`.

#### Scenario: Cattle VM with a shared store
- **GIVEN** `DATA_DIR` is `/srv/vm-herd` and `truenas` has `overlay` with `shared` `{"src": "/home/themylogin/Dev/truenas-skills"}`
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** the backend sends `bind` with params `{"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/suspicious-cartwright"}`
- **AND** then the vm-herd-vm daemon receives `create_vm`

#### Scenario: Overlay without shared
- **GIVEN** `truenas` has `overlay` with only `individual`
- **WHEN** the user creates a VM in `truenas`
- **THEN** the backend sends no request to vm-herd-fs

#### Scenario: Bind fails
- **GIVEN** the vm-herd-fs daemon answers `bind` with error `-32000` and message `.claude: is a symlink`
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** the caller gets an error with message `.claude: is a symlink`
- **AND** the vm-herd-vm daemon receives no `create_vm`
- **AND** the `vm` table has no row `suspicious-cartwright` in `truenas`
- **AND** `workdir/truenas/suspicious-cartwright` does not exist

#### Scenario: Mount sends no bind
- **GIVEN** `truenas` has `overlay` with `shared`
- **WHEN** the user mounts a VM of `truenas`
- **THEN** the backend sends no `bind`

### Requirement: Unbind of a deleted cattle VM
After the unmount step, the delete of a VM in a `cattle` organization SHALL call `binds`. When an item has `dst` equal to the work directory of the VM, the backend SHALL call `unbind` with that `dst`. Otherwise it SHALL send no `unbind`. The check SHALL not depend on the current `overlay` of the organization. A failed `binds` or `unbind` SHALL stop the delete with the daemon's message, and the VM and its work directory SHALL stay.

#### Scenario: Bound work directory
- **GIVEN** `DATA_DIR` is `/srv/vm-herd` and `binds` returns `[{"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/box"}]`
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends `unbind` with params `{"dst": "/srv/vm-herd/workdir/truenas/box"}`
- **AND** only then it removes `workdir/truenas/box`
- **AND** `/home/themylogin/Dev/truenas-skills` keeps all its files

#### Scenario: Bind of another VM
- **GIVEN** `binds` returns only an item with `dst` `/srv/vm-herd/workdir/truenas/other`
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends no `unbind`

#### Scenario: Shared store removed from the config
- **GIVEN** `truenas` has no `overlay` and `binds` returns an item with `dst` `/srv/vm-herd/workdir/truenas/box`
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends `unbind` with params `{"dst": "/srv/vm-herd/workdir/truenas/box"}`

#### Scenario: Unbind fails
- **GIVEN** `binds` returns an item with `dst` `/srv/vm-herd/workdir/truenas/box` and the daemon answers `unbind` with error `-32000` and message `unbind: EINVAL`
- **WHEN** the user deletes the VM `box`
- **THEN** the caller gets an error with message `unbind: EINVAL`
- **AND** the VM `box` exists and `workdir/truenas/box` exists

#### Scenario: Pet delete
- **WHEN** the user deletes a VM of the `pet` organization `personal`
- **THEN** the backend sends no `binds` and no `unbind`

## MODIFIED Requirements

### Requirement: No mount for a new cattle VM
The creation of a VM in a `cattle` organization SHALL send no `mount`. Its only vm-herd-fs call SHALL be the `bind` of the shared store, when the organization has `overlay.shared`.

#### Scenario: Cattle created
- **GIVEN** the `cattle` organization `truenas` has no `overlay`
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** the backend sends no request to vm-herd-fs

### Requirement: Cattle mount on request
On request, the backend SHALL mount a VM of a `cattle` organization with `mount`, `type` `cattle`, `src` the work directory of the VM, `dst` the organization `dst`, `squash`, and `overlay` equal to `overlay.individual` of the organization when it has one. An organization without `overlay.individual` SHALL send no `overlay` param and no other params. `overlay.shared` SHALL never go to `mount`. A request for a VM of a `pet` organization SHALL fail without a call to the daemon.

#### Scenario: Mount a cattle VM
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `.env` has `UID=1000` and `GID=1000`, and `truenas` has `dst: /home/themylogin/Dev/truenas` and no `overlay`
- **WHEN** the user mounts the VM `suspicious-cartwright` of `truenas`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/suspicious-cartwright", "dst": "/home/themylogin/Dev/truenas", "squash": {"uid": 1000, "gid": 1000}}`

#### Scenario: Mount a cattle VM with overlay
- **GIVEN** `truenas` has `overlay` with `individual` `{"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}` and `shared` `{"src": "/home/themylogin/Dev/truenas-skills"}`
- **WHEN** the user mounts the VM `suspicious-cartwright` of `truenas`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/suspicious-cartwright", "overlay": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}, "dst": "/home/themylogin/Dev/truenas", "squash": {"uid": 1000, "gid": 1000}}`

#### Scenario: Overlay with one member
- **GIVEN** `truenas` has `overlay` with only `shared` `{"src": "/home/themylogin/Dev/truenas-skills"}`
- **WHEN** the user mounts a VM of `truenas`
- **THEN** the `mount` params have no `overlay` key

#### Scenario: Mount a pet VM
- **WHEN** the user requests a mount of a VM in a `pet` organization
- **THEN** the request fails
- **AND** the backend sends no request to vm-herd-fs

### Requirement: Work directory of a deleted VM
After the unbind step, the delete of a VM in a `cattle` organization SHALL remove the work directory of the VM with all its content. A missing directory SHALL count as removed. A removal that fails otherwise SHALL stop the delete with the error, and the VM SHALL stay. The delete of a VM in a `pet` organization SHALL keep the work directory.

#### Scenario: Cattle directory removed
- **GIVEN** `workdir/truenas/box` holds files
- **WHEN** the user deletes the VM `box` of `truenas` and every step succeeds
- **THEN** `workdir/truenas/box` does not exist

#### Scenario: Directory already gone
- **GIVEN** `workdir/truenas/box` does not exist
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the delete succeeds

#### Scenario: Pet directory kept
- **GIVEN** `workdir/personal/workstation` holds files
- **WHEN** the user deletes the VM `workstation` of `personal`
- **THEN** `workdir/personal/workstation` and its files still exist

#### Scenario: Removal fails
- **GIVEN** a file in `workdir/truenas/box` cannot be removed by the backend user
- **WHEN** the user deletes the VM `box`
- **THEN** the caller gets an error that names the file
- **AND** the VM `box` exists
