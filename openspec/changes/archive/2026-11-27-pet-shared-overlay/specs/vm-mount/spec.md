## RENAMED Requirements

- FROM: `### Requirement: Unbind of a deleted cattle VM`
- TO: `### Requirement: Unbind of a deleted VM`

## MODIFIED Requirements

### Requirement: Shared store bind on creation
When an organization of either type has `overlay.shared`, the creation of a VM SHALL call `bind` once, after the work directory exists and before `create_vm`. Its params SHALL be `src` the `shared` `src` and `dst` the work directory of the VM. A failed `bind` SHALL delete the row and the work directory, SHALL send no `create_vm`, and SHALL report the daemon's message. No client SHALL learn about the VM. No other call SHALL send `bind`.

#### Scenario: Cattle VM with a shared store
- **GIVEN** `DATA_DIR` is `/srv/vm-herd` and `truenas` has `overlay` with `shared` `{"src": "/home/themylogin/Dev/truenas-skills"}`
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** the backend sends `bind` with params `{"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/suspicious-cartwright"}`
- **AND** then the vm-herd-vm daemon receives `create_vm`

#### Scenario: Pet VM with a shared store
- **GIVEN** `DATA_DIR` is `/srv/vm-herd` and the `pet` organization `personal` has `dst: /home/themylogin/Dev/%s` and `overlay` with `shared` `{"src": "/home/themylogin/Dev/personal-skills"}`
- **WHEN** the user creates the VM `workstation` in `personal`
- **THEN** the backend sends `bind` with params `{"src": "/home/themylogin/Dev/personal-skills", "dst": "/srv/vm-herd/workdir/personal/workstation"}`
- **AND** then the vm-herd-vm daemon receives `create_vm`
- **AND** then the backend sends `mount` with `type` `pet`, `dst` `/home/themylogin/Dev/workstation` and no `overlay` or `fallback` key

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

### Requirement: Unbind of a deleted VM
After the unmount step, the delete of a VM SHALL call `binds`. When an item has `dst` equal to the work directory of the VM, the backend SHALL call `unbind` with that `dst`. Otherwise it SHALL send no `unbind`. The check SHALL not depend on the type or the current `overlay` of the organization. A failed `binds` or `unbind` SHALL stop the delete with the daemon's message, and the VM and its work directory SHALL stay.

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

#### Scenario: Bound pet
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `mounts` returns the pet item of `workstation` at `/home/themylogin/Dev/workstation`, and `binds` returns `[{"src": "/home/themylogin/Dev/personal-skills", "dst": "/srv/vm-herd/workdir/personal/workstation"}]`
- **WHEN** the user deletes the VM `workstation` of the `pet` organization `personal`
- **THEN** the backend sends `umount` for `/home/themylogin/Dev/workstation`
- **AND** then it sends `unbind` with params `{"dst": "/srv/vm-herd/workdir/personal/workstation"}`
- **AND** `workdir/personal/workstation` exists

#### Scenario: Pet delete
- **GIVEN** `binds` returns `[]`
- **WHEN** the user deletes a VM of the `pet` organization `personal`
- **THEN** the backend sends `binds` and no `unbind`
- **AND** the work directory of the VM exists
