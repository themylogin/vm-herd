# Spec Delta

## MODIFIED Requirements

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
