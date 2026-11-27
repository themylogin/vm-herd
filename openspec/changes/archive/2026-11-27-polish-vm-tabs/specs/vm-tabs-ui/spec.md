# Spec Delta

## MODIFIED Requirements

### Requirement: Busy indicator
Left of the tab label, the page SHALL show a spinner when a running VM that is not waiting is busy and a green checkmark when a running VM that is not waiting is not busy. The indicator SHALL follow `vm_updated` notifications without a page reload.

#### Scenario: VM becomes busy
- **GIVEN** a tab shows a green checkmark
- **WHEN** the page receives `vm_updated` with `"busy": true` for that VM
- **THEN** the tab shows a spinner

#### Scenario: VM becomes idle
- **GIVEN** a tab shows a spinner
- **WHEN** the page receives `vm_updated` with `"busy": false` for that VM
- **THEN** the tab shows a green checkmark

### Requirement: Create from the dialog
"Create" or Enter SHALL call `create_vm` with the selected organization, the name, the chosen template, and the values of the four number fields, with the memory converted from GB to MB. On success the dialog SHALL close and the new VM tab SHALL be current and SHALL show the indicator of a running VM. On an error the dialog SHALL stay open and SHALL show the error message. The new VM tab SHALL appear in every open browser without a reload.

#### Scenario: Create
- **GIVEN** the dialog is open in organization `One` with the name `suspicious-cartwright`, template `One-25.10`, and the fields 2, 2, 3 and 32
- **WHEN** the user presses Enter
- **THEN** the backend receives `create_vm` with `"template": "One-25.10", "cpus": 2, "memory": 2048, "disks": 3, "disk_size": 32`
- **AND** the dialog closes
- **AND** the VM tabs end with `suspicious-cartwright`, and that tab is current

#### Scenario: New VM runs
- **GIVEN** the daemon answers `create_vm` with the new machine and `start_vm` with `null`
- **WHEN** the user creates `suspicious-cartwright`
- **THEN** the backend sent `start_vm` for `one-suspicious-cartwright`
- **AND** the new tab shows the purple "Waiting" spinner and its menu has "Stop"

#### Scenario: Duplicate name
- **GIVEN** `One` has the VM `suspicious-cartwright`
- **WHEN** the user types `suspicious-cartwright` in the dialog and presses Enter
- **THEN** the dialog stays open and shows a message that contains `suspicious-cartwright`
- **AND** the VM tabs did not change

#### Scenario: Pending creation
- **GIVEN** the user pressed Enter and the daemon has not answered yet
- **THEN** the fields are disabled and a spinner labelled "Creating" stands where "Create" was

#### Scenario: Machine creation fails
- **GIVEN** the daemon rejects `create_vm` with the message `VBoxManage: error`
- **WHEN** the user presses Enter
- **THEN** the dialog stays open and shows `VBoxManage: error`
- **AND** the VM tabs did not change

#### Scenario: Start fails
- **GIVEN** the daemon creates the machine and rejects `start_vm` with the message `VBoxManage: error`
- **WHEN** the user presses Enter
- **THEN** the dialog stays open and shows `VBoxManage: error`
- **AND** the VM tabs end with the new VM, and its tab shows the "Stopped" icon

#### Scenario: New VM in another browser
- **GIVEN** the page is open in two browsers
- **WHEN** the user creates a VM in one browser
- **THEN** the other browser shows the new VM tab without a reload

### Requirement: Mount by right-click
A right-click on a VM tab of a `cattle` organization SHALL open a context menu with the items "Rename" and "Mount". In the menu of a mounted VM, a green item "Mounted" SHALL stand in place of "Mount", and a click on it SHALL call nothing. "Mount" SHALL call `mount_vm` for that VM. On an error the page SHALL show the error dialog. A VM tab of a `pet` organization SHALL have no "Mount" item.

#### Scenario: Mount
- **GIVEN** `One` is `cattle`
- **WHEN** the user right-clicks the tab `172.30.0.11` and chooses "Mount"
- **THEN** the backend receives `mount_vm` for that VM

#### Scenario: Pet menu
- **GIVEN** `Two` is `pet`
- **WHEN** the user right-clicks a VM tab of `Two`
- **THEN** the menu has "Rename" and no "Mount"

#### Scenario: Mounted VM menu
- **GIVEN** the tab `172.30.0.11` shows the storage icon
- **WHEN** the user right-clicks it
- **THEN** the menu starts its items with a green `Mounted` item and has no `Mount` item
- **AND** a click on `Mounted` sends no `mount_vm`

#### Scenario: Mount fails
- **GIVEN** the daemon rejects the mount with the message `foreign mount at /dev/one`
- **WHEN** the user chooses "Mount"
- **THEN** the error dialog shows `foreign mount at /dev/one`

### Requirement: Mounted indicator
After the busy indicator, a mounted VM tab SHALL show an orange storage icon labelled "Mounted". A VM that is not mounted SHALL show no storage icon. The icon SHALL follow `vm_updated` and the initial `list_vms` without a page reload.

