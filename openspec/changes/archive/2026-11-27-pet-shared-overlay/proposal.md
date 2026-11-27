# Proposal

## Why

A pet organization cannot have an `overlay`, so its VMs get no shared entries such as skills. Of the
three members, only `shared` can work for a pet. vm-herd-fs refuses `overlay` and `fallback` in a
pet `mount`, but `bind` takes any host directory.

## What Changes

- A `pet` organization can have `overlay` with only `shared`. The backend does not start when a pet
  `overlay` has `individual` or `fallback`. The error names the member.
- The creation of a VM in a pet organization with `overlay.shared` calls `bind` like a cattle
  creation: after the work directory exists and before `create_vm`. The pet `mount` follows as now.
- The delete of a pet VM calls `binds` after the unmount step. When an item has the work directory
  as `dst`, the backend calls `unbind` with it. The work directory of a pet VM stays, as now.
- Pet VMs that exist before this change get no bind.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: Overlay validation and Config validation accept `shared` for a pet and reject
  `individual` and `fallback`.
- `vm-mount`: Shared store bind on creation covers every organization type. The unbind on delete
  covers pet VMs too.
- `vm-api`: Delete VM unbinds the work directory of every VM.

## Impact

- `vm_herd/organizations.py`: the pet overlay validator.
- `vm_herd/api.py`: `delete_vm` runs the unbind step for pets. `create_vm` already binds for every
  type.
- `tests/test_organizations.py`, `tests/test_api.py`: pet overlay validation, pet bind on creation,
  pet unbind on delete.
- `README.md`: the overlay paragraph and the delete paragraph.
- Runtime: no new vm-herd-fs version.
