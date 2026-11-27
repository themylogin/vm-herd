# Design

## Context

All the changes in this design are in `frontend/src/main.tsx`. The page already gets `running`, `ip_pending`, `provision` and `mounted` for every VM through `list_vms` and `vm_updated`. These fields are enough for every new behavior, so the backend and the API stay as they are. The `Indicator` component picks one icon from `pending`, `running` and `busy`. Each visited VM keeps a mounted iframe, and a remount reloads that iframe.

## Goals / Non-Goals

**Goals:**
- Derive the waiting state and the first successful provision from the VM fields that the page already gets.

**Non-Goals:**
- A backend flag for "first provision".
- A reload of the hidden iframes.

## Decisions

### Waiting state in the indicator

`Indicator` gets a `waiting` prop: `vm.ip_pending || vm.provision === "running"`. The order of checks is `pending`, then `!running`, then `waiting`, then `busy`. `waiting` gives `LoaderCircle` with `animate-spin text-purple-600` and `aria-label="Waiting"`. The organization indicator passes `waiting={false}`, so it keeps its current behavior.

Waiting takes precedence over busy, because codeg is not usable before its IP is known and its provision is done.

### First provision detected in the page

`App` keeps a ref with the ids of the VMs that the page has seen with `provision` `"done"`. The ref starts with the ids from the first `list_vms`. An effect on `list` checks every VM with `"done"` that is not in the ref and adds it. When that VM is the current VM, the effect increments a per-VM reload counter in state. The iframe key is `${vm.id}:${reloads[vm.id] ?? 0}`, so a new key remounts the iframe and loads its page again.

Alternatives:
- A backend flag that marks the first run. It changes the API for a UI concern, so we do not use it.
- A reload on every change from `"running"` to `"done"`. It also reloads after "Provision again" and loses the frame state.
- `iframe.contentWindow.location.reload()`. The browser blocks it for a cross-origin frame.

This rule also covers a page that opens during the first run. It also covers a first run that failed and then passes with "Provision again", because codeg did not work before that run.

### Rename by double-click

The tab `div` gets `onDoubleClick={() => setRenaming(vm.id)}`. The two clicks of the double-click select the tab first, so the renamed tab is current. This is the same tab that the click selects today.

### Menu

The items are in this order: Mount (`HardDrive`), Start (`Play`) or Stop (`Square`), the provision item (its state icon), Rename (`Pencil`), Delete (`Trash2`). The IP label stays above them. A cattle VM that is not mounted shows "Mount". A mounted cattle VM shows "Mounted" with the same icon and no `onSelect`. Its item and its icon get `text-green-600`, and the item also gets `focus:text-green-600`. `cn` merges that class over the `focus:text-accent-foreground` of the item, so the green stays on focus. The icon has its own `text-` class, so the focus rule for icons does not apply to it. The provision item shows when `vm.running && vm.provision !== null`. "Delete" uses `variant="destructive"` of `ContextMenuItem`. That variant already colours the text and the icon with `text-destructive`, also when the item has focus.

### IP in the tab bar

A `span` with `aria-label="IP"` and `ml-auto` follows the "Add VM" button inside the VM tab list. It shows `ip` of the current VM when that value is not null. The e2e VM titles are IPs, so tests find the bar IP through the label and not through the text.

### Mounted icon

`HardDrive` on the tab gets `text-orange-500`.

## Risks / Trade-offs

- [A VM that becomes `"done"` while its tab is not current enters the ref with no reload, so its hidden iframe keeps the old page] → The spec limits the reload to the current tab. The user can reload the page.
- [Existing e2e tests expect "Idle" right after "Start" or a creation, but the fake vm-herd-vm keeps `ip_pending` until a test sets an IP] → Tasks change these assertions to "Waiting".
