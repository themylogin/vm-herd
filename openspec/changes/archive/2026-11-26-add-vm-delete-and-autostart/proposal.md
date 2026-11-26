# Proposal

## Why

A new VM sits stopped until the user right-clicks it and chooses "Start". The user wants the VM to boot right after its creation, so the IP resolution and the provisioning start on their own. The page also has no way to remove a VM: a VM that is no longer needed keeps its row, its VirtualBox machine, its work directory and its mount forever. Cattle mounts cannot use the vm-herd-fs overlay yet, so IDE directories are lost when the mounted VM changes. Errors reach the user through the browser's native `alert`, which does not fit the page.

## What Changes

- **Start after creation:** `create_vm` starts the machine at vm-herd-vm right after it creates it and mounts a pet. The new VM is running and waits for its IP, so the existing IP resolution and the first provision run follow. A failed start keeps the VM, reports the daemon's message, and leaves the VM stopped.
- **Delete:** the right-click menu of a VM tab gets the item "Delete". A confirmation dialog titled `Delete <title>?` has the buttons "Cancel" and "Delete". The backend then, in this order: cancels a running provision run, destroys the machine at vm-herd-vm (`destroy_vm` powers it off, unregisters it and removes its directory), unmounts the work directory at vm-herd-fs when the daemon shows it, removes the work directory of a `cattle` VM, and deletes the row. A `pet` VM keeps its work directory.
- **Unmount rules:** a `cattle` work directory shown at the organization `dst` is freed with `umount`. For a mount without overlay this leaves `dst` as a plain directory. For a mount with overlay the daemon keeps the view and shows the restored view (overlay directories and shared entries only, `src` `null`). vm-herd-fs refuses `umount` for a pet view, so a `pet` work directory shown at its `dst` is first replaced by a cattle view of the same directory and then unmounted. The work directory is removed only after the unmount, because the view is a passthrough of it.
- **Idempotent delete:** each step tolerates work that an earlier attempt already did. A machine that vm-herd-vm no longer knows, a `dst` that the daemon does not show the VM at, and a missing work directory are not errors. When a step fails, the backend reports the error and keeps the row, so the user can choose "Delete" again. A `delete_vm` for an id that no longer exists returns success.
- **Overlay in the config:** a `cattle` organization in `config.yaml` can have an `overlay` with `individual` (`src`, `directories`) and `shared` (`src`), in the shape of the vm-herd-fs `mount` param. The backend stores it in the database and sends it with every cattle `mount` of that organization. An organization without `overlay` mounts as today. A `pet` organization cannot have one.
- **Squash on every mount:** every vm-herd-fs `mount` carries `squash` with `uid` and `gid` from `UID` and `GID` of `.env`, so the view shows every file as the workstation user. This covers the pet mount at creation, the cattle mount on request, and the cattle mount that frees a pet `dst` during a delete.
- **Error dialog instead of `alert`:** every error that the page showed in a native `alert` (mount, start, stop, refresh, provision again, delete) opens a dialog titled "Error" with the message and a "Close" button. **BREAKING** for the e2e tests that listen for the native dialog.
- **API:** new method `delete_vm` and new notification `vm_deleted`. `create_vm` returns the VM with `running` `true` and `ip_pending` `true`.
- **UI:** "Delete" as the last menu item, the confirmation dialog, the red "Pending" spinner while the call runs, the error dialog. The tab disappears in every open browser. When the current tab disappears, the first tab of the organization becomes current.

Out of scope: a change to vm-herd-vm or vm-herd-fs; creation of the overlay directories (the daemon needs them to exist); removal of the `dst` directory on the workstation; a bulk delete; deletion of an organization.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: the optional `overlay` of a `cattle` organization in `config.yaml`, its validation, and its column in the `organization` table.
- `vm-machines`: `destroy_vm` joins the calls that use the machine name; a new machine is started, not stopped; a new requirement for the machine destruction and the states it ends.
- `vm-mount`: `squash` on every mount from `UID` and `GID`; the `overlay` param of a cattle mount; unmount of the work directory of a deleted VM (cattle with and without overlay, and pet); removal of the work directory of a deleted `cattle` VM.
- `vm-provisioning`: a delete ends an active provision run of the VM.
- `vm-api`: the new method `delete_vm`, the new notification `vm_deleted`, and the changed `create_vm` result and flow.
- `vm-tabs-ui`: the error dialog that replaces every `alert`, the "Delete" menu item with its confirmation dialog and pending state, the disappearing tab, and the started state of a new VM tab.

## Impact

- Backend: `vm_herd/organizations.py` (overlay models, sync), `vm_herd/models.py` and a new Alembic revision (`organization.overlay`), `vm_herd/api.py` (`create_vm`, `mount_vm`, new `delete_vm`), `vm_herd/app.py` (wiring), `vm_herd/vm_herd_vm.py` (`destroy_vm`), `vm_herd/vm_herd_fs.py` (`umount`, `overlay` and `squash` in `mount` and `MountJson`), `vm_herd/__main__.py` (reads `UID` and `GID`), `compose.yaml` and `compose.e2e.yaml` (`UID` and `GID` in the backend environment), `vm_herd/jsonrpc.py` (`JsonRpcError` carries the error code, so `delete_vm` can tell "no such machine" from a failure).
- Frontend: `frontend/src/main.tsx` (error dialog, confirmation dialog, menu item, `vm_deleted`, current-tab fallback).
- Tests: `tests/conftest.py` fakes gain `destroy_vm` and `umount`; `tests/test_organizations.py`, `tests/test_migrations.py`, `tests/test_api.py`, `tests/test_vm_herd_vm.py`, `tests/test_vm_herd_fs.py`; e2e fakes `tests/e2e/fake_vm_herd_vm.py` and `tests/e2e/fake_vm_herd_fs.py`; `tests/e2e/config.yaml` (an overlay on `four`); `tests/e2e/test_ui.py` (new tests; alert tests move to the error dialog; tests that create a VM adapt to the started state).
- Docs: `README.md` paragraphs on the config, creation and the right-click menu.