#### Scenario: Mount moves the icon
- **GIVEN** the tab `172.30.0.11` shows the storage icon
- **WHEN** the user mounts `172.30.0.12`
- **THEN** the tab `172.30.0.12` shows the storage icon and the tab `172.30.0.11` does not

#### Scenario: Initial state
- **GIVEN** the daemon shows the directory of `172.30.0.11` at the `dst` of `One`
- **WHEN** the user opens the page
- **THEN** the tab `172.30.0.11` shows the storage icon

#### Scenario: Orange icon
- **WHEN** the tab `172.30.0.11` shows the storage icon
- **THEN** the icon is orange

### Requirement: Stopped indicator
Left of the tab label, a VM that is not running SHALL show a grey icon labelled "Stopped" instead of the spinner or the checkmark. The icon SHALL follow `vm_updated` and the initial `list_vms` without a page reload.

#### Scenario: Stopped on load
- **GIVEN** the first VM has `"running": false`
- **WHEN** the user opens the page
- **THEN** its tab shows the "Stopped" icon and no "Idle" or "Busy" indicator

#### Scenario: Start replaces the icon
- **GIVEN** a tab shows the "Stopped" icon
- **WHEN** the page receives `vm_updated` with `"running": true`, `"ip_pending": false` and `"provision": null` for that VM
- **THEN** the tab shows a green checkmark

### Requirement: Start and stop by right-click
The context menu of a VM tab SHALL have the item "Start" when the VM is not running and the item "Stop" when it is running. "Start" SHALL call `start_vm` and "Stop" SHALL call `stop_vm` for that VM. While the call runs, the tab SHALL show a red spinner labelled "Pending" instead of its indicator. On an error the page SHALL show the error dialog.

#### Scenario: Start
- **GIVEN** the tab `172.30.0.11` shows the "Stopped" icon
- **WHEN** the user right-clicks it and chooses "Start"
- **THEN** the backend receives `start_vm` for that VM
- **AND** the tab shows the purple "Waiting" spinner

#### Scenario: Stop
- **GIVEN** the tab `172.30.0.11` shows a green checkmark
- **WHEN** the user right-clicks it and chooses "Stop"
- **THEN** the backend receives `stop_vm` for that VM
- **AND** the tab shows the "Stopped" icon

#### Scenario: Pending stop
- **GIVEN** the user chose "Stop" and the backend has not answered yet
- **THEN** the tab shows a red spinner labelled "Pending"
- **AND** when the answer arrives, the tab shows the "Stopped" icon

#### Scenario: Menu of a running VM
- **WHEN** the user right-clicks the tab of a running VM
- **THEN** the menu has "Stop" and no "Start"

#### Scenario: Start fails
- **GIVEN** the daemon rejects the start with the message `name: unknown machine 'one-172.30.0.11'`
- **WHEN** the user chooses "Start"
- **THEN** the error dialog shows `name: unknown machine 'one-172.30.0.11'`
- **AND** the tab keeps the "Stopped" icon

### Requirement: Provision item in the context menu
After the IP line, the context menu of a running VM SHALL show one item that reflects `provision`. With `"running"` it SHALL show a spinner labelled "Provisioning" and the text "Provisioning". With `"failed"` it SHALL show a red cross and the text "Provision failed". With `"done"` it SHALL show a green checkmark and the text "Provisioned". With `null` the menu SHALL have no provision item. The item SHALL follow `vm_updated` without a page reload.

#### Scenario: Run active
- **GIVEN** the VM `ip-box` has `provision` `"running"`
- **WHEN** the user right-clicks its tab
- **THEN** the menu has an item with a spinner and `Provisioning`

#### Scenario: Run failed
- **GIVEN** the VM `ip-box` has `provision` `"failed"`
- **WHEN** the user right-clicks its tab
- **THEN** the menu has an item with a red cross and `Provision failed`

#### Scenario: Run done
- **GIVEN** the VM `ip-box` has `provision` `"done"`
- **WHEN** the user right-clicks its tab
- **THEN** the menu has an item with a green checkmark and `Provisioned`

#### Scenario: Never provisioned
- **GIVEN** the VM `172.30.0.11` has `provision` `null`
- **WHEN** the user right-clicks its tab
- **THEN** the menu has no `Provisioning`, `Provision failed` or `Provisioned` item

#### Scenario: Stopped VM
- **GIVEN** the VM `ip-box` has `provision` `"done"` and `"running": false`
- **WHEN** the user right-clicks its tab
- **THEN** the menu has no `Provisioned` item

#### Scenario: State changes while the menu is open
- **GIVEN** the menu of `ip-box` shows `Provisioning`
- **WHEN** the page receives `vm_updated` with `"provision": "done"` for `ip-box`
- **THEN** the item shows a green checkmark and `Provisioned`

## ADDED Requirements

