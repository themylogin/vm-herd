# Design

## Context

See proposal.md - Why. The page already has everything it needs: `Vm.name` arrives with `list_vms` and `vm_updated`, and `VmTabs` knows `cattle` from the selected organization (`frontend/src/main.tsx:226`). The backend `rename_vm` (`vm_herd/api.py:124`) loads only the VM; `mount_vm` shows the pattern for a pet check with `-32602`.

## Goals / Non-Goals

**Goals:**
- One place decides whether a VM is renamable: the organization type. The UI and the backend read the same field.
- No new RPC method, no new payload field, no migration.

**Non-Goals:**
- Showing the machine name on the tab label or in the tab bar IP.
- Changing how a pet VM gets its title on creation.
- Showing the name in the pet VM menu. Its title equals its name, so the name adds nothing.

## Decisions

- **Suffix in the IP line, not a second line.** The user asked for `192.168.3.2 (nasty-cachalot)`. One text node keeps the existing e2e expectations that match the start of the menu text (`^172.30.0.13`) and `get_by_text(ip)` valid, because both do substring matches. Alternative: a second `ContextMenuLabel`. Rejected, it changes the shape the user named.
- **Suffix on every IP-line state.** `Waiting for IP (nasty-cachalot)` and `Unknown IP (nasty-cachalot)` keep the name visible for a VM that has no IP yet, which is when the user most needs to match a tab to a machine. Alternative: suffix only with a known IP. Rejected, it hides the name exactly when it is useful.
- **Backend rejects pet renames.** The UI guard alone leaves `rename_vm` open to any WebSocket client. The check mirrors `mount_vm`: load the organization with `session.get_one`, answer `InvalidParams` for a pet with the message `VM 'x' is a pet; its title is its name`. Alternative: UI only. Rejected, "forbid" is a rule, not a presentation choice.
- **Pet tab double-click does nothing.** Drop the `onDoubleClick` handler for pet tabs rather than open a read-only field. Same for the "Rename" item: render nothing, so "Menu order" stays "no gap".
- **E2E reset fixture.** The fixture renames VMs 1 to 3 back to their IPs through `rename_vm` notifications. VM 3 is the pet VM of `Two`. No test renames it, so the loop drops VM 3. A rejected notification would be silent, but the loop must not depend on that.

## Risks / Trade-offs

- [A pet VM renamed before this change keeps its old title] → None needed. No test or production flow renames pets today, and the title column stays as it is.
- [The e2e text expectations for the IP line of cattle VMs change] → `test_menu_items_follow_the_order_with_icons` keeps its `^172.30.0.13` prefix match. New assertions use the full `172.30.0.13 (order-box)` text.
