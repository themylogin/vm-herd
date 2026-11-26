# Tasks

## 1. Environment and schema

- [x] 1.1 Pass `DATA_DIR: ${DATA_DIR:?}` and `VM_HERD_FS_URL: ${VM_HERD_FS_URL:?}` into `backend` in `compose.yaml`, add `WORKDIR_PATH=/data/workdir` to the Dockerfile, and set the absolute `DATA_DIR` and `VM_HERD_FS_URL` in `.env`. In `__main__.py`, reject a `DATA_DIR` that does not start with `/`. Verify that `docker compose config` fails without `VM_HERD_FS_URL`, and that the backend exits with an error that names `DATA_DIR` when it is relative.
- [x] 1.2 Add `type` and `dst` to `Organization`, `name` and nullable `ip` with `UniqueConstraint("organization_id", "name")` to `Vm`, and write the Alembic revision (batch mode: add `name` nullable, `UPDATE vm SET name = ip`, then NOT NULL `name`, nullable `ip`, the unique constraint, and `type`/`dst` with `server_default`). Verify with a pytest that upgrades a database with two seeded rows: both get `name` equal to `ip`, and a second `name` in the same organization raises `IntegrityError`.
- [x] 1.3 Write `type` and `dst` in `sync_organizations`, and set `name=ip` in `seed.py`. Update `tests/conftest.py` helpers (`add_organization` gets `type` and `dst`, `add_vms` sets `name`). Verify with `tests/test_organizations.py`: a new organization gets `type` and `dst`, and a `dst` change in the file reaches the row.

## 2. vm-herd-fs client

- [x] 2.1 Write `vm_herd/vm_herd_fs.py`: `VmHerdFs(url, http)`, `mount(type, src, dst)`, `mounts()`, `VmHerdFsError`, `MountJson`. Verify with `tests/test_vm_herd_fs.py` through `httpx2.MockTransport`: the request goes to `<url>/api` with the JSON-RPC body of the spec, `null` returns, a JSON-RPC error raises `VmHerdFsError` with the daemon's message, `mounts` returns the items, and a refused connection raises `httpx2.ConnectError`.

## 3. Create and mount in the backend

- [x] 3.1 Extend `Context` with `data_dir`, `workdir`, `fs` and `mounted`, give `broadcast` a method name, add `name`, `mounted` and nullable `ip` to `VmJson`, `type` to `OrganizationJson`, and `fs` plus the paths to `create_app`. Update `tests/test_api.py` and `tests/test_activity.py` with a `FakeVmHerdFs` and the new item shapes. Verify that the existing tests pass with the new shapes.
- [x] 3.2 Write the name check and `create_vm` (`vm_herd/mounts.py`, `api.py`, `app.py`). Verify with pytest: a cattle VM returns the item of the spec and sends `vm_created` to two clients and no daemon call; a pet VM sends `mount` with `type` `pet` and `dst % name`; a daemon error returns `-32000` with its message and the VM stays; a duplicate name returns `-32602` that names the VM with one row and no directory; `a/b`, `""`, `.` return `-32602`; an existing directory returns an error and leaves no row; an unknown organization returns `-32602`.
- [x] 3.3 Write `mount_vm` and the mounted tracking. Verify with pytest: a successful mount sends `mount` with `type` `cattle` and the organization `dst`, sets `mounted` of the VM, and broadcasts `vm_updated` for the previous and the new VM; a daemon error returns `-32000` and keeps the state; a pet VM and an unknown id return `-32602`.
- [x] 3.4 Write `load_mounted` and call it in `lifespan` before the poller. Verify with pytest: a `mounts` item with the directory of a VM marks that VM; `src` `null` and a foreign `src` mark nothing; a pet item marks nothing; a raised `httpx2.ConnectError` logs `vm-herd-fs mounts failed` and the app serves `list_vms`.
- [x] 3.5 Skip VMs without `ip` in `poll_once`. Verify with `tests/test_activity.py`: a VM with `ip` `null` gets no `fetch_statuses` call and reports `busy` `false`.

## 4. UI

- [x] 4.1 Add `frontend/src/components/ui/dialog.tsx` and `frontend/src/names.ts` (Docker's adjective and surname lists with a link comment, `randomName(taken)` joined with `-`). Verify that `npm run build` passes in the frontend image and that `randomName(new Set(["a-b"]))` matches `^[a-z]+-[a-z]+$`.
- [x] 4.2 In `main.tsx`: handle `vm_created`, add the `Plus` button labelled "Add VM" after the VM triggers, the dialog with the "Name" field (prefilled for `cattle`, empty for `pet`), the "Create" button, the `role="alert"` error, close and `selectVm` on success. Verify in the dev stack that a cattle dialog shows a generated name, a pet dialog is empty, and a duplicate name keeps the dialog open with the message.
- [x] 4.3 In `main.tsx`: the "Mount" item for `cattle` VMs with `alert` on error, the `HardDrive` icon labelled "Mounted" after the indicator, and no iframe when `ip` is `null`. Verify in the dev stack that a pet tab menu has only "Rename", and that a VM without IP shows no iframe.
- [x] 4.4 Add `tests/e2e/fake_vm_herd_fs.py` and the `vm-herd-fs` service, `VM_HERD_FS_URL` and `DATA_DIR` in `compose.e2e.yaml`. Add e2e tests: cattle prefill, pet prefill, create (tab appears and is current, no iframe), duplicate name, new VM in another browser, mount from the menu (daemon receives `mount_vm` params and the icon moves between `172.30.0.11` and `172.30.0.12`), mount error alert, and no "Mount" item in `Two`. Verify that the e2e run passes, then run `down -v`.
- [x] 4.5 Document `VM_HERD_FS_URL`, the absolute `DATA_DIR`, the `workdir` layout, the `+` button, the "Mount" item, the storage icon, and the hand-made `workdir/truenas/192.168.0.254` directory in `README.md`. Verify that the documented commands run as written.

## 5. Integration

- [x] 5.1 Run `docker compose --profile check run --rm --build check` and the e2e command. Verify that both pass.
- [x] 5.2 Rebuild the dev stack with the placeholder `.env` values (no real daemon; mount calls fail with a connection error until the user sets `VM_HERD_FS_URL` and `DATA_DIR`). Verify that `migrate` passes on the existing database, the backend starts with one `vm-herd-fs mounts failed` warning, and the page serves on port 3081. Ask the user to check the `+` button in both organizations, the dialog, and the "Mount" item.

## Workflow follow-up

- Archive `add-organizations` before this change, so its `organizations`, `vm-api` and `vm-tabs-ui` deltas are in `openspec/specs` when this change's deltas apply.
- Propose the vm-herd-fs change that creates a missing pet `dst`.
