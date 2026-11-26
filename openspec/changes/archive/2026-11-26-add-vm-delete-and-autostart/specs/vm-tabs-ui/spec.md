# Spec Delta

## ADDED Requirements

### Requirement: Error dialog
When a menu action or a button fails, the page SHALL open a dialog titled "Error" that shows the error message and a button "Close". "Close" SHALL close the dialog. The page SHALL not use the browser's native `alert` or `confirm`.

#### Scenario: Action fails
- **GIVEN** the daemon rejects the mount with the message `foreign mount at /dev/one`
- **WHEN** the user chooses "Mount"
- **THEN** a dialog titled `Error` shows `foreign mount at /dev/one`
- **AND** a click on "Close" closes it

#### Scenario: No native dialog
- **WHEN** any action of the page fails
- **THEN** the browser opens no native `alert`

### Requirement: Delete by right-click
The context menu of a VM tab SHALL end with the item "Delete". Choosing it SHALL open a dialog titled `Delete <VM title>?` with the buttons "Cancel" and "Delete". "Cancel" SHALL close the dialog and change nothing. "Delete" SHALL close the dialog and call `delete_vm` for that VM. While the call runs, the tab SHALL show a red spinner labelled "Pending" instead of its indicator. On an error the page SHALL show the error dialog and the tab SHALL stay.

#### Scenario: Delete
- **GIVEN** `Four` has the VM `doomed`
- **WHEN** the user right-clicks its tab, chooses "Delete" and clicks "Delete" in the dialog titled `Delete doomed?`
- **THEN** the backend receives `delete_vm` for that VM
- **AND** the tab `doomed` is gone

#### Scenario: Cancel
- **WHEN** the user chooses "Delete" and clicks "Cancel"
- **THEN** the dialog is gone
- **AND** the backend receives no `delete_vm` and the tab stays

#### Scenario: Pending delete
- **GIVEN** the user clicked "Delete" in the dialog and the backend has not answered yet
- **THEN** the tab shows a red spinner labelled "Pending"

#### Scenario: Delete fails and succeeds on the second try
- **GIVEN** the vm-herd-vm daemon rejects `destroy_vm` with the message `VBoxManage: error`
- **WHEN** the user chooses "Delete" and clicks "Delete"
- **THEN** the error dialog shows `VBoxManage: error`
- **AND** the tab stays
- **WHEN** the daemon answers `destroy_vm` with `null` and the user chooses "Delete" and clicks "Delete" again
- **THEN** the tab is gone

### Requirement: Tab of a deleted VM disappears
The page SHALL remove the tab and the iframe of a VM when it receives `vm_deleted` for that VM, in every open browser, without a reload. When the current tab of the organization is removed, the first VM tab of the organization SHALL become current.

#### Scenario: Current tab deleted
- **GIVEN** `Four` has the VMs `keep` and `doomed`, and `doomed` is current
- **WHEN** the user deletes `doomed`
- **THEN** the VM tabs are `keep` only, and `keep` is current

#### Scenario: Delete in another browser
- **GIVEN** the page is open in two browsers
- **WHEN** the user deletes a VM in one browser
- **THEN** the other browser shows no tab for that VM without a reload

## MODIFIED Requirements

### Requirement: Create from the dialog
"Create" or Enter SHALL call `create_vm` with the selected organization, the name, the chosen template, and the values of the four number fields, with the memory converted from GB to MB. The memory field SHALL step in 2 GB. While the call runs, the fields SHALL be disabled and a spinner SHALL replace "Create". On success the dialog SHALL close and the new VM tab SHALL be current and SHALL show the indicator of a running VM. On an error the dialog SHALL stay open and SHALL show the error message. The new VM tab SHALL appear in every open browser without a reload.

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
- **AND** the new tab shows a green checkmark and its menu has "Stop"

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
A right-click on a VM tab of a `cattle` organization SHALL open a context menu with the items "Rename" and "Mount". "Mount" SHALL call `mount_vm` for that VM. On an error the page SHALL show the error dialog. A VM tab of a `pet` organization SHALL have no "Mount" item.

#### Scenario: Mount
- **GIVEN** `One` is `cattle`
- **WHEN** the user right-clicks the tab `172.30.0.11` and chooses "Mount"
- **THEN** the backend receives `mount_vm` for that VM

#### Scenario: Pet menu
- **GIVEN** `Two` is `pet`
- **WHEN** the user right-clicks a VM tab of `Two`
- **THEN** the menu has "Rename" and no "Mount"

#### Scenario: Mount fails
- **GIVEN** the daemon rejects the mount with the message `foreign mount at /dev/one`
- **WHEN** the user chooses "Mount"
- **THEN** the error dialog shows `foreign mount at /dev/one`

### Requirement: Start and stop by right-click
The context menu of a VM tab SHALL have the item "Start" when the VM is not running and the item "Stop" when it is running. "Start" SHALL call `start_vm` and "Stop" SHALL call `stop_vm` for that VM. While the call runs, the tab SHALL show a red spinner labelled "Pending" instead of its indicator. On an error the page SHALL show the error dialog.

#### Scenario: Start
- **GIVEN** the tab `172.30.0.11` shows the "Stopped" icon
- **WHEN** the user right-clicks it and chooses "Start"
- **THEN** the backend receives `start_vm` for that VM
- **AND** the tab shows a green checkmark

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

### Requirement: Refresh button
At the right end of the organization tabs, the page SHALL show a button labelled "Refresh". A click SHALL call `refresh_vms`. On an error the page SHALL show the error dialog.

#### Scenario: Refresh
- **GIVEN** the tab `172.30.0.11` shows a green checkmark and the daemon now reports its machine as `poweroff`
- **WHEN** the user clicks "Refresh"
- **THEN** the tab shows the "Stopped" icon

#### Scenario: Refresh fails
- **GIVEN** the daemon is down
- **WHEN** the user clicks "Refresh"
- **THEN** the error dialog shows the error message

### Requirement: Provision again button
The dialog SHALL show a button labelled "Provision again" when `provision` of the VM is `"failed"` or `"done"`, and no such button while it is `"running"`. A click SHALL call `provision_vm` for the VM and SHALL empty the terminal. On an error the page SHALL show the error dialog.

#### Scenario: Provision again after a failure
- **GIVEN** the dialog of `ip-box` is open with the title `Provision failed`
- **WHEN** the user clicks "Provision again"
- **THEN** the backend receives `provision_vm` for `ip-box`
- **AND** the terminal is empty and then fills with the output of the new run
- **AND** the title is `Provisioning` and the button is gone

#### Scenario: Provision again after success
- **GIVEN** the dialog of `ip-box` is open with the title `Provisioned`
- **WHEN** the user right-clicks the tab and clicks the item
- **THEN** the dialog shows the button "Provision again"

#### Scenario: Provision fails to start
- **GIVEN** the backend rejects `provision_vm` with the message `VM 'ip-box' has no IP`
- **WHEN** the user clicks "Provision again"
- **THEN** the error dialog shows `VM 'ip-box' has no IP`
