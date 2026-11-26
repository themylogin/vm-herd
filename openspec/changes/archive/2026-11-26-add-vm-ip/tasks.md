# Tasks

## 1. Daemon client and state

- [x] 1.1 Add `vm_ip(name) -> str | None` to `VmHerdVm`, and `ips` plus a recording `vm_ip` to `FakeVmHerdVm` in `tests/conftest.py`. Verify with `tests/test_vm_herd_vm.py`: `vm_ip` posts `{"method": "vm_ip", "params": {"name": "truenas-box"}}` and returns the address, and returns `None` for a `null` result.
- [x] 1.2 Add `ip_pending: set[int]` to `Context` and `ip_pending` to `VmJson`; add the id in `start_vm` on success, discard it in `stop_vm` and in `apply_states` for every VM that is not running. Update every item shape in `tests/test_api.py`, `tests/test_activity.py` and `tests/test_machines.py`. Verify with `tests/test_api.py`: `start_vm` returns `"ip_pending": true` in the notification and in `list_vms`; a failed start keeps `false`; `stop_vm` on a pending VM clears it; `refresh_vms` that finds a pending machine `poweroff` clears it; existing tests pass with the new field.

## 2. Resolver

- [x] 2.1 Write `vm_herd/ips.py` with `resolve_once` and `run`, and start `run` as a second task in `lifespan`. Verify with `tests/test_ips.py`: a pending VM whose fake answers `192.168.0.42` gets `ip` stored, leaves the pending set, and both clients receive `vm_updated` with the address and `"ip_pending": false`; a `null` answer keeps `ip` and the pending state; a `JsonRpcError` logs `vm-herd-vm vm_ip failed for truenas-box` and keeps the pending state; a VM that is not pending gets no `vm_ip` call; a known IP is replaced by a new answer.

## 3. UI

- [x] 3.1 In `main.tsx`: add `ip_pending` to `Vm` and the `ContextMenuLabel` IP line (spinner labelled "Resolving" + "Waiting for IP" or the IP while pending; the IP or "Unknown IP" otherwise) as the first menu entry. Verify that `npm run build` passes in the frontend image.
- [x] 3.2 Add `ips` to the e2e fake (`DEFAULTS` and `vm_ip`). Add e2e tests: the menu of `172.30.0.11` starts with `172.30.0.11` and no "Resolving" spinner; a VM created in `Four` shows `Unknown IP`; after "Start" on it the menu shows the spinner and `Waiting for IP`, and `vm_daemon_requests` has `vm_ip` for `four-<name>`; after `set_vm_daemon(ips={"four-<name>": "172.30.0.13"})` the menu shows `172.30.0.13` without the spinner within 10 seconds and the tab shows the iframe of `http://172.30.0.13:3080/workspace`. Verify that the e2e run passes, then run `down -v`.
- [x] 3.3 Document the IP line and the resolution after Start in `README.md`. Verify that the text matches the behavior of the e2e tests.

## 4. Integration

- [x] 4.1 Run `docker compose --profile check run --rm --build check` and the e2e command. Verify that both pass.
- [x] 4.2 Rebuild the dev stack (`docker compose up -d --build`). Verify that the backend starts and the page serves on port 3081. Ask the user to start a VM and watch the menu line go from "Waiting for IP" to the address.
