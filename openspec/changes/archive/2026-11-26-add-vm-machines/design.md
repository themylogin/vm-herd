# Design

## Context

- **Backend:** `create_app(database_path, data_dir, workdir, fs, fetch_statuses)` builds a `Context` with the sessionmaker, `busy`, `mounted` and `sockets`. `api.py` holds the JSON-RPC methods, `app.py` wires them. `lifespan` runs `mounts.load_mounted` and then the `activity.run` poller. `create_vm` adds the row, makes the directory, commits, broadcasts `vm_created`, then mounts a pet.
- **Daemon client:** `vm_herd/vm_herd_fs.py` has `VmHerdFs(url, http)` with a `call(method, params)` that posts one JSON-RPC request and raises `VmHerdFsError(message)` on a JSON-RPC error. `api.py` and `mounts.py` catch `(VmHerdFsError, httpx2.HTTPError)`.
- **Config:** `OrganizationConfig` validates `template` as a non-empty string. `sync_organizations` writes `title`, `order`, `type` and `dst`; `template` is dropped. The `organization` table has no `template` column.
- **Activity:** `poll_once` polls every VM with an `ip`. `busy` is a dict keyed by VM id.
- **vm-herd-vm:** JSON-RPC 2.0 at `POST <url>/api`, no authentication. `list_templates` returns `[{name, template}]` where `template` is the raw YAML of `template.yaml`. `list_vms` returns `[{name, state, mac}]` with VirtualBox states (`running`, `poweroff`, `saved`, `paused`, `aborted`, ...). `create_vm` takes `name`, `template`, `os_type`, `cpus`, `memory`, `disks`, `disk_size`, `bridge_adapter`, `efi`, all required, and returns when the disks are copied. `start_vm` and `stop_vm` take `name` and return `null`. Param errors are `-32602`, failures `-32000`. Every call is synchronous.
- **Template file:** `workdir: /root/work` and a `vm` block with `os_type`, `cpus`, `memory`, `disks`, `disk_size`, `bridge_adapter`, `efi`.
- **UI:** `main.tsx` keeps `vms` in a module-level store. The dialog is a form with one `Input`. shadcn components present: `tabs`, `dialog`, `context-menu`, `input`. `radix-ui` and `lucide-react` are installed.
- **Tests:** unit tests use `FakeVmHerdFs` from `tests/conftest.py`; e2e tests use `tests/e2e/fake_vm_herd_fs.py` with `/control/*` routes and three fake codeg VMs.

## Goals / Non-Goals

**Goals:**
- One dependency boundary for vm-herd-vm, like `vm_herd_fs.py`, so tests swap it.
- A failed machine creation leaves no row, no directory and no notification.
- The running state lives in memory only and changes on start, refresh, Start and Stop.

**Non-Goals:**
- Reading `mac` or `vm_ip`. Created VMs keep `ip` `null`.
- `destroy_vm`. A machine that the daemon left after a failed `create_vm` is removed by hand.
- The `workdir` field of a template. The backend reads only the `vm` block.
- A periodic refresh of the states. Only the start and the "Refresh" button read them.

## Decisions

**Shared JSON-RPC client: `vm_herd/jsonrpc.py`.** `JsonRpcClient(url, http)` with `async call(method, params, timeout)` that posts `{"jsonrpc": "2.0", "id": 1, "method", "params"}` to `<url>/api`, raises `JsonRpcError(message)` on a JSON-RPC error and lets `httpx2.HTTPError` through. `VmHerdFs` and `VmHerdVm` subclass it. `VmHerdFsError` becomes `JsonRpcError`; `api.py`, `mounts.py` and the tests follow.
- Alternative: copy `call` into the new client. Rejected: a second caller exists, so the project rules say extract.

**Daemon client: `vm_herd/vm_herd_vm.py`.** `VmHerdVm(JsonRpcClient)` with `list_templates()`, `list_vms()`, `create_vm(name, template, os_type, cpus, memory, disks, disk_size, bridge_adapter, efi)`, `start_vm(name)` and `stop_vm(name)`. `list_templates` returns `list[DaemonTemplateJson]` (`name`, `template: object`); `list_vms` returns `list[MachineJson]` (`name`, `state`). Every call uses a 600-second timeout, because `create_vm` copies disks and `start_vm` waits for VirtualBox.

