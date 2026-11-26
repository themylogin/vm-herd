# Design

## Context

- **Create flow:** `api.create_vm` adds the row, makes the directory, commits, calls `create_vm` at vm-herd-vm, broadcasts `vm_created`, mounts a pet, returns `Success(vm_json(...))`. `running` and `ip_pending` live in `Context` (`running: dict[int, bool]`, `ip_pending: set[int]`). `api.start_vm` sets both and broadcasts `vm_updated`; `ips.run` resolves every pending VM every 5 seconds and starts the first provision run when `provision_state` is `None`.
- **Provision runs:** `provision.start` puts an `asyncio.Task` into `context.provisions[vm_id]`. The task kills the `ansible-playbook` process on `CancelledError` and pops itself in `finally`. `lifespan` cancels the tasks on shutdown.
- **Config:** `OrganizationConfig` is a pydantic model with `extra="forbid"`, `title`, `type`, `template`, `dst` and two validators. `sync_organizations` copies the fields onto `Organization` rows. The `organization` table has no overlay column. Revisions live in `migrations/versions/` as `%Y-%m-%d_%H-%M-<slug>.py` and use batch mode for SQLite.
- **vm-herd-vm:** `destroy_vm` with `name` powers the machine off, waits the VirtualBox lock out, unregisters with `--delete`, and removes `<vm.directory>/<name>`. It returns `null`. When VirtualBox does not know the name and no directory is left, it answers `-32602` `No VM named '<name>'`. Failures are `-32000`.
- **vm-herd-fs:** `mount` takes `type`, `src`, `dst`, and optional `overlay` (`individual: {src, directories}`, `shared: {src}`, each nullable) and `squash` (`{uid, gid}`: every file shows as that owner, new files get owner 0:0 on disk). The backend sends `type`, `src`, `dst` only. After a cattle `mount` with `overlay`, `state.json` holds the `dst`; after one without, it does not. `umount` on a `dst` in `state.json` replaces the view in place with the restored view (`src` `null`, overlay directories and shared entries only). `umount` on a `dst` not in `state.json` unmounts and leaves a plain directory; open files do not block it. `umount` refuses a pet view with `-32000`. A cattle `mount` without `overlay` at a pet `dst` replaces the view in place and removes the `dst` from `state.json`. `mounts` lists every served view with `type`, `src` (`null` for a restored view), `overlay` and `dst`. The view is a passthrough of `src`: a removed `src` makes every path in `dst` fail. `src` and the overlay stores must exist.
- **UID and GID:** `.env` requires them; `compose.yaml` passes them as build args that create the container user. The backend process does not see them as environment variables.
- **JSON-RPC client:** `JsonRpcError(message)` carries no code. `templates.py` raises it for an invalid template too.
- **Mounted state:** `context.mounted: dict[int, int]` (organization id → VM id) is set by `mount_vm` and `mounts.load_mounted`; a `mounts` item with `src` `null` marks nothing.
- **UI:** `main.tsx` keeps `vms` in a module store fed by `vm_created` and `vm_updated`. `act` and `power` call `alert(message)` on error; `power` also adds the id to `pending` while a call runs. Two shadcn `Dialog`s exist: the "New VM" form and the provision terminal. `current` is `currentVms[organizationId] ?? firstVm(organizationId)`.
- **Tests:** unit tests use `FakeVmHerdFs` and `FakeVmHerdVm` from `tests/conftest.py`; e2e tests use the fakes in `tests/e2e/` with `/control/*` routes. Three e2e tests listen for the native dialog with `page.on("dialog", ...)` or `page.expect_event("dialog")`. `ensure_vm` in `test_ui.py` creates a VM through the RPC and the IP and provision tests then choose "Start" on it.

## Goals / Non-Goals

**Goals:**
- A delete that the user can repeat after any failure, with each step a no-op when its work is done.
- The work directory is removed only when no VM and no view uses it.
- One `umount` call frees a cattle `dst` whether the mount had an overlay or not.
- No native browser dialog on the page.

**Non-Goals:**
- Changes to vm-herd-vm or vm-herd-fs. The `-32602` answer and the pet unmount procedure are used as documented.
- Creating the overlay directories or the `dst`. The daemon rejects a mount whose stores are missing; the user creates them, as the README says for `dst`.
- Removal of the `dst` directory on the workstation.
- A delete that continues past a failed step. The first failure stops the delete.

