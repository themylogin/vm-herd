# Proposal

## Why

A VM that vm-herd creates and starts has no IP, so its tab shows no codeg workspace and the backend never polls it. The user cannot see whether the machine has an address yet. vm-herd-vm reads the DHCP leases with `vm_ip`; vm-herd needs to ask it after a start and show the answer.

## What Changes

- **IP resolution:** after a successful Start, the backend asks vm-herd-vm for the IP of the machine every 5 seconds until it has one. It stores the IP in the `vm` table and tells every client. The resolution stops when the VM stops. A VM that already runs when the backend starts is not resolved.
- **API:** VM items get `ip_pending`. `start_vm` sets it, `stop_vm` and a refresh that finds the VM stopped clear it. `vm_updated` fires when `ip` or `ip_pending` changes.
- **Context menu:** the VM tab menu gets a text line at the top. It shows a spinner with "Waiting for IP" while the IP of a VM without one is resolved, a spinner with the old IP while a known IP is checked again, the IP alone when it is known and not being resolved, and "Unknown IP" when the VM has none and nothing is resolved.
- **Tests:** the fake vm-herd-vm answers `vm_ip` from a settable map.

Out of scope: resolving the IP of a VM that was running before the backend started or that was started outside vm-herd; a timeout on the resolution; a change of the iframe or the codeg polling, which keep using the stored IP.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-machines`: IP resolution after Start through `vm_ip`, with its stop conditions.
- `vm-api`: `ip_pending` in VM items, set by `start_vm`, cleared by `stop_vm`; `vm_updated` on an `ip` or `ip_pending` change.
- `vm-tabs-ui`: the IP line in the context menu.

## Impact

- Backend: `vm_herd/vm_herd_vm.py` gets `vm_ip`; new `vm_herd/ips.py` (resolver loop); changes to `api.py` (`ip_pending`, `start_vm`, `stop_vm`, `apply_states`) and `app.py` (second task in the lifespan).
- Frontend: `src/main.tsx` (menu label).
- Tests: `tests/conftest.py` fake gets `ips`; new `tests/test_ips.py`; `tests/test_api.py` item shapes; `tests/e2e/fake_vm_herd_vm.py` gets `ips` and `vm_ip`; new e2e tests.
- No schema change: `vm.ip` exists and is nullable.
