# Design

## Context

See proposal.md - Why. The `vm` table (`vm_herd/models.py`) has no template column. `create_vm` in `vm_herd/api.py` validates the `template` param against `templates_of` and passes it to the daemon, then drops it. The daemon `list_vms` item has only `name` and `state` (`vm_herd/vm_herd_vm.py`), so the template of an existing machine is not readable from the daemon. `vm_json` in `vm_herd/context.py` is the one builder of the `list_vms` item shape; `list_vms`, `create_vm`, `vm_created` and `vm_updated` all use it. The context menu in `frontend/src/main.tsx` renders one `ContextMenuLabel` for the IP line, then the items.

## Goals / Non-Goals

**Goals:**
- Store the template name once, at creation, and expose it in the item shape.
- Show it in the cattle menu as a second label line.

**Non-Goals:**
- Recover the template of VMs created before this change.
- Add `template` to the MCP `list_vms` result (`vm_item` picks named fields).
- Show the template on the tab label or in the pet menu.

## Decisions

1. **Non-null `template` column on `vm`, filled by `create_vm`, backfilled with the empty string.**
   Alternative: ask the daemon at render time. Rejected: the daemon does not report the template of a machine, and the daemon items carry no reference to it. Alternative: a nullable column. Rejected by the user: the field stays a plain string in every shape, and the empty string marks a VM added before this change.

2. **`template` joins the `list_vms` item shape through `vm_json`.**
   One builder means `list_vms`, `create_vm`, `vm_created` and `vm_updated` all carry the field with no extra code. The cost is that every full-shape literal in `tests/test_api.py` and the vm-api spec gains `"template": ""` or the name.

3. **A second `ContextMenuLabel` under the IP line, rendered when `cattle && vm.template !== ""`.**
   Alternative: append the template to the IP line, such as `172.30.0.13 (order-box, Four)`. Rejected: the request says "under IP", and the IP line already carries the name in parentheses. A separate label keeps both readable.

4. **Migration `add_vm_template`, `op.batch_alter_table("vm")` with `sa.Column("template", sa.String(), nullable=False, server_default="")`.**
   Follows the style of `2026-11-27_11-11-add_active_flags.py`, which adds `active` the same way. SQLite needs batch mode for column changes. The server default fills existing rows with the empty string.

5. **`seed.py` sets `template=""`.**
   Seeded VMs are the e2e fixtures for pre-existing VMs. They cover the "no stored template" scenario without extra setup.

## Risks / Trade-offs

- [Existing VMs show no template line] → Expected and specified. The user recreates a VM to get the line; no backfill tool.
- [Every full-shape literal in `tests/test_api.py` changes] → Mechanical edits; the tests assert literal text, so each literal gains the field.
- [Delete and recreate a VM with the same name] → The new row stores its own template; no stale value, because the row is new.

## Migration Plan

The `migrate` Compose service runs the new revision before the backend starts. Rollback: `downgrade` drops the column; the frontend treats a missing field as `undefined`, which is not `""`, so revert the frontend with the backend.