**Template parsing: `vm_herd/templates.py`.** A pydantic model `VmBlock` with `os_type: str`, `cpus: int`, `memory: int`, `disks: int`, `disk_size: int`, `bridge_adapter: str`, `efi: bool`, and `Template` with `vm: VmBlock`, both `extra="ignore"`, so `workdir` and future keys pass. `templates_of(daemon, organization)` calls `list_templates`, keeps items with `fnmatch.fnmatchcase(name, organization.template)`, validates each, and raises `JsonRpcError(f"template {name!r}: {error}")` on a validation error, so the API maps it to `-32000` like any daemon failure.
- Alternative: skip invalid templates. Rejected: the user would see the template vanish without a reason.
- `extra="ignore"` differs from `OrganizationConfig` (`extra="forbid"`), because the template file belongs to vm-herd-vm, not to vm-herd.

**`template` in the `organization` table.** `Organization` gets `template: Mapped[str]`. The migration adds the NOT NULL column with `server_default="*"`, as the previous revision did for `type` and `dst`; the sync overwrites it before the backend serves. `sync_organizations` writes `template`. `OrganizationJson` gets `template`, so the dialog can name the glob when nothing matches.

**Machine name.** `Context.machine_name(organization_name, vm_name)` returns `f"{organization_name}-{vm_name}"`, next to `vm_dir`. It is used in `create_vm`, `start_vm`, `stop_vm` and the state load, so one definition point is justified.

**Running state.** `Context.running: dict[int, bool]` keyed by VM id. `VmJson` gets `running` from `context.running.get(vm.id, False)`. A VM is running only when the daemon state is exactly `running`. Every other state, and no item, is not running. `api.py` imports `templates.py`, and modules like `mounts.py` import `Context` from `api.py`, so the state helpers split to avoid a circular import:
- `api.apply_states(context, items) -> list[Vm]`: sets `running` for every VM from `{item.name: item.state}`, drops `busy` of a VM that stopped, and returns the VMs whose `running` changed.
- `machines.load_running(context)`: runs in `lifespan` before the poller. Calls `list_vms`, applies, and on `(JsonRpcError, httpx2.HTTPError)` logs `vm-herd-vm list_vms failed: %r` and returns, so every VM is not running.
- `api.refresh_vms(context)`: calls `list_vms`, applies, broadcasts `vm_updated` for each changed VM, returns `Success(None)`. On failure returns `Error(-32000, str(error))` and changes nothing.
- Alternative: keep the raw daemon state string in the API. Rejected: the page needs one boolean, and the daemon states (`saved`, `paused`, `aborted`) have no UI meaning here.

**Start and Stop.** `api.start_vm(id)`: load the VM and its organization (`InvalidParams` when missing), call `daemon.start_vm(machine_name)`, on success set `running[id] = True` and broadcast `vm_updated`. `api.stop_vm(id)` does the same with `stop_vm`, sets `running[id] = False`, pops `busy[id]`, and broadcasts. Failures return `Error(-32000, str(error))` and change nothing. The user asked that the state flips at once after the call; no second `list_vms` confirms it.

**Create order.** `api.create_vm(organization_id, name, template, cpus, memory, disks, disk_size)`:
1. Load the organization (`-32602` when missing). Check the name as now.
2. `templates_of(daemon, organization)`; a `template` that is not in the result returns `-32602` with a message that names it. Daemon failures return `-32000`.
3. Add the row, `flush()` (duplicate → `-32602`), `os.makedirs` (`OSError` → `-32000`, no row), `commit()`.
4. `daemon.create_vm(machine_name, template, os_type, cpus, memory, disks, disk_size, bridge_adapter, efi)` with `os_type`, `bridge_adapter` and `efi` from the parsed template. On `(JsonRpcError, httpx2.HTTPError)`: delete the row in a new session, `os.rmdir` the directory, return `Error(-32000, str(error))`. Nothing was broadcast.
5. `running[vm.id] = False`, broadcast `vm_created`, then the pet mount as now, then `Success(vm_json(...))`.
- The row is committed before the daemon call, so the write lock is not held during a disk copy that can take minutes. The row is visible to `list_vms` of other clients while the daemon works; it shows as stopped and disappears again on failure without a notification. Accepted: the window is one creation and the page reloads on the next `list_vms`.
- Alternative: hold the transaction open until the daemon answers. Rejected: SQLite has one writer, and a rename during a disk copy would fail with "database is locked".
- Alternative: call `destroy_vm` on failure. Rejected: not requested; the daemon docs name `destroy_vm` as the manual cleanup.

**`list_templates` API.** `api.list_templates(organization_id)` returns `[{name, cpus, memory, disks, disk_size}]` from `templates_of`. `os_type`, `bridge_adapter` and `efi` stay on the server, because the page does not edit them and `create_vm` reads them again from the daemon.

**Activity.** `poll_once` polls VMs with `vm.ip is not None and context.running.get(vm.id, False)`. The `stop_vm` handler clears `busy`, so a stopped VM reports `busy` `false` at once and the poller needs no extra branch.

