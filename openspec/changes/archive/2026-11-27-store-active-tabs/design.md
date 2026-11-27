# Design

## Context

`App` in `frontend/src/main.tsx` starts with `organizationId` set to the first organization and `currentVms` set to `{[organizationId]: firstVm(organizationId)}`. `current` falls back to the first VM when the remembered id is not a VM of the organization. Only visited VMs get an iframe pane. Alembic builds the schema for the app and for the unit tests (`database_path` runs `upgrade head`). The e2e containers do not mount the database volume.

## Goals / Non-Goals

**Goals:**
- One stored selection for the whole installation that survives a reload and a backend restart.

**Non-Goals:**
- A unique index that enforces "at most one active". The two activation methods are the only writers, and each clears the flag before it sets it.

## Decisions

### Boolean flags on the rows

`Organization.active` and `Vm.active` are `Mapped[bool] = mapped_column(default=False)`. The revision `2026-11-27_<HH-MM>-add_active_flags.py` adds both columns in batch mode as `sa.Boolean()`, `nullable=False`, `server_default=sa.false()`. The downgrade drops them. A flag on the VM row goes away with the row, so a delete needs no extra code.

Alternative: an `active_vm_id` foreign key on `organization`. A delete would then have to clear it first. The flags follow the request ("flag in db") and need no delete step.

### Methods

`activate_organization(id)` runs `UPDATE organization SET active = false`, then sets `active` on the row, in one session and one commit. `activate_vm(id)` does the same within `vm.organization_id`. Two statements are needed, because SQLite checks constraints per row, and one statement with a `CASE` gives no advantage. An unknown id returns `InvalidParams` before any write. Neither method broadcasts.

### Result shape

`list_organizations` adds `active` and `active_vm_id` to each item. A second query reads `select(Vm.organization_id, Vm.id).where(Vm.active)`. `VmJson` stays unchanged, so `list_vms`, `vm_updated` and the `create_vm` result keep their shape.

### Frontend

- The `Organization` type gains `active` and `active_vm_id`.
- `organizationId` starts at the active organization, or at the first one.
- `currentVms` starts with `active_vm_id` for each organization whose stored VM is in the loaded `list_vms`. An id of a VM that is not loaded is left out, so `visit` never records a missing VM.
- `visited` starts with the current VM of the selected organization.
- `selectOrganization` and `selectVm` call `act("activate_organization", ...)` and `act("activate_vm", ...)`. `act` already opens the error dialog on a failure.
- `create` calls `selectVm` for the new VM, so it gets stored too.
- A drag never calls `selectVm`, because `clickUnlessDragged` blocks the click.

### E2E reset

The `reset` fixture calls `activate_organization` for organization 1. It also calls `activate_vm` for the first VM of each organization in `list_vms` order. This gives every test the same start as the old fallback, because new VMs go to the end of their organization.

## Risks / Trade-offs

- [Two people use the page at the same time] → The last click wins on the next load. This matches the request.
- [A test reorders VMs and then reloads] → The current tab after the reload is the activated VM, not the new first VM. The reorder tests check only the order after a reload.
