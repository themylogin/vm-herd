# Proposal

## Why

The page keeps the selected organization and the current VM tab of each organization only in browser memory. After a page reload, the page always opens the first organization and its first VM. The user then has to click back to the VM they worked on.

## What Changes

- **Database:** the tables `organization` and `vm` each get a boolean `active`. At most one organization is active. At most one VM of each organization is active. Existing rows start with `false`. A new Alembic revision adds the columns.
- **API:** the new method `activate_organization` makes one organization active and clears the flag on the others. The new method `activate_vm` makes one VM active and clears the flag on the other VMs of its organization. Neither method sends a notification.
- **`list_organizations`:** each item gets `active` and `active_vm_id`. `active_vm_id` is the id of the active VM of the organization, or `null` when the organization has none.
- **Page load:** the page selects the active organization, or the first one when no organization is active. Each organization opens at its active VM, or at its first VM when it has none.
- **Clicks:** a click on an organization tab calls `activate_organization`. A click on a VM tab, and the creation of a new VM, call `activate_vm`. A drag stores nothing. Other open pages keep their own tabs and pick up the stored selection on their next load.
- **Fallbacks:** a deleted VM takes its flag with it, so its organization opens at its first VM again. A failed activation call opens the error dialog.

Out of scope:
- A separate selection for each browser or user.
- Live updates of the selection in other open pages.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-api`: `list_organizations` returns `active` and `active_vm_id`. The new methods `activate_organization` and `activate_vm` store the selection.
- `vm-tabs-ui`: the page opens at the stored organization and the stored VMs, and stores every selection that a click makes.

## Impact

- Backend: `vm_herd/models.py` (two columns), a new revision in `migrations/versions/`, `vm_herd/api.py` (`list_organizations`, the two new methods), `vm_herd/app.py` (wiring).
- Frontend: `frontend/src/main.tsx` (initial selection, activation calls).
- Tests: `tests/test_migrations.py`, `tests/test_api.py`, `tests/e2e/test_ui.py`. The e2e `reset` fixture restores the stored selection before each test.
- Docs: `README.md`.