## Decisions

**Start after the pet mount, before the result.** `create_vm` keeps its order up to the pet mount, then calls `context.vm.start_vm(machine_name)`, sets `running[vm.id] = True`, adds `ip_pending`, broadcasts `vm_updated`, and returns `vm_json` (now `running` `true`, `ip_pending` `true`). A failed start returns `Error(-32000, str(error))` and leaves the VM stopped.
- Mount first: a pet is mounted only at creation, so a start failure before the mount would leave a pet with no way to mount it. A start failure after the mount is repaired with "Start" from the menu.
- `vm_created` keeps `running` `false` and the start sends `vm_updated`. Alternative: start first and send one `vm_created` with `running` `true`. Rejected: the failure branches then need two shapes of `vm_created`.
- Alternative: let the page call `start_vm` after `create_vm`. Rejected: the second browser would see a stopped VM until the first browser's call returns, and a closed dialog would skip the start.

**Overlay config.** Pydantic models in `organizations.py`, all `extra="forbid"`: `IndividualOverlay(src: str, directories: list[str] = Field(min_length=1))`, `SharedOverlay(src: str)`, `Overlay(individual: IndividualOverlay | None = None, shared: SharedOverlay | None = None)`. `OrganizationConfig.overlay: Overlay | None = None`. Validators: each `src` absolute without NUL (same rule as `dst`), each directory name non-empty without `/`, and a model validator that rejects `overlay` on a `pet` ("overlay is only allowed for a cattle organization"). Nothing checks that the stores exist, like `dst`.
- The shape mirrors the daemon param one to one, so the stored JSON goes to `mount` unchanged and the README can point at the vm-herd-fs README for the semantics.
- Alternative: let `overlay` be a free `dict`. Rejected: a typo like `directorys` would surface only as a daemon `-32602` at the first mount, not at start.

**`organization.overlay` column.** `Organization.overlay: Mapped[str | None] = mapped_column(Text)`, JSON of `Overlay.model_dump()` (members `null` when absent) or `None`. New revision `migrations/versions/2026-11-26_<HH-MM>-add_organization_overlay.py`: `batch_alter_table("organization")` adds the nullable `Text` column; downgrade drops it. `sync_organizations` writes `json.dumps(organization.overlay.model_dump())` or `None`.
- A nullable column needs no `server_default` and no backfill, unlike `template`.
- Alternative: a `JSON` column type. Rejected: SQLite stores it as text anyway, and `Text` keeps the model free of dialect types.

**`VmHerdFs(url, http, uid, gid)` and `mount(type, src, dst, overlay=None)`.** The client keeps `uid` and `gid`. `mount` builds `{"type", "src", "dst", "squash": {"uid", "gid"}}` and adds `"overlay": overlay` only when it is not `None`. Every mount gets `squash`, the pet mount, the cattle mount and the cattle mount that frees a pet `dst` included. `OverlayJson` and `SquashJson` TypedDicts type the params and `MountJson.overlay` / `MountJson.squash`. `__main__` reads `int(os.environ["UID"])` and `int(os.environ["GID"])`; `compose.yaml` adds `UID: ${UID:?}` and `GID: ${GID:?}` to the `backend` environment and `compose.e2e.yaml` sets `UID: 1000` and `GID: 1000`.
- Alternative: `os.getuid()` and `os.getgid()`, because the container user already comes from `UID` and `GID`. Rejected: the user asked for the `.env` values, and the e2e backend would otherwise send a uid that depends on the image.
- Alternative: `squash` from the config per organization. Rejected: not asked; one owner for every view is the stated rule. `api.mount_vm` passes `json.loads(organization.overlay)` when the row has one. `load_mounted` and `delete_vm` read `src` and `dst` only.
- Alternative: always send `"overlay": null`. Rejected: changes the recorded params of every existing mount test for no gain. `squash` does change them, and that is wanted.

