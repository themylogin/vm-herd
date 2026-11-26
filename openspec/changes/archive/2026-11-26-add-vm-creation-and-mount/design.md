# Design

## Context

- **Backend:** `create_app(database_path, fetch_statuses)` builds a `Context` with the sessionmaker, the busy map and the sockets. `api.py` holds the JSON-RPC methods, `app.py` wires them. `vm_herd/codeg.py` is the only HTTP client, and tests drive it with `httpx2.MockTransport`.
- **Config:** `organizations.py` validates `config.yaml` with pydantic and syncs `name`, `title` and `order` into the `organization` table. `type`, `template` and `dst` are validated and then dropped.
- **Schema:** `vm` has `id`, `organization_id`, `ip` (NOT NULL) and `title`. The user's database has two rows.
- **Container paths:** the Dockerfile sets `DATABASE_PATH=/data/vm-herd.db` and `CONFIG_PATH=/data/config.yaml`. Compose mounts `${DATA_DIR}` at `/data`. `.env` has `DATA_DIR=./data`.
- **vm-herd-fs:** JSON-RPC 2.0 at `POST <url>/api`. `mount` takes `type`, `src`, `dst` and optional `overlay` and `squash`, returns `null`, and replaces a view at a served `dst` in place. `mounts` lists served views with `src` `null` for a restored cattle view. Param errors are `-32602`, failures `-32000`. All paths must exist on the daemon's host.
- **UI:** `main.tsx` keeps `vms` in a module-level store, maps `vm_updated` over the existing list, and has a right-click menu with "Rename". Only `tabs`, `input` and `context-menu` shadcn components exist.
- **Pending change:** `add-organizations` is complete but not archived. Its deltas are not in `openspec/specs` yet. This change builds on them.

## Goals / Non-Goals

**Goals:**
- One dependency boundary for vm-herd-fs, like `codeg.py` for codeg, so tests swap it.
- A failed name check leaves no row and no directory.
- The page learns about new VMs and mount changes through notifications only.

**Non-Goals:**
- Periodic refresh of the mounted state from the daemon. Only the start reads it.
- `overlay` and `squash` params. The daemon gets `type`, `src` and `dst` (user choice).
- Creation of a missing pet `dst`. That is a vm-herd-fs change.

## Decisions

**Host path of the work directory.** `DATA_DIR` must be absolute and the same path on this machine and on the vm-herd-fs host (user choice). Compose passes `DATA_DIR: ${DATA_DIR:?}` and `VM_HERD_FS_URL: ${VM_HERD_FS_URL:?}` into `backend`. The Dockerfile adds `WORKDIR_PATH=/data/workdir` next to the other container paths. The backend creates directories under `WORKDIR_PATH` and sends `f"{DATA_DIR}/workdir/{organization}/{name}"` to the daemon. `__main__` rejects a `DATA_DIR` that does not start with `/`.
- Alternative: mount `DATA_DIR` at the same path in the container. Rejected, because `DATABASE_PATH` and `CONFIG_PATH` would then depend on a runtime value.

**`type` and `dst` in the `organization` table.** `sync_organizations` writes `type` and `dst` next to `title` and `order`. The API reads everything from the database, and `list_organizations` adds `type`.
- Alternative: pass the pydantic `Config` into `Context`. Rejected, because an organization that left the file has a row but no config, and every method would need that branch.
- The migration adds the two NOT NULL columns with `server_default` (`cattle`, `/`), because SQLite cannot add a NOT NULL column to a table with rows otherwise. The sync overwrites the values on the next start, before the backend serves anything.

**`vm.name` and nullable `ip`.** `Vm` gets `name: Mapped[str]`, `ip: Mapped[str | None]` and `UniqueConstraint("organization_id", "name")`. The migration runs in batch mode: add `name` nullable, `UPDATE vm SET name = ip`, then make `name` NOT NULL, `ip` nullable, and add the unique constraint. The seed sets `name=ip`.
- Name rules (`vm_herd/mounts.py`): non-empty, no `/`, no NUL, not `.` or `..`. These are the rules for one path segment. Anything else, spaces included, is allowed.

**Client: `vm_herd/vm_herd_fs.py`.** `VmHerdFs(url, http)` with `async mount(type, src, dst)` and `async mounts()`. Each call posts one JSON-RPC request with `id` 1 and a 30-second timeout. A JSON-RPC error raises `VmHerdFsError(message)` with the daemon's message. Transport failures raise `httpx2.HTTPError` as in `codeg.py`. `mounts()` returns a list of `MountJson` TypedDicts with `type`, `src` (`str | None`) and `dst`. Other members of the items are ignored.