**Wiring.** `create_app` gets a `vm: VmHerdVm` argument after `fs`; `Context` gets `vm`. `__main__` builds `VmHerdVm(os.environ["VM_HERD_VM_URL"], http)`. `compose.yaml` passes `VM_HERD_VM_URL: ${VM_HERD_VM_URL:?}` to `backend`; `.env` gets `VM_HERD_VM_URL=http://host.docker.internal:8743`. `compose.override.yaml` already maps `host.docker.internal`.

**UI.**
- `Organization` gets `template`; `Vm` gets `running`.
- `Indicator` takes `vm` and renders `Power` with `aria-label="Stopped"` and `text-neutral-400` when `running` is false; otherwise the spinner or checkmark as now. The organization indicator keeps its rule (spinner when a VM is busy, else checkmark).
- The context menu renders "Start" (`start_vm`) when `running` is false and "Stop" (`stop_vm`) when true, after "Rename" and "Mount". Errors go to `alert`, like "Mount".
- A `RefreshCw` icon button with `aria-label="Refresh"` sits at the right end of the organization `TabsList` (`ml-auto`). It calls `refresh_vms`; errors go to `alert`.
- The dialog calls `list_templates` on open and keeps `templates`, `template` (the chosen name) and `templatesError` in state. A shadcn `Select` (`frontend/src/components/ui/select.tsx`, from `radix-ui`) labelled "Template" lists the names. Four `Input type="number"` fields labelled "CPUs", "Memory (MB)", "Disks" and "Disk size (GB)" sit in a wrapper with `key={template}`, so a template change remounts them with the new `defaultValue`s. "Create" is `disabled` when `template` is undefined. The alert paragraph shows `templatesError`, `No template matches ${organization.template}` when the list is empty, or the `create_vm` error. On submit, the four fields are read from `FormData` and sent as numbers.
- Alternative: a native `<select>`. Rejected: the page adopted shadcn in `adopt-shadcn-ui`.

**Fake daemon for tests.**
- Unit tests: `FakeVmHerdVm` in `tests/conftest.py` with `templates: list[DaemonTemplateJson]`, `machines: list[MachineJson]`, `error: Exception | None` and `calls: list[tuple[str, dict[str, object]]]`. `create_vm` appends a `poweroff` item and returns it. `tests/test_vm_herd_vm.py` drives the real client with `httpx2.MockTransport`.
- E2E: `tests/e2e/fake_vm_herd_vm.py`, a Starlette app on port 8743 with `POST /api` and `POST /control/state` (`{"templates": [...], "machines": [...], "error": "..." | null}`) plus `GET /control/requests`. Its initial state lists `one-172.30.0.11`, `one-172.30.0.12` and `two-172.30.0.13` as `running` and the templates `One-25.04`, `One-25.10` (with the user's `vm` block), `Two` and `Four`, so the existing tests keep their busy indicators and iframes. `compose.e2e.yaml` adds the service `vm-herd-vm`, `VM_HERD_VM_URL: http://vm-herd-vm:8743` on `backend`, and `depends_on`. The `reset` fixture restores the fake state and calls `refresh_vms`, so a test that stopped a VM leaves no trace.

## Risks / Trade-offs

- [The two seeded dev VMs have no machine named `truenas-192.168.0.254` or `personal-192.168.0.198`, so they show as stopped and are not polled] → User choice. The README names the two machine names; a VirtualBox rename or a new VM restores polling.
- [The daemon is down on start, so every VM shows as stopped] → The log warns; "Refresh" reloads the states once the daemon is up.
- [A failed `create_vm` can leave a half-made machine at the daemon] → The dialog shows the daemon's message; `destroy_vm` at the daemon removes it. Not automated (non-goal).
- [`start_vm` returns `null` for a machine in state `paused` without starting it] → The page shows it as running with a checkmark; "Refresh" corrects it. Accepted.
- [The running state drifts when someone starts or stops a machine outside vm-herd] → Accepted (user choice); "Refresh" or a backend restart reads `list_vms` again.
- [A 600-second timeout holds one RPC request for up to ten minutes] → Other requests on the same WebSocket proceed, because `async_dispatch` runs per message. Accepted.
- [`server_default="*"` on `template` is a placeholder for one migration step] → The sync replaces it at the next start, before the backend serves.
- [Renaming `VmHerdFsError` to `JsonRpcError` touches tests outside this feature] → Mechanical; the test names and assertions stay.

## Migration Plan

1. Add `VM_HERD_VM_URL=http://host.docker.internal:8743` to `.env`.
2. `docker compose up -d --build`: `migrate` adds `organization.template`; `backend` syncs the globs and reads `list_vms`.
3. Rollback: `alembic downgrade -1` drops `template`.