**`JsonRpcError` carries the code.** `JsonRpcError(message, code=-32000)` stores `self.code`; `JsonRpcClient.call` passes `body["error"]["code"]`. `templates.py` keeps `JsonRpcError(message)`, which the API already maps to `-32000`. `super().__init__(message)` keeps `repr` as `JsonRpcError('...')`, so the `caplog` assertion in `tests/test_ips.py` holds.
- Alternative: check `list_vms` for the machine before `destroy_vm`. Rejected: a second request, a race with the daemon, and it misses the leftover-directory case that `destroy_vm` cleans.

**Daemon clients.** `VmHerdVm.destroy_vm(name)` calls `destroy_vm` with `{"name": name}`. `VmHerdFs.umount(dst)` calls `umount` with `{"dst": dst}`. Both return `None`.

**`api.delete_vm(context, id)`.** Steps, each a no-op when its work is done:
1. Load the VM and its organization. No row → `Success(None)`. Two browsers can delete the same VM; the second must not see an error.
2. `context.provisions.pop(id, None)`; cancel the task and `await` it, so the playbook process is gone before the machine is destroyed.
3. `context.vm.destroy_vm(machine_name)`. `JsonRpcError` with `code == -32602` → continue. Other `JsonRpcError` or `httpx2.HTTPError` → `Error(-32000, str(error))`, return. The daemon powers the machine off itself, so no `stop_vm`.
4. `context.running.pop(id)`, `busy.pop(id)`, `ip_pending.discard(id)`, broadcast `vm_updated`. The machine is gone, so these are true even when a later step fails.
5. `context.fs.mounts()`. Target `dst`: the organization `dst` for cattle, `dst.replace("%s", vm.name)` for a pet. Find the item with that `dst` and `src == context.vm_dir(...)`. None → skip. Item `type` `pet` → `mount("cattle", vm_dir, dst)` first. Then `umount(dst)`; the daemon decides from its own `state.json` whether this unmounts or restores the view, so the backend sends the same call with and without overlay. Keying the replacement on the item type, not the organization type, lets a retry finish a pet delete whose `umount` failed after the replacement. Any `JsonRpcError`/`HTTPError` → `Error(-32000, ...)`, return. On success, drop `context.mounted[organization.id]` when it holds `id` and broadcast `vm_updated`.
   - The daemon listing, not `context.mounted`, decides. It is the truth after a backend restart with a daemon failure on start, and it is the only source for pets.
   - A pet item with `src` equal to the work directory is replaced before `umount`, because `umount` refuses a pet view. The cattle mount of the same `src` keeps the view usable during the switch and drops the pet from `state.json`.
6. Cattle: `await asyncio.to_thread(shutil.rmtree, f"{context.workdir}/{organization}/{name}")`. `context.vm_dir` is the host path for vm-herd-fs; the container sees the work directory under `context.workdir`, the path `create_vm` passes to `os.makedirs`. `FileNotFoundError` → continue. Other `OSError` → `Error(-32000, str(error))`, return. `str(OSError)` names the path that failed. Pet: nothing.
   - After the unmount, so the view never shows a half-removed directory.
   - After `destroy_vm`, so the VM no longer holds the directory over NFS.
7. `delete(Vm).where(Vm.id == id)`, commit, `broadcast(context, "vm_deleted", {"id": id})`, `Success(None)`.
- Alternative: one bulk "best effort" delete that runs every step and reports all failures. Rejected: a removed directory under a still-mounted view, or a destroyed machine behind a row that failed to delete, is harder to reason about than "stop at the first failure, repeat later".
- Alternative: mark the row `deleting` in the database. Rejected: the steps are already idempotent, so no marker is needed; the row itself is the marker.

**Fakes.**
- `FakeVmHerdVm.destroy_vm(name)`: append `("destroy_vm", {"name": name})`, raise `self.error` when set, remove the machine, and raise `JsonRpcError(f"No VM named {name!r}", -32602)` when no machine had the name. Tests put the machine into `vm.machines` first; a second delete then takes the `-32602` branch on its own.
- `FakeVmHerdFs.mount(type, src, dst, overlay=None)`: records `(type, src, dst)` as now; a separate `overlays: list[OverlayJson | None]` keeps the existing `calls` assertions intact. The fake does not add `squash`; the real client does, and `tests/test_vm_herd_fs.py` pins it. `umount(dst)`: append to `umounts: list[str]`; raise `self.error` when set.
- `tests/e2e/fake_vm_herd_vm.py`: `destroy_vm` removes the machine and answers `-32602` when it is missing. `state["errors"]` already covers a forced failure.
- `tests/e2e/fake_vm_herd_fs.py`: `umount` returns `null` and is recorded like `mount`. `set_daemon` in `test_ui.py` gets a `mounts` argument, so a test can show a VM's work directory at a `dst`.
- `tests/e2e/config.yaml`: `four` gets an `overlay` (`individual` `/dev/overlay/four` with `[".idea"]`, `shared` `/dev/shared/four`). `one` stays without, so the existing exact-params mount test holds.

