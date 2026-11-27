# vm-mount Specification

## Purpose

Defines the work directory of a VM, how the backend shows it on the workstation through vm-herd-fs, and which VM of a cattle organization is mounted.

## Requirements

### Requirement: vm-herd-fs address
`VM_HERD_FS_URL` in `.env` SHALL be required. It is the base URL of the vm-herd-fs daemon. The backend SHALL send every vm-herd-fs call as a JSON-RPC 2.0 request to `POST <VM_HERD_FS_URL>/api`.

#### Scenario: VM_HERD_FS_URL missing
- **WHEN** `.env` has no `VM_HERD_FS_URL` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `VM_HERD_FS_URL`

#### Scenario: Request path
- **GIVEN** `VM_HERD_FS_URL` is `http://192.168.0.10:8742`
- **WHEN** the backend calls a vm-herd-fs method
- **THEN** it sends `POST http://192.168.0.10:8742/api` with a JSON-RPC 2.0 body

### Requirement: Work directory
A new VM SHALL get the directory `<DATA_DIR>/workdir/<organization name>/<VM name>`. Its parents SHALL be created when they are missing. When the directory cannot be created, the VM SHALL not exist.

#### Scenario: First VM of an organization
- **GIVEN** `DATA_DIR` is `/srv/vm-herd` and `workdir/truenas` does not exist
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** `/srv/vm-herd/workdir/truenas/suspicious-cartwright` exists

#### Scenario: Directory exists
- **GIVEN** `workdir/truenas/suspicious-cartwright` exists and no VM has that name
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** the creation fails with an error that names the directory
- **AND** the `vm` table has no row for it

### Requirement: Pet mount on creation
After the creation of a VM in a `pet` organization, the backend SHALL call `mount` with `type` `pet`, `src` the work directory of the VM, `dst` the organization `dst` with `%s` replaced by the VM name, `squash`, and no other params. A failed call SHALL keep the VM and SHALL report the daemon's error to the caller.

#### Scenario: Pet created
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `.env` has `UID=1000` and `GID=1000`, and `personal` is a `pet` organization with `dst: /home/themylogin/Dev/%s`
- **WHEN** the user creates the VM `workstation` in `personal`
- **THEN** the backend sends `mount` with params `{"type": "pet", "src": "/srv/vm-herd/workdir/personal/workstation", "dst": "/home/themylogin/Dev/workstation", "squash": {"uid": 1000, "gid": 1000}}`

#### Scenario: Daemon rejects the mount
- **GIVEN** the daemon answers `mount` with error `-32602` and message `dst: not a directory`
- **WHEN** the user creates the VM `workstation` in `personal`
- **THEN** the VM exists in the table and its directory exists
- **AND** the caller gets an error with message `dst: not a directory`

#### Scenario: Daemon down
- **GIVEN** nothing listens on `VM_HERD_FS_URL`
- **WHEN** the user creates the VM `workstation` in `personal`
- **THEN** the VM exists
- **AND** the caller gets an error that names the connection failure

### Requirement: No mount for a new cattle VM
The creation of a VM in a `cattle` organization SHALL send no `mount`. Its only vm-herd-fs call SHALL be the `bind` of the shared store, when the organization has `overlay.shared`.

#### Scenario: Cattle created
- **GIVEN** the `cattle` organization `truenas` has no `overlay`
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** the backend sends no request to vm-herd-fs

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

### Requirement: Cattle mount on request
On request, the backend SHALL mount a VM of a `cattle` organization with `mount`, `type` `cattle`, `src` the work directory of the VM, `dst` the organization `dst`, `squash`, `overlay` equal to `overlay.individual` when the organization has one, and `fallback` equal to `overlay.fallback` when it has one. Without them it SHALL send no `overlay` or `fallback` key. `overlay.shared` SHALL never go to `mount`. A request for a VM of a `pet` organization SHALL fail without a call to the daemon.

#### Scenario: Mount a cattle VM
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `.env` has `UID=1000` and `GID=1000`, and `truenas` has `dst: /home/themylogin/Dev/truenas` and no `overlay`
- **WHEN** the user mounts the VM `suspicious-cartwright` of `truenas`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/suspicious-cartwright", "dst": "/home/themylogin/Dev/truenas", "squash": {"uid": 1000, "gid": 1000}}`

#### Scenario: Mount a cattle VM with overlay
- **GIVEN** `truenas` has `overlay` with `individual` `{"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}` and `shared` `{"src": "/home/themylogin/Dev/truenas-skills"}`
- **WHEN** the user mounts the VM `suspicious-cartwright` of `truenas`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/suspicious-cartwright", "overlay": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}, "dst": "/home/themylogin/Dev/truenas", "squash": {"uid": 1000, "gid": 1000}}`

