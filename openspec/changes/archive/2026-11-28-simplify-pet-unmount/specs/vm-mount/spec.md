## ADDED Requirements

### Requirement: Direct unmount of a deleted pet VM
When the user deletes a VM of a `pet` organization, the backend SHALL call `mounts`. When an item has `dst` equal to the organization `dst` with `%s` replaced by the VM name and `src` equal to the work directory of the VM, the backend SHALL call `umount` with that `dst`. Otherwise it SHALL send no `umount`. The delete SHALL send no `mount`. A failed `mounts` or `umount` SHALL stop the delete with the daemon's message, and the VM SHALL stay.

#### Scenario: Deleted pet is mounted
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `personal` has `dst: /home/themylogin/Dev/%s`, and `mounts` returns `{"type": "pet", "src": "/srv/vm-herd/workdir/personal/workstation", "overlay": null, "dst": "/home/themylogin/Dev/workstation", "squash": {"uid": 1000, "gid": 1000}}`
- **WHEN** the user deletes the VM `workstation` of `personal`
- **THEN** the backend sends `umount` with params `{"dst": "/home/themylogin/Dev/workstation"}`
- **AND** it sends no `mount`

#### Scenario: Pet was never mounted
- **GIVEN** `mounts` returns no item with `dst` `/home/themylogin/Dev/workstation`
- **WHEN** the user deletes the VM `workstation` of `personal`
- **THEN** the backend sends no `mount` and no `umount`

## REMOVED Requirements

### Requirement: Unmount of a deleted pet VM
**Reason**: vm-herd-fs `umount` now removes a pet view, so the cattle `mount` before `umount` has no purpose.
**Migration**: "Direct unmount of a deleted pet VM" replaces it. Use a vm-herd-fs whose `umount` removes a pet.