**UI: dialogs instead of native prompts.**
- `failure` state (`useState<string>()`). `act` and `power` call `setFailure(message)` instead of `alert`. A `Dialog` open when `failure` is defined: `DialogTitle` "Error", a paragraph with the message, a "Close" button in the secondary style of the provision dialog. No `alert` remains in `main.tsx`.
- `deleting` state (`useState<Vm>()`). The "Delete" menu item sets it. A `Dialog` open when defined: `DialogTitle` `Delete ${vm.title}?`, buttons "Cancel" (secondary, clears the state) and "Delete" (primary, clears the state and calls `power("delete_vm", id)`). `power` shows the red "Pending" spinner and routes an error to the error dialog.
- Both reuse `frontend/src/components/ui/dialog.tsx`. Alternative: add the shadcn `alert-dialog` component. Rejected: a third dialog style for two small dialogs; the existing `Dialog` already gives role `dialog`, focus trap and the page's look.
- Playwright selects both with `get_by_role("dialog")` and the title text; the three native-dialog tests change to that.

**UI: deletion.**
- `vm_deleted` → `vms.set(vms.get().filter((vm) => vm.id !== params.id))`.
- `current`: when `currentVms[organizationId]` names no VM in `ownVms`, fall back to `firstVm(organizationId)`. `visited` keeps the stale id; `TabsContent` renders from `list`, so the iframe goes with the row.

**e2e helpers.** `ensure_vm` creates the VM and then calls `stop_vm` through the RPC, so the IP and provision tests keep their "Unknown IP" → "Start" → "Waiting for IP" path. The `reset` fixture already resets the fake machines and refreshes, which also ends the IP polling of VMs that a test created and started.

## Risks / Trade-offs

- [`shutil.rmtree` runs as `UID:GID` of the backend; files that the VM wrote over NFS as another owner can fail with `EPERM`] → The error names the file. The user fixes the owner and chooses "Delete" again; every earlier step is a no-op by then.
- [An IDE has a cattle `dst` without overlay open; after `umount` it sees an empty directory] → Same state as after a workstation reboot, which vm-herd-fs documents. With an overlay the IDE keeps its `.idea` directories, which is the point of the overlay. Accepted.
- [The overlay stores do not exist on the workstation] → The first "Mount" fails with the daemon's `-32602` in the error dialog. The README names the directories the user must create.
- [`destroy_vm` waits up to 15 seconds for the VirtualBox lock after the power-off] → The tab shows the red "Pending" spinner; the 600-second client timeout covers it.
- [A `-32602` from `destroy_vm` is read as "no such machine", but the daemon also uses it for a bad param] → The backend sends one fixed param shape, so a param error cannot occur.
- [The provision task is cancelled while `append` writes a line] → `append` is awaited inside the task; cancellation lands at an `await` and the `finally` pops the task. The row is deleted afterwards, so no orphan write follows.
- [Both browsers confirm the same delete] → The second call finds no row and returns `null`; the second browser gets no error dialog.
- [`vm_created` with `running` `false` and `vm_updated` with `running` `true` arrive within milliseconds] → The tab flickers from "Stopped" to the checkmark once. Accepted; the e2e test waits for the final state.
- [Two errors in a row overwrite the error dialog text] → The last message wins. Accepted.

## Migration Plan

1. Add `overlay` to the cattle organizations in `config.yaml` that need it, and create the overlay directories. `UID` and `GID` are already in `.env`.
2. `docker compose up -d --build`: `migrate` adds `organization.overlay`; the backend syncs the config.
3. Rollback: `alembic downgrade -1` drops `overlay`; the previous image ignores the config key only after the user removes it, because `extra="forbid"` rejects it.