#### Scenario: Mount a cattle VM with a fallback
- **GIVEN** `truenas` has `overlay` with `individual` `{"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}` and `fallback` `{"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}`
- **WHEN** the user mounts the VM `suspicious-cartwright` of `truenas`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/suspicious-cartwright", "overlay": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}, "fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}, "dst": "/home/themylogin/Dev/truenas", "squash": {"uid": 1000, "gid": 1000}}`

#### Scenario: Overlay with only a fallback
- **GIVEN** `truenas` has `overlay` with only `fallback` `{"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}`
- **WHEN** the user mounts a VM of `truenas`
- **THEN** the `mount` params have `fallback` `{"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}` and no `overlay` key

#### Scenario: Overlay with one member
- **GIVEN** `truenas` has `overlay` with only `shared` `{"src": "/home/themylogin/Dev/truenas-skills"}`
- **WHEN** the user mounts a VM of `truenas`
- **THEN** the `mount` params have no `overlay` key and no `fallback` key

#### Scenario: Fallback store missing at the daemon
- **GIVEN** `truenas` has `overlay.fallback` and the daemon answers `mount` with error `-32602` and a message that names `fallback.src`
- **WHEN** the user mounts a VM of `truenas`
- **THEN** the request fails with a message that names `fallback.src`
- **AND** the mounted VM of `truenas` does not change

#### Scenario: Mount a pet VM
- **WHEN** the user requests a mount of a VM in a `pet` organization
- **THEN** the request fails
- **AND** the backend sends no request to vm-herd-fs

### Requirement: Mounted VM of a cattle organization
For each `cattle` organization, at most one VM SHALL be mounted: the VM whose work directory the daemon shows at the organization `dst`. A successful cattle mount SHALL make that VM the mounted VM of its organization and SHALL unmark the VM that was mounted before. A failed mount SHALL change nothing. VMs of `pet` organizations SHALL never count as mounted.

#### Scenario: Mount replaces the mounted VM
- **GIVEN** VM 1 is the mounted VM of `truenas`
- **WHEN** the user mounts VM 2 of `truenas` and the daemon answers `null`
- **THEN** VM 2 is mounted and VM 1 is not

#### Scenario: Failed mount keeps the state
- **GIVEN** VM 1 is the mounted VM of `truenas`
- **WHEN** the user mounts VM 2 and the daemon answers an error
- **THEN** VM 1 stays mounted and VM 2 is not

#### Scenario: Pet VM
- **GIVEN** the daemon shows the directory of pet VM `workstation` at `/home/themylogin/Dev/workstation`
- **THEN** `workstation` is not mounted

### Requirement: Initial mounted state
On start, the backend SHALL call `mounts` and SHALL mark, for each `cattle` organization, the VM whose work directory is the `src` of the item with the organization `dst`. An item with `src` `null`, or a `src` that is not the work directory of a VM of that organization, SHALL mark nothing. When the call fails, the backend SHALL log a warning, start, and mark nothing.

#### Scenario: Daemon serves a VM directory
- **GIVEN** `mounts` returns one item with `type` `cattle`, `dst` `/home/themylogin/Dev/truenas` and `src` `/srv/vm-herd/workdir/truenas/suspicious-cartwright`
- **WHEN** the backend starts
- **THEN** VM `suspicious-cartwright` of `truenas` is mounted

#### Scenario: Restored view
- **GIVEN** `mounts` returns one item with `dst` `/home/themylogin/Dev/truenas` and `src` `null`
- **WHEN** the backend starts
- **THEN** no VM of `truenas` is mounted

#### Scenario: Daemon down on start
- **GIVEN** nothing listens on `VM_HERD_FS_URL`
- **WHEN** the backend starts
- **THEN** the backend serves requests
- **AND** the log has a warning that names vm-herd-fs
- **AND** no VM is mounted

### Requirement: Squash on every mount
Every `mount` call to vm-herd-fs SHALL carry `squash` with `uid` and `gid` equal to `UID` and `GID` of `.env`. The backend SHALL not start without `UID` and `GID`.

#### Scenario: Squash values
- **GIVEN** `.env` has `UID=1000` and `GID=1000`
- **WHEN** the backend sends any `mount`
- **THEN** its params hold `"squash": {"uid": 1000, "gid": 1000}`

#### Scenario: GID missing in the backend environment
- **WHEN** the backend starts without `GID`
- **THEN** the backend does not start, and the error names `GID`

### Requirement: Unmount of a deleted cattle VM
When the user deletes a VM of a `cattle` organization, the backend SHALL call `mounts`. When an item has the organization `dst` and `src` equal to the work directory of the VM, the backend SHALL call `umount` with that `dst`, with or without an overlay. Otherwise it SHALL send no `umount`. A failed `mounts` or `umount` SHALL stop the delete with the daemon's message, and the VM SHALL stay.

#### Scenario: Deleted VM is mounted without overlay
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `truenas` has `dst: /home/themylogin/Dev/truenas` and no `overlay`, and `mounts` returns `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/box", "overlay": null, "dst": "/home/themylogin/Dev/truenas", "squash": {"uid": 1000, "gid": 1000}}`
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends `umount` with params `{"dst": "/home/themylogin/Dev/truenas"}`
- **AND** no VM of `truenas` is mounted afterwards

#### Scenario: Deleted VM is mounted with overlay
- **GIVEN** `truenas` has an `overlay` and `mounts` returns the item with `src` `/srv/vm-herd/workdir/truenas/box`, that overlay and `dst` `/home/themylogin/Dev/truenas`
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends `umount` with params `{"dst": "/home/themylogin/Dev/truenas"}`
- **AND** a later `mounts` of the daemon shows the item with `src` `null`, so no VM of `truenas` is mounted

#### Scenario: Another VM is mounted
- **GIVEN** `mounts` returns the item with `src` `/srv/vm-herd/workdir/truenas/other` at `/home/themylogin/Dev/truenas`
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends no `umount`
- **AND** `other` stays mounted

#### Scenario: Restored view
- **GIVEN** `mounts` returns the item with `src` `null` at `/home/themylogin/Dev/truenas`
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends no `umount`

#### Scenario: Unmount fails
- **GIVEN** the deleted VM is mounted and the daemon answers `umount` with error `-32000` and message `unmount /home/themylogin/Dev/truenas: EBUSY`
- **WHEN** the user deletes the VM `box`
- **THEN** the caller gets an error with message `unmount /home/themylogin/Dev/truenas: EBUSY`
- **AND** the VM `box` exists and its work directory exists

### Requirement: Unmount of a deleted pet VM
When the user deletes a VM of a `pet` organization, the backend SHALL call `mounts`. When an item has `dst` equal to the organization `dst` with `%s` replaced by the VM name and `src` equal to the work directory of the VM, the backend SHALL call `umount` with that `dst`. When that item has `type` `pet`, the backend SHALL first call `mount` with `type` `cattle`, `src` the work directory, `dst` that `dst`, `squash`, and no `overlay`. Otherwise it SHALL send no `mount` and no `umount`.

#### Scenario: Deleted pet is mounted
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `.env` has `UID=1000` and `GID=1000`, `personal` has `dst: /home/themylogin/Dev/%s`, and `mounts` returns `{"type": "pet", "src": "/srv/vm-herd/workdir/personal/workstation", "overlay": null, "dst": "/home/themylogin/Dev/workstation", "squash": {"uid": 1000, "gid": 1000}}`
- **WHEN** the user deletes the VM `workstation` of `personal`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/personal/workstation", "dst": "/home/themylogin/Dev/workstation", "squash": {"uid": 1000, "gid": 1000}}`
- **AND** then `umount` with params `{"dst": "/home/themylogin/Dev/workstation"}`

#### Scenario: Earlier delete failed after the replacement
- **GIVEN** `mounts` returns `{"type": "cattle", "src": "/srv/vm-herd/workdir/personal/workstation", "overlay": null, "dst": "/home/themylogin/Dev/workstation", "squash": {"uid": 1000, "gid": 1000}}`
- **WHEN** the user deletes the VM `workstation` of `personal`
- **THEN** the backend sends no `mount` and sends `umount` with params `{"dst": "/home/themylogin/Dev/workstation"}`

#### Scenario: Pet was never mounted
- **GIVEN** `mounts` returns no item with `dst` `/home/themylogin/Dev/workstation`
- **WHEN** the user deletes the VM `workstation` of `personal`
- **THEN** the backend sends no `mount` and no `umount`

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

### Requirement: Work directory of a deleted VM
After the unbind step, the delete of a VM in a `cattle` organization SHALL remove the work directory of the VM with all its content. A missing directory SHALL count as removed. A removal that fails otherwise SHALL stop the delete with the error, and the VM SHALL stay. The delete of a VM in a `pet` organization SHALL keep the work directory.

#### Scenario: Cattle directory removed
- **GIVEN** `workdir/truenas/box` holds files
- **WHEN** the user deletes the VM `box` of `truenas` and every step succeeds
- **THEN** `workdir/truenas/box` does not exist

#### Scenario: Files of the VM's root removed
- **GIVEN** `workdir/truenas/box/middleware` and its files belong to root with mode `0755`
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
