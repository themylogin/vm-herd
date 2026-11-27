# Proposal

## Why

vm-herd-fs now accepts a `fallback` store on a cattle `mount`. Each entry of the store, such as `.git`, shows read-only in each project that lacks it, so the IDE keeps its Git roots. vm-herd has no way to configure the store or to send it to the daemon yet.

## What Changes

- **Config:** the `overlay` of a `cattle` organization in `config.yaml` can have a third optional member `fallback` with `src`, an absolute path. A `fallback` with another key, or with a relative `src`, stops the backend at start. An overlay can hold `fallback` alone.
- **Stored overlay:** the `overlay` JSON of the `organization` table holds `fallback`, or `null` when the file has none. The column stays as it is, so no migration is needed.
- **Mount:** a cattle mount of a VM sends `fallback` with the `src` of the organization's `overlay.fallback`. An organization without `overlay.fallback` sends no `fallback` key, so older daemons keep working.
- **`mounts` items:** the client type of a `mounts` item holds `fallback`.

Out of scope:
- A creation of the fallback directory. The daemon needs it to exist, as for the other overlay stores.
- A `fallback` for a `pet` organization. Pets cannot have an `overlay`.
- A change to the bind or delete flows. A delete still uses `umount`, and the daemon then keeps the fallback entries in the restored view.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: the config file format and the overlay validation gain `overlay.fallback`.
- `vm-mount`: the cattle mount sends `fallback` when the organization has `overlay.fallback`.

## Impact

- Backend: `vm_herd/organizations.py` (the `FallbackOverlay` model and `StoredOverlayJson.fallback`), `vm_herd/vm_herd_fs.py` (the `fallback` argument of `mount`, `FallbackJson`, and `MountJson.fallback`), `vm_herd/api.py` (`mount_vm`).
- Tests: `tests/test_organizations.py`, `tests/test_vm_herd_fs.py`, `tests/test_api.py`, the fake in `tests/conftest.py`, `tests/e2e/config.yaml` and `tests/e2e/test_ui.py`.
- Docs: the `config.yaml` section of `README.md`.
- Depends on the vm-herd-fs change `add-fallback-store`. A daemon without it rejects a `mount` that has `fallback`.
