# Design

## Context

- `organization.order` exists. `sync_organizations` overwrites it with the file position on every start. `list_organizations` sorts by `order`, then `id`.
- `vm` has no order column. `list_vms` sorts by `id`. The page filters VMs by organization and keeps `list_vms` order.
- The page keeps `organizations` in a module constant that never changes. VMs live in the `vms` store, which notifications update.
- The page renders one `TabsContent` per visited VM, in `vms` order, keyed by VM id. Each holds the VM iframe.
- Radix `TabsTrigger` selects its tab on mouse-down.
- The open change `add-vm-delete-and-autostart` edits the same files and the requirement "Organization table sync" (it adds `overlay`).

## Goals / Non-Goals

**Goals:**
- One write path for both lists: the client sends the full new order, and the backend checks it against the table.
- No iframe reloads because of a reorder.

**Non-Goals:**
- Codeg's long-press drag for touch screens and its drag between tab groups.
- Conflict merge between two pages that reorder at the same time. The last accepted call wins.

## Decisions

### Full id list, not a single move
`reorder_organizations(ids)` and `reorder_vms(organization_id, ids)` take every id in the new order. The backend accepts the call only when `ids` has the same ids as the table, each one time. It then writes `order = index` for each row in one transaction.

Alternative: `move(id, position)`. A page with a stale list sends a position that means something else on the server, and the server cannot detect it. The full list makes a stale page fail with `-32602`, and the call is idempotent.

### Notifications carry ids only
`organizations_reordered {ids}` and `vms_reordered {organization_id, ids}` carry the new order. The items in `list_organizations` and `list_vms` get no `order` field, because both lists already come sorted.

Alternative: send every moved item through `vm_updated` with an `order` field. This changes the item shape for every client and sends more data for the same effect.

### Live draft while dragging, call on release
While a drag runs, `onReorder` writes the new order into a local draft, and the row renders the draft. On drag end the page calls the method with the draft, when it differs from the stored order. The notification then updates the store, and the page drops the draft. A failed call also drops the draft, so the tabs return to the stored order.

Alternative: update only on the notification. The tabs then jump after the release, and the user cannot see the target position while dragging.

### Sync keeps the order of known organizations
`sync_organizations` writes `order` only for a new row: the highest `order` in the table plus one, in file order. Rows that left the file still count for the highest `order`, so a new organization never collides with one.

Alternative: keep the file as the source of the order and remove drag for organizations. The user asked for the order in the database, so the database wins.

### New VM after the last one
`create_vm` and the dev seed set `order` to the highest `order` of the organization plus one, or 0. The page appends a `vm_created` VM, so a new tab stays in the right place without a reload.

### Migration fills the order per organization
The new revision adds `vm.order` as nullable and fills it with the count of VMs with a lower `id` in the same organization. It then makes the column `NOT NULL` in batch mode, as in `add_vm_name`. The downgrade drops the column. The file follows the `%Y-%m-%d_%H-%M-{slug}.py` template: `<date>_<time>-add_vm_order.py`.

### `motion` Reorder, as in codeg
Both rows use `Reorder.Group` (`as="div"`, `role="tablist"`, `axis="x"`) and `Reorder.Item` (`drag="x"`) from the `motion` package, as the codeg tab bar does (`src/components/tabs/tab-bar.tsx` and `tab-item.tsx` at v0.42.0). Each item holds a `role="tab"` element with `aria-selected` and `onClick`, inside the Radix context menu trigger for VM tabs. A drag moves only along its own row, so a tab can never land in the other row.

The Radix `Tabs` components leave both rows and the panes, because `TabsTrigger` selects on mouse-down. The panes become plain `div`s, hidden unless they belong to the current VM. The unused `components/ui/tabs.tsx` is removed.

Alternative: native HTML5 drag and drop (the first build). The tabs move only on release, the drag ghost is a browser picture, and the mouse-down selects the tab.

### Click after a drag
The browser fires `click` after a drag that ends over the dragged tab. A `dragged` ref turns true in `onDragStart` and false on every `pointerdown`. `onClick` returns early while it is true. Codeg uses the same idea through `useLongPressDrag`.

### Hover colors
The hover background and text classes apply only to tabs with `aria-selected="false"`. The selected tab keeps its own colors.

### Stable iframe order
React moves keyed DOM nodes when their order changes, and a moved iframe reloads. The panes therefore render in `id` order, apart from the tab order. Only the tab rows follow the new order.

### Organizations become a store
`organizations` moves into a `store` like `vms`, so `organizations_reordered` re-renders the tabs. `vms_reordered` rebuilds the `vms` array: the VMs of other organizations, then the VMs of that organization in `ids` order.

## Risks / Trade-offs

- [A user reorders `config.yaml` and expects the tabs to follow] → The README sync paragraph states that the file sets the position of new organizations only. The user drags the tabs instead.
- [Two pages reorder at the same time] → Both calls hold valid lists, so the last one wins and every page follows its notification. No data is lost.
- [Both open changes modify "Organization table sync"] → The change that archives second must rebase its MODIFIED block on the main spec. If `add-vm-delete-and-autostart` archives first, add `overlay` back into this block before archive.
- [Both changes add an Alembic revision] → At implementation, set `down_revision` to the current head. Verify with `alembic heads` that one head exists.
- [The other change replaces `alert` with an error dialog] → The reorder calls go through `act`, so their errors open the error dialog of that change.
- [Shared e2e database] → The e2e reset fixture restores the organization order and the VM order of `one`, so later tests see the seed order.

## Migration Plan

1. `migrate` runs the new revision before the backend starts. Existing VMs keep their current visible order, because the fill uses `id` order.
2. The first start after the upgrade keeps the current organization `order`, which the old sync wrote from the file. The visible order does not change.
3. Rollback: downgrade the revision and deploy the previous image. The old sync writes the file order again on start.
