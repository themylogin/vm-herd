# Proposal

## Why

A cattle VM gets a random machine name such as `nasty-cachalot` on creation. The user renames the tab later, and the machine name disappears from the page. The user then cannot tell which machine a tab is without a lookup in vm-herd-vm. A pet VM has a fixed name that the user chose; its title must stay equal to that name, but the page offers "Rename" on pet tabs too.

## What Changes

- The IP line of the context menu of a cattle VM shows the machine name in parentheses after the IP text: `192.168.3.2 (nasty-cachalot)`. The suffix also follows `Waiting for IP` and `Unknown IP`. A pet VM keeps the IP line as it is.
- The context menu of a pet VM has no "Rename" item. A double-click on a pet VM tab does nothing.
- **BREAKING** The backend rejects `rename_vm` for a VM of a `pet` organization with error code `-32602`, like `mount_vm` does for pets.

Assumptions: "forbid" covers the backend too, so no client can rename a pet VM. The machine name follows every IP-line text of a cattle VM, not only a known IP.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `vm-tabs-ui`: the IP line of the context menu shows the machine name of a cattle VM; "Rename" by right-click and by double-click apply to cattle VMs only; the pet menu scenarios lose "Rename".
- `vm-api`: `rename_vm` rejects pet VMs.

## Impact

- `frontend/src/main.tsx`: the IP line, the "Rename" item and the double-click handler.
- `vm_herd/api.py`: `rename_vm` loads the organization and rejects pets.
- `tests/test_api.py`: a unit test for the pet rejection. `tests/e2e/test_ui.py`: the pet menu expectations, the IP line expectation, and the `reset` fixture, which renames the pet VM 3 through `rename_vm` today.
