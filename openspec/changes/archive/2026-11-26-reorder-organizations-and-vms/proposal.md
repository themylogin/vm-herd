# Proposal

## Why

The page shows organizations in the order of `config.yaml` and VMs in the order of their creation. The user cannot change either order from the page. The user wants to drag the tabs into a new order and keep that order after a reload and a restart.

## What Changes

- **Drag to reorder, as in codeg:** the user drags an organization tab or a VM tab sideways along its row. The other tabs move aside while the button is held, and the release stores the order. A drag does not select the tab. The selected tab keeps its colors on hover.
- **Order in the database:** the `organization` table keeps its `order` column. The `vm` table gets a new `order` column. Each reorder writes the new positions to these columns.
- **Database order wins over the file:** on start, a known organization keeps its `order`. A new organization from `config.yaml` goes to the end, in file order. **BREAKING** for a user who reorders `config.yaml` to reorder the tabs: this no longer has an effect on known organizations.
- **New VM at the end:** a new VM gets the position after the last VM of its organization. The migration gives existing VMs their positions in `id` order.
- **API:** new methods `reorder_organizations` and `reorder_vms` take the full list of ids in the new order. New notifications `organizations_reordered` and `vms_reordered` send the new order to every open page. `list_vms` returns VMs by `order`, then `id`.
- **Every open page follows:** the tabs move in every open browser without a reload.

Out of scope: moving a VM to another organization; reordering by keyboard; an order other than the one the user drags (for example by name).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: the table sync keeps the `order` of a known organization and appends a new one; each VM has an `order` within its organization.
- `vm-api`: `list_vms` order; new methods `reorder_organizations` and `reorder_vms`; new notifications `organizations_reordered` and `vms_reordered`.
- `vm-tabs-ui`: drag and drop of organization tabs and VM tabs; tabs follow the reorder notifications.

## Impact

- Backend: `vm_herd/models.py` (`Vm.order`), a new Alembic revision (`vm.order` filled per organization in `id` order), `vm_herd/organizations.py` (`sync_organizations`), `vm_herd/api.py` (`list_vms`, `create_vm`, new `reorder_organizations` and `reorder_vms`), `vm_herd/app.py` (wiring), `vm_herd/seed.py` (order of seeded VMs).
- Frontend: `frontend/src/main.tsx` (organizations in a store, `motion` Reorder on both tab rows, the two notifications). New package `motion`, the one the codeg tab bar uses. `components/ui/tabs.tsx` goes away.
- Tests: `tests/conftest.py` (`add_vms` sets `order`), `tests/test_organizations.py`, `tests/test_migrations.py`, `tests/test_api.py`, `tests/e2e/test_ui.py` (drag tests, the reset fixture restores the order).
- Docs: `README.md` paragraph on the sync and a sentence on dragging tabs.
- Overlap: the open change `add-vm-delete-and-autostart` also edits `sync_organizations`, `create_vm`, `main.tsx`, the Alembic chain, and the requirement "Organization table sync".
