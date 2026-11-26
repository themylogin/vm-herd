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
After the creation of a VM in a `pet` organization, the backend SHALL call `mount` with `type` `pet`, `src` the work directory of the VM, `dst` the organization `dst` with `%s` replaced by the VM name, and no other params. A failed call SHALL keep the VM and SHALL report the daemon's error to the caller.

#### Scenario: Pet created
- **GIVEN** `DATA_DIR` is `/srv/vm-herd` and `personal` is a `pet` organization with `dst: /home/themylogin/Dev/%s`
- **WHEN** the user creates the VM `workstation` in `personal`
- **THEN** the backend sends `mount` with params `{"type": "pet", "src": "/srv/vm-herd/workdir/personal/workstation", "dst": "/home/themylogin/Dev/workstation"}`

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
The creation of a VM in a `cattle` organization SHALL send no vm-herd-fs call.

#### Scenario: Cattle created
- **WHEN** the user creates the VM `suspicious-cartwright` in the `cattle` organization `truenas`
- **THEN** the backend sends no request to vm-herd-fs

### Requirement: Cattle mount on request
On request, the backend SHALL mount a VM of a `cattle` organization with `mount`, `type` `cattle`, `src` the work directory of the VM, `dst` the organization `dst`, and no other params. A request for a VM of a `pet` organization SHALL fail without a call to the daemon.

#### Scenario: Mount a cattle VM
- **GIVEN** `DATA_DIR` is `/srv/vm-herd` and `truenas` has `dst: /home/themylogin/Dev/truenas`
- **WHEN** the user mounts the VM `suspicious-cartwright` of `truenas`
- **THEN** the backend sends `mount` with params `{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/suspicious-cartwright", "dst": "/home/themylogin/Dev/truenas"}`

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
