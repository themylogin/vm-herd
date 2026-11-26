# Proposal

## Why

Today a VM gets into vm-herd only through the dev seed, and its files reach the user only through hand-made mounts. The user wants to add a VM from the page, get a work directory for it, and see that directory on the workstation through vm-herd-fs with one click.

## What Changes

- **UI:** a `+` button at the right end of the VM tabs. It opens a dialog that asks for the VM name. In a `cattle` organization the name is prefilled with a generated `adjective-surname` name, in the style of Docker container names. In a `pet` organization the field is empty.
- **Database:** `vm` gets a `name` column, unique within its organization. `ip` becomes nullable. A new VM has `title` equal to `name` and no `ip`. Existing rows get `name` from `ip`.
- **Work directory:** a new VM gets the directory `DATA_DIR/workdir/<organization>/<name>`. A name that another VM of the organization has creates nothing: no row, no directory.
- **BREAKING:** `DATA_DIR` in `.env` must be an absolute path, the same on this machine and on the host of vm-herd-fs. The backend gets it as an environment variable and sends `DATA_DIR/workdir/<organization>/<name>` as the mount `src`.
- **vm-herd-fs:** new required `VM_HERD_FS_URL` in `.env`, the address of the vm-herd-fs daemon. The backend speaks its JSON-RPC API (`mount`, `mounts`).
- **Pet organizations:** right after the creation the backend sends `mount` with `type` `pet`, the VM directory as `src`, and `dst % name` of the organization as `dst`.
- **Cattle organizations:** the creation sends no mount. The right-click menu of a cattle VM tab gets the item "Mount", which sends `mount` with `type` `cattle`, the VM directory as `src`, and the organization `dst` as `dst`. The backend tracks the mounted VM of each cattle organization. It reads the initial state with `mounts` on start.
- **Mounted indicator:** the mounted VM tab shows a storage icon after the spinner or checkmark. It follows `vm_updated` without a reload.
- **API:** new methods `create_vm` and `mount_vm`, a new notification `vm_created`. VM items get `name` and `mounted`, and `ip` can be `null`. Organization items get `type`.
- **Activity:** a VM without `ip` is never busy and is not polled.
- **Tests:** a mocked vm-herd-fs daemon for the unit tests and the e2e stack.

Out of scope: VM deletion, unmount, rename of `name`, and the `template` field. The daemon rejects a `dst` that does not exist; a separate vm-herd-fs change makes the daemon create a missing pet `dst`. Until then a pet mount fails with the daemon's error, and the VM stays unmounted.

## Capabilities

### New Capabilities

- `vm-mount`: the VM work directory, the vm-herd-fs connection (`VM_HERD_FS_URL`, the `mount` and `mounts` calls), the pet mount on creation, the cattle mount on request, and the tracking of the mounted VM per cattle organization.

### Modified Capabilities

- `organizations`: `DATA_DIR` must be absolute and reaches the backend; the organization table also stores `type` and `dst`. This capability lives in the delta of the change `add-organizations`, which must be archived first.
- `vm-api`: `create_vm`, `mount_vm`, `vm_created`, the `name`, `mounted` and nullable `ip` fields of VM items, the `type` field of organization items, and `vm_updated` on a mount change.
- `vm-activity`: a VM without `ip` is not polled and is not busy.
- `vm-tabs-ui`: the `+` button and the name dialog, the "Mount" menu item, the storage icon, and no iframe for a VM without `ip`.

## Impact

- Backend: new `vm_herd/vm_herd_fs.py` (client) and `vm_herd/mounts.py` (directory, mount, tracking); changes to `models.py`, `api.py`, `app.py`, `activity.py`, `organizations.py`, `seed.py` and `__main__.py`; a new Alembic revision.
- Compose and env: `DATA_DIR` and `VM_HERD_FS_URL` reach the `backend` service. `.env` gets the absolute `DATA_DIR` and `VM_HERD_FS_URL`.
- Frontend: `src/main.tsx`, new `src/names.ts` and `src/components/ui/dialog.tsx`.
- Tests: new `tests/test_vm_herd_fs.py`, `tests/test_mounts.py`, `tests/e2e/fake_vm_herd_fs.py`, a `vm-herd-fs` service in `compose.e2e.yaml`, and new e2e tests.
- Data: the user sets `DATA_DIR` to the absolute path and creates `workdir/truenas/192.168.0.254` by hand if the old cattle VM should mount.
