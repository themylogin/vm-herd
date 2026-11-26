# Spec Delta

## ADDED Requirements

### Requirement: Stopped indicator
Left of the tab label, a VM that is not running SHALL show a grey icon labelled "Stopped" instead of the spinner or the checkmark. The icon SHALL follow `vm_updated` and the initial `list_vms` without a page reload.

#### Scenario: Stopped on load
- **GIVEN** the first VM has `"running": false`
- **WHEN** the user opens the page
- **THEN** its tab shows the "Stopped" icon and no "Idle" or "Busy" indicator

#### Scenario: Start replaces the icon
- **GIVEN** a tab shows the "Stopped" icon
- **WHEN** the page receives `vm_updated` with `"running": true` for that VM
- **THEN** the tab shows a green checkmark

### Requirement: Start and stop by right-click
The context menu of a VM tab SHALL have the item "Start" when the VM is not running and the item "Stop" when it is running. "Start" SHALL call `start_vm` and "Stop" SHALL call `stop_vm` for that VM. While the call runs, the tab SHALL show a red spinner labelled "Pending" instead of its indicator. On an error the page SHALL show the error message in an alert.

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
- **THEN** the page shows an alert with `name: unknown machine 'one-172.30.0.11'`
- **AND** the tab keeps the "Stopped" icon

### Requirement: Refresh button
At the right end of the organization tabs, the page SHALL show a button labelled "Refresh". A click SHALL call `refresh_vms`. On an error the page SHALL show the error message in an alert.

#### Scenario: Refresh
- **GIVEN** the tab `172.30.0.11` shows a green checkmark and the daemon now reports its machine as `poweroff`
- **WHEN** the user clicks "Refresh"
- **THEN** the tab shows the "Stopped" icon

#### Scenario: Refresh fails
- **GIVEN** the daemon is down
- **WHEN** the user clicks "Refresh"
- **THEN** the page shows an alert with the error message

### Requirement: Template choice
When the dialog opens, the page SHALL call `list_templates` for the selected organization. The "Template" choice SHALL list the result names in order, with the first one chosen. The chosen template SHALL fill "CPUs", "Memory (GB)", "Disks" and "Disk size (GB)" with its values, the memory as GB. A change of the template SHALL fill the four fields again.

#### Scenario: Defaults from the first template
- **GIVEN** `list_templates` returns `One-25.04` (2 CPUs, 4096 MB, 2 disks of 8 GB) and `One-25.10` (4, 6144, 6, 16)
- **WHEN** the user clicks "Add VM"
- **THEN** "Template" shows `One-25.04`
- **AND** the fields hold 2, 4, 2 and 8

#### Scenario: Template change refills the fields
- **GIVEN** the dialog shows `One-25.04` and the user typed 8 into "CPUs"
- **WHEN** the user chooses `One-25.10`
- **THEN** the fields hold 4, 6, 6 and 16

### Requirement: No usable template
When `list_templates` returns no template, the dialog SHALL show the message `No template matches <glob>`, where `<glob>` is the organization `template`. When `list_templates` fails, the dialog SHALL show the error message. In both cases "Create" SHALL be disabled.

#### Scenario: No template
- **GIVEN** `Three` has `template` `Three` and the daemon lists no template `Three`
- **WHEN** the user clicks "Add VM" in `Three`
- **THEN** the dialog shows `No template matches Three`
- **AND** "Create" is disabled

#### Scenario: Daemon down
- **GIVEN** the daemon rejects `list_templates` with the message `Connection refused`
- **WHEN** the user clicks "Add VM"
- **THEN** the dialog shows `Connection refused`
- **AND** "Create" is disabled

## MODIFIED Requirements

### Requirement: Busy indicator
Left of the tab label, the page SHALL show a spinner when a running VM is busy and a green checkmark when a running VM is not busy. The indicator SHALL follow `vm_updated` notifications without a page reload.

#### Scenario: VM becomes busy
- **GIVEN** a tab shows a green checkmark
- **WHEN** the page receives `vm_updated` with `"busy": true` for that VM
- **THEN** the tab shows a spinner

#### Scenario: VM becomes idle
- **GIVEN** a tab shows a spinner
- **WHEN** the page receives `vm_updated` with `"busy": false` for that VM
- **THEN** the tab shows a green checkmark

### Requirement: Add VM button
At the right end of the VM tabs, the page SHALL show a button labelled "Add VM". A click SHALL open a dialog with a text field labelled "Name", a choice labelled "Template", number fields labelled "CPUs", "Memory (GB)", "Disks" and "Disk size (GB)", and a button "Create". In a `cattle` organization the name field SHALL hold a generated name of the form `<adjective>-<surname>` that no VM of the organization has. In a `pet` organization the name field SHALL be empty.

#### Scenario: Cattle prefill
- **GIVEN** the selected organization is `cattle`
- **WHEN** the user clicks "Add VM"
- **THEN** the dialog shows a field "Name" with a value that matches `^[a-z]+-[a-z]+$`
- **AND** no VM tab of the organization has that name

#### Scenario: Pet prefill
- **GIVEN** the selected organization is `pet`
- **WHEN** the user clicks "Add VM"
- **THEN** the field "Name" is empty

### Requirement: Create from the dialog
"Create" or Enter SHALL call `create_vm` with the selected organization, the name, the chosen template, and the values of the four number fields, with the memory converted from GB to MB. The memory field SHALL step in 2 GB. While the call runs, the fields SHALL be disabled and a spinner SHALL replace "Create". On success the dialog SHALL close and the new VM tab SHALL be current. On an error the dialog SHALL stay open and SHALL show the error message. The new VM tab SHALL appear in every open browser without a reload.

#### Scenario: Create
- **GIVEN** the dialog is open in organization `One` with the name `suspicious-cartwright`, template `One-25.10`, and the fields 2, 2, 3 and 32
- **WHEN** the user presses Enter
- **THEN** the backend receives `create_vm` with `"template": "One-25.10", "cpus": 2, "memory": 2048, "disks": 3, "disk_size": 32`
- **AND** the dialog closes
- **AND** the VM tabs end with `suspicious-cartwright`, and that tab is current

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

#### Scenario: New VM in another browser
- **GIVEN** the page is open in two browsers
- **WHEN** the user creates a VM in one browser
- **THEN** the other browser shows the new VM tab without a reload
