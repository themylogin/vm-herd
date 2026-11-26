# Design

## Context

- **Backend:** `Context` holds `busy`, `mounted` and `running` in memory. `api.start_vm` sets `running[id] = True` and broadcasts; `api.stop_vm` clears `running` and `busy`; `api.apply_states` (used on start and by `refresh_vms`) sets `running` from the daemon list and drops `busy` of a stopped VM. `lifespan` runs `activity.run` in a `TaskGroup`, a loop that calls `poll_once` every 2 seconds.
- **Daemon:** `vm_herd_vm.py` has `list_templates`, `list_vms`, `create_vm`, `start_vm`, `stop_vm`. vm-herd-vm's `vm_ip` takes `name`, runs `ssh <host> cat <leases>` and returns the IP of the last lease with the machine's MAC, or `null`. Failures are `-32000` with the ssh output.
- **Schema:** `vm.ip` is nullable. Seeded VMs have `ip`; created VMs have `null`. The iframe and the codeg poller use `ip` as stored.
- **UI:** the VM tab menu has "Rename", "Mount" (cattle), and "Start" or "Stop". `ContextMenuLabel` exists in `components/ui/context-menu.tsx` but is unused.
- **Tests:** `FakeVmHerdVm` in `tests/conftest.py`; `tests/e2e/fake_vm_herd_vm.py` with a `DEFAULTS` state, `/control/state` merge, `errors` and `delays` knobs.

## Goals / Non-Goals

**Goals:**
- Resolution runs only for VMs the user started from vm-herd, and only while they run.
- The menu line is derived from `ip` and `ip_pending` alone; no extra state.

**Non-Goals:**
- Resolving at backend start or after an external start (user choice: those show "Unknown IP" or the stored IP).
- A timeout or a retry limit. The loop asks until the VM stops.
- Clearing a stale `ip` when a VM stops.

## Decisions

**`ip_pending` as a set.** `Context.ip_pending: set[int]` of VM ids. `vm_json` reports `"ip_pending": vm.id in context.ip_pending`. `start_vm` adds the id on success; `stop_vm` discards it; `apply_states` discards it for every VM that is not running. A set keeps the check and the clearing to one expression each.

**Resolver loop: `vm_herd/ips.py`.** `resolve_once(context)` and `run(context)` (sleep 5). `resolve_once` loads the pending VMs with their organization names in one query, then for each calls `context.vm.vm_ip(machine_name)`:
- `(JsonRpcError, httpx2.HTTPError)` → `logger.warning("vm-herd-vm vm_ip failed for %s: %r", machine, error)`, continue.
- `None` → continue.
- an address → `vm.ip = address`, commit, `ip_pending.discard(vm.id)`, `broadcast("vm_updated", ...)`.
The loop runs as a second task in the `TaskGroup` of `lifespan`, cancelled like the poller.
- Alternative: one task per started VM. Rejected: more bookkeeping for the same effect, and the set already says which VMs to ask.
- 5 seconds, not 2 like codeg polling, because each call is an ssh to the DHCP host.

**Client.** `VmHerdVm.vm_ip(name) -> str | None` posts `vm_ip` with `{"name": name}`.

**UI.** A `ContextMenuLabel` as the first child of `ContextMenuContent`, with `flex items-center gap-2`. Content:
- `vm.ip_pending` → `<LoaderCircle aria-label="Resolving" className="animate-spin" />` then `vm.ip ?? "Waiting for IP"`.
- otherwise → `vm.ip ?? "Unknown IP"`.
The iframe condition stays `vm.ip !== null`, so the workspace appears when the address lands.

**Fakes.** `FakeVmHerdVm` gets `ips: dict[str, str | None]`; `vm_ip` records the call and returns `self.ips.get(name)`, or raises `error`. The e2e fake gets `"ips": {}` in `DEFAULTS` and answers `vm_ip` with `state["ips"].get(name)`, so a test sets `set_vm_daemon(ips={"four-ip-box": "172.30.0.13"})` and the fake codeg at that address serves the iframe.

## Risks / Trade-offs

- [A VM that never gets a lease keeps one ssh every 5 seconds until it stops] → Accepted (no timeout requested); the warning log shows a failing ssh.
- [A stale `ip` stays after a restart with a new lease until the resolver updates it] → The menu shows the old IP with a spinner, which is the requested state; the iframe switches when the new address lands.
- [The e2e test depends on the 5-second cycle] → The expectation waits 10 seconds.

## Migration Plan

None. No schema or config change; `docker compose up -d --build` is enough.