### Requirement: Waiting indicator
Left of the tab label, a running VM with `ip_pending` `true` or `provision` `"running"` SHALL show a purple spinner labelled "Waiting" instead of the busy spinner or the checkmark. The red "Pending" spinner and the "Stopped" icon SHALL take precedence over it. The indicator SHALL follow `vm_updated` without a page reload.

#### Scenario: Waiting for the IP
- **GIVEN** a tab shows the "Stopped" icon
- **WHEN** the page receives `vm_updated` with `"running": true` and `"ip_pending": true` for that VM
- **THEN** the tab shows a purple spinner labelled "Waiting"

#### Scenario: Provisioning
- **GIVEN** the VM `ip-box` runs and has `provision` `"running"`
- **WHEN** the page receives `vm_updated` with `"busy": true` for `ip-box`
- **THEN** the tab shows the purple "Waiting" spinner and no "Busy" spinner

#### Scenario: Ready
- **GIVEN** the tab of `ip-box` shows the "Waiting" spinner
- **WHEN** the page receives `vm_updated` with `"ip_pending": false` and `"provision": "done"` for `ip-box`
- **THEN** the tab shows a green checkmark

### Requirement: Reload after the first provision
When `provision` of a VM becomes `"done"` and the page has not seen that VM with `provision` `"done"` before, the page SHALL reload the iframe of that VM if its tab is current. A later run that ends in `"done"` SHALL not reload the iframe.

#### Scenario: First provision of the current VM
- **GIVEN** the tab of `prov-box` is current and its iframe shows `http://172.30.0.13:3080/workspace`
- **WHEN** the first provision run of `prov-box` ends with `"done"`
- **THEN** the iframe of `prov-box` loads its page again

#### Scenario: Provision again
- **GIVEN** the tab of `prov-box` is current and the page has seen `prov-box` with `provision` `"done"`
- **WHEN** the user clicks "Provision again" and the run ends with `"done"`
- **THEN** the iframe of `prov-box` was not reloaded

#### Scenario: VM not current
- **GIVEN** the tab of `prov-box` is not current
- **WHEN** the first provision run of `prov-box` ends with `"done"`
- **THEN** the current iframe was not reloaded

### Requirement: Rename by double-click
A double-click on a VM tab SHALL replace the label with the same text field as "Rename" in the context menu.

#### Scenario: Double-click
- **WHEN** the user double-clicks a tab, types `build box` and presses Enter
- **THEN** the tab label is `build box`
- **AND** after a page reload the label is still `build box`

### Requirement: Menu order
After the IP line, the items of the context menu SHALL follow this order: "Mount" or "Mounted", "Start" or "Stop", the provision item, "Rename", "Delete". An item that the VM does not have SHALL leave no gap.

#### Scenario: Cattle VM with a provision
- **GIVEN** the cattle VM `ip-box` runs, is not mounted and has `provision` `"done"`
- **WHEN** the user right-clicks its tab
- **THEN** the menu items are `Mount`, `Stop`, `Provisioned`, `Rename`, `Delete`

#### Scenario: Pet VM
- **GIVEN** the pet VM `172.30.0.13` runs and has `provision` `null`
- **WHEN** the user right-clicks its tab
- **THEN** the menu items are `Stop`, `Rename`, `Delete`

### Requirement: Menu icons
Every item of the context menu SHALL show an icon left of its text. The provision item SHALL keep its state icon.

#### Scenario: Icons
- **WHEN** the user right-clicks the tab of a running cattle VM that is not mounted
- **THEN** the items `Mount`, `Stop`, `Rename` and `Delete` each show an icon

### Requirement: Red Delete item
The "Delete" item of the context menu SHALL show its text and its icon in red.

#### Scenario: Red item
- **WHEN** the user right-clicks a VM tab
- **THEN** the item `Delete` and its icon are red

### Requirement: IP in the tab bar
At the right end of the VM tabs, the page SHALL show the `ip` of the current VM. When the current VM has `ip` `null`, or the organization has no VMs, the page SHALL show no IP there. The IP SHALL follow `vm_updated` and tab switches without a page reload.

#### Scenario: Known IP
- **GIVEN** the tab `172.30.0.11` is current and its VM has `ip` `172.30.0.11`
- **THEN** the right end of the VM tabs shows `172.30.0.11`

#### Scenario: Switch tab
- **GIVEN** the tab `172.30.0.11` is current
- **WHEN** the user clicks the tab `172.30.0.12`
- **THEN** the right end of the VM tabs shows `172.30.0.12`

#### Scenario: No IP
- **WHEN** the user clicks the tab of a VM with `ip` `null`
- **THEN** the right end of the VM tabs shows no IP

#### Scenario: Address arrives
- **GIVEN** the current VM `ip-box` has `ip` `null`
- **WHEN** the page receives `vm_updated` with `"ip": "172.30.0.13"` for `ip-box`
- **THEN** the right end of the VM tabs shows `172.30.0.13`