**Mount logic: `vm_herd/mounts.py`.** It holds the name check, `create_vm_dir`, `mount_vm` and `load_mounted`. `Context` gets `data_dir: str`, `workdir: str`, `fs: VmHerdFs` and `mounted: dict[int, int]` (organization id → VM id).
- `api.create_vm`: load the organization (`InvalidParams` when missing), check the name, add the `Vm` and `flush()`. An `IntegrityError` becomes `InvalidParams(f"VM {name!r} exists in {organization.name!r}")`. Then `os.makedirs(path)` without `exist_ok`; an `OSError` leaves the session uncommitted, so no row stays, and returns `Error(-32000, str(error))`. Then `commit()` and `broadcast("vm_created", ...)`. For a `pet` organization, call `fs.mount("pet", src, organization.dst.replace("%s", name))`; a `VmHerdFsError` or `httpx2.HTTPError` returns `Error(-32000, str(error))`. Return `Success(vm_json(...))`.
- `api.mount_vm`: load the VM; `InvalidParams` when missing or in a `pet` organization. Call `fs.mount("cattle", src, organization.dst)`. On success, set `context.mounted[organization.id] = vm.id`, and broadcast `vm_updated` for the previous VM of that organization (if any and different) and for this VM. On failure, return `Error(-32000, str(error))` and change nothing.
- `load_mounted(context)`: runs in `lifespan` before the poller. It calls `fs.mounts()`, builds `{dst: src}` for `cattle` items, and for each `cattle` organization with a `src` at its `dst` looks for the VM with `f"{data_dir}/workdir/{organization.name}/{vm.name}" == src`. Any `httpx2.HTTPError` or `VmHerdFsError` logs `vm-herd-fs mounts failed: %r` and returns.
- `broadcast` gets the method name as a parameter, so `vm_created` and `vm_updated` share it.
- Alternative: compute `mounted` from the daemon on every `list_vms`. Rejected: one more network call per page load, and the state would still be stale between calls.

**Activity.** `poll_once` selects `Vm.ip.is_not(None)` only. The busy map never has an entry for an IP-less VM, so `vm_json` reports `false`.

**UI.**
- `list_organizations` items carry `type`; `Vm` gets `name`, `mounted` and `ip: string | null`.
- The store handles `vm_created` by appending and `vm_updated` by replacing, as now.
- An icon button (`Plus`, aria-label "Add VM") sits after the VM triggers inside the `TabsList`. It is a plain `Button`, not a `TabsTrigger`, so it does not join the roving tab focus.
- A shadcn `Dialog` (`frontend/src/components/ui/dialog.tsx`, from the installed `radix-ui`) with a form: `Input` labelled "Name", a "Create" button, and a `<p role="alert">` for the error message. For a `cattle` organization the `defaultValue` is `randomName(taken)`. On submit, `rpc.call("create_vm")`; the promise rejection text goes into the alert, a result closes the dialog and calls `selectVm(String(result.id))`.
- `frontend/src/names.ts` holds the adjective and surname lists of Docker's names-generator (`moby/pkg/namesgenerator`, Apache-2.0, with a link comment) and `randomName(taken: Set<string>)`, which draws until the name is free. Docker joins with `_`; the user asked for `-`.
- The context menu adds "Mount" when the organization type is `cattle`. `onSelect` calls `rpc.call("mount_vm", { id })` and `.catch((error) => alert(error.message))`.
- The storage icon is `HardDrive` with `aria-label="Mounted"`, rendered after `Indicator` when `vm.mounted`.
- `TabsContent` renders the iframe only when `vm.ip` is not null.

**Fake daemon for tests.**
- Unit tests pass a `FakeVmHerdFs` object with the same two methods: it records `mount` calls, returns preset `mounts` items, and raises `VmHerdFsError` when told to. `create_app` gets it as the `fs` argument next to `fetch_statuses`.
- `tests/test_vm_herd_fs.py` drives the real client with `httpx2.MockTransport`: request path, body, `null` result, error mapping, and connection failure.
- E2E: `tests/e2e/fake_vm_herd_fs.py`, a Starlette app on port 8742 with `POST /api` (`mount` records and answers `null`, or the preset error; `mounts` returns the preset list) and `POST /control/state` (`{"mounts": [...], "mount_error": "..." | null}`) plus `GET /control/requests`. `compose.e2e.yaml` adds the service `vm-herd-fs`, sets `VM_HERD_FS_URL: http://vm-herd-fs:8742` and `DATA_DIR: /data` on `backend`, and gives the e2e volume to the backend as now. The initial mounted state needs a backend restart, so unit tests cover it and the e2e tests cover the mount from the menu only. The e2e stack gets no Docker access.

## Risks / Trade-offs

- [The container sees `/data/workdir`, the daemon sees `DATA_DIR/workdir`; a wrong `DATA_DIR` makes every mount fail with `src: not a directory`] → The error reaches the dialog or the alert with the daemon's message, which names the path.
- [A pet `dst` does not exist, so the daemon rejects the mount until vm-herd-fs creates it] → The VM stays and the dialog shows the daemon's error. Accepted (user choice), tracked as a vm-herd-fs change.
- [The mounted state drifts when someone calls the daemon without vm-herd] → Accepted. A backend restart reads `mounts` again.
- [`server_default` values on `type` and `dst` are placeholders for one migration step] → The sync replaces them at the next start, and the backend does not serve before the sync.
- [A directory left on disk from an earlier VM blocks the name] → The error names the directory; the user removes or renames it.
- [The two existing VMs have no work directory] → "Mount" on `192.168.0.254` fails with `src: not a directory` until the user creates `workdir/truenas/192.168.0.254`. Noted in the README.
- [A new directory on this NFS mount can look empty to Docker] → Known from the previous change; rename away and back if the daemon reports a missing directory that exists.

## Migration Plan

1. Set `DATA_DIR` to the absolute path and add `VM_HERD_FS_URL` in `.env`.
2. `docker compose up -d --build`: `migrate` adds the columns and fills `name` from `ip`; `backend` syncs `type` and `dst` and reads `mounts`.
3. Rollback: `alembic downgrade -1` drops `name`, the unique constraint, `type` and `dst`, and makes `ip` NOT NULL again. Rows with `ip` `null` block that step; delete them first.
