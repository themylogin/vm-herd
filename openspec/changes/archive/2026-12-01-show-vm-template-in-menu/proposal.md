# Proposal

## Why

A cattle organization matches several templates, such as `TrueNAS-25.04` and `TrueNAS-25.10`. After creation, the page never shows which template a VM came from. The user then cannot tell two VMs of one organization apart without a lookup in vm-herd-vm.

## What Changes

- The context menu of a cattle VM shows a second text line under the IP line with the template name, such as `TrueNAS-25.10`. The menu of a pet VM has no template line.
- `create_vm` stores the chosen template name on the VM. `list_vms`, `vm_created` and `vm_updated` carry it as `template`.
- A VM that exists before this change has no stored template. Its `template` is the empty string and its menu has no template line.

Assumptions: the daemon reports only the name and state of a machine, so the backend cannot recover the template of an older VM. "Under IP" means a second line in the same place of the menu, not an extension of the IP line. The template line follows the IP line and comes before the first menu item.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `vm-tabs-ui`: the context menu of a cattle VM shows the template name under the IP line.
- `vm-api`: the `list_vms` item shape gains `template`; `create_vm` stores the template name.

## Impact

- `migrations/versions`: one revision that adds a non-null `template` column to `vm`, filled with the empty string for existing rows.
- `vm_herd/models.py`, `vm_herd/context.py`, `vm_herd/api.py`: the column, the JSON field and the store on creation.
- `frontend/src/main.tsx`: the `Vm` type and the context menu.
- `tests/test_api.py`, `tests/test_migrations.py`, `tests/e2e/test_ui.py`: the item shape literals and the menu expectation.
- `README.md`: the sentence about the cattle menu.
- The MCP `list_vms` result does not change; it picks named fields from the item.
