# Proposal

## Why

The VM tabs do not show that a VM is still on its way to a usable codeg: waiting for its IP or provisioning. After the first provision run, the current tab still shows the frame that loaded before codeg ran. The right-click menu has no icons, shows items that do nothing useful in the current state, and has no fixed order.

## What Changes

- **Waiting indicator:** a running VM with `ip_pending` `true` or `provision` `"running"` shows a purple spinner labelled "Waiting" instead of the busy spinner or the checkmark. The red "Pending" spinner and the grey "Stopped" icon still take precedence.
- **Reload after the first provision:** when `provision` of a VM becomes `"done"` and the page has not seen that VM as `"done"` before, the page reloads the iframe of that VM if its tab is current.
- **Rename by double-click:** a double-click on a VM tab opens the same rename field as "Rename" in the menu.
- **Menu order:** after the IP line, the items are "Mount" or "Mounted", "Start" or "Stop", the provision item, "Rename" and "Delete", in this order.
- **Menu icons:** every menu item shows an icon. The provision item keeps its state icon.
- **Red "Delete":** the "Delete" item and its icon are red.
- **Provision item only while running:** the menu of a stopped VM has no provision item.
- **Mounted item:** in the menu of a mounted VM, a green item "Mounted" stands in place of "Mount". A click on it does nothing.
- **IP in the tab bar:** at the right end of the VM tab bar, the page shows the `ip` of the current VM. A current VM without `ip` shows nothing there.
- **Orange mounted icon:** the "Mounted" storage icon on a VM tab is orange.

Out of scope: a change to the backend or the API; a change to the organization indicator; a reload of a hidden iframe.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-tabs-ui`: the busy indicator gains the waiting state; the current iframe reloads after the first successful provision; rename by double-click; the order, the icons and the visibility of the menu items; the red "Delete"; the IP of the current VM in the tab bar; the orange mounted icon. Scenarios that expect a green checkmark right after a start or a creation change to the waiting spinner.

## Impact

- Frontend: `frontend/src/main.tsx` (indicator, iframe reload, double-click, menu, tab bar IP, icon colour).
- Tests: `tests/e2e/test_ui.py` (new tests; start and create tests expect "Waiting" instead of "Idle").
- Docs: `README.md` (tab icons, menu, double-click, IP in the tab bar).
