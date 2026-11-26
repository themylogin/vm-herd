# Spec Delta

## ADDED Requirements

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

### Requirement: Work directory of a deleted VM
After the unmount step, the delete of a VM in a `cattle` organization SHALL remove the work directory of the VM with all its content. A missing directory SHALL count as removed. A removal that fails otherwise SHALL stop the delete with the error, and the VM SHALL stay. The delete of a VM in a `pet` organization SHALL keep the work directory.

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

## MODIFIED Requirements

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

### Requirement: Cattle mount on request
On request, the backend SHALL mount a VM of a `cattle` organization with `mount`, `type` `cattle`, `src` the work directory of the VM, `dst` the organization `dst`, `squash`, and `overlay` equal to the `overlay` of the organization when it has one. An organization without `overlay` SHALL send no `overlay` param and no other params. A request for a VM of a `pet` organization SHALL fail without a call to the daemon.

#### Scenario: Mount a cattle VM
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `.env` has `UID=1000` and `GID=1000`, and `truenas` has `dst: /home/themylogin/Dev/truenas` and no `overlay`
- **WHEN** the user mounts the VM `suspicious-cartwright` of `truenas`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/suspicious-cartwright", "dst": "/home/themylogin/Dev/truenas", "squash": {"uid": 1000, "gid": 1000}}`

#### Scenario: Mount a cattle VM with overlay
- **GIVEN** `truenas` has `overlay` with `individual` `{"src": "/home/themylogin/Dev/.vm-herd/overlay/truenas", "directories": [".idea"]}` and `shared` `{"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"}`
- **WHEN** the user mounts the VM `suspicious-cartwright` of `truenas`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/suspicious-cartwright", "overlay": {"individual": {"src": "/home/themylogin/Dev/.vm-herd/overlay/truenas", "directories": [".idea"]}, "shared": {"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"}}, "dst": "/home/themylogin/Dev/truenas", "squash": {"uid": 1000, "gid": 1000}}`

#### Scenario: Overlay with one member
- **GIVEN** `truenas` has `overlay` with only `shared` `{"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"}`
- **WHEN** the user mounts a VM of `truenas`
- **THEN** the `overlay` param is `{"individual": null, "shared": {"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"}}`

#### Scenario: Mount a pet VM
- **WHEN** the user requests a mount of a VM in a `pet` organization
- **THEN** the request fails
- **AND** the backend sends no request to vm-herd-fs
