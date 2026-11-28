# Proposal

## Why

The delete of a pet VM mounts the view as `cattle` before it sends `umount`. This step exists only because vm-herd-fs refused to unmount a pet view. vm-herd-fs now accepts `umount` on a pet `dst`: it removes the pet item from `state.json` and unmounts `dst`. The extra `mount` is dead weight.

## What Changes

- The delete of a pet VM sends `umount` directly for the `mounts` item with the pet `dst` and the VM work directory as `src`.
- The backend no longer sends `mount` with `type` `cattle` during a pet delete.
- The retry case for a delete that failed after the cattle replacement goes away.
- This needs a vm-herd-fs whose `umount` removes a pet.

## Capabilities

### New Capabilities

### Modified Capabilities
- `vm-mount`: "Direct unmount of a deleted pet VM" replaces "Unmount of a deleted pet VM". It drops the cattle `mount` before `umount`.

## Impact

- `vm_herd/api.py`: the unmount step of `delete_vm`.
- `tests/test_api.py`: the pet delete tests.
