# Proposal

## Why

vm-herd-fs no longer takes `shared` in the `mount` overlay. Its `mount` takes only
`overlay: {"src", "directories"}`, and the shared store moved to the methods `bind`, `unbind` and
`binds`. vm-herd still sends `{"individual", "shared"}`, so every mount of an organization with an
overlay fails. A bind mount also changes the delete: `rm -rf` of a work directory with bind mounts
deletes the files of the shared store.

## What Changes

- `config.yaml` keeps its `overlay` shape: an optional `individual` with `src` and `directories`,
  and an optional `shared` with `src`.
- **BREAKING** A cattle mount sends `overlay.individual` as the vm-herd-fs `overlay` param. An
  organization without `individual` sends no `overlay` param. `shared` never goes to `mount`.
- The creation of a VM in an organization with `overlay.shared` calls `bind` once, with `src` the
  shared `src` and `dst` the work directory. The call comes after the work directory exists and
  before `create_vm`. A failed `bind` leaves nothing, like a failed machine creation.
- A failed machine creation calls `unbind` for the work directory before it removes the directory.
- The delete of a cattle VM calls `binds` after the unmount step. When an item has the work
  directory as `dst`, the backend calls `unbind` with it. Only then it removes the work directory.
  A failed `binds` or `unbind` stops the delete, and the VM stays.
- VMs that exist before this change get no bind. A new entry in the shared store shows only in VMs
  that you create after it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: Config file format describes `overlay` as the vm-herd config, no longer as the
  `mount` param.
- `vm-mount`: Cattle mount on request sends `individual` only. No mount for a new cattle VM allows
  the `bind`. New requirements for the bind on creation and the unbind on delete. Work directory of
  a deleted VM follows the unbind step.
- `vm-machines`: Failed machine creation leaves nothing also removes the bind mounts.
- `vm-api`: Create VM and Delete VM list the bind and unbind steps.

## Impact

- `vm_herd/vm_herd_fs.py`: the overlay type of `mount` and `mounts`, and the methods `bind`,
  `unbind` and `binds`.
- `vm_herd/organizations.py`: a typed form of the stored overlay JSON.
- `vm_herd/api.py`: `create_vm`, `mount_vm` and `delete_vm`.
- `tests/conftest.py`, `tests/test_api.py`, `tests/test_vm_herd_fs.py`: the fake daemon and the
  tests of the new calls.
- `tests/e2e/fake_vm_herd_fs.py`, `tests/e2e/test_ui.py`: `binds` answers, and the overlay test.
- `README.md`: the overlay paragraph, the delete paragraph and the example config.
- Runtime: vm-herd needs a vm-herd-fs with `bind`, `unbind` and `binds` that take `src` and `dst`.
