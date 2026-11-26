# vm-tabs-ui Specification

## Purpose

Defines the browser page that shows one tab per VM, the codeg workspace of the current VM, and the busy indicator of each VM.

## Requirements

### Requirement: Tab list
The page SHALL show one tab per VM of the selected organization, in `list_vms` order. Each tab label SHALL be the VM title. The page SHALL be served on host port 3081.

#### Scenario: Page load
- **GIVEN** the first organization has two VMs
- **WHEN** the user opens `http://localhost:3081/`
- **THEN** the page shows two VM tabs with the VM titles

### Requirement: Current tab
Each organization SHALL have exactly one current VM tab, if it has VMs. On the first visit to an organization, its first VM tab SHALL be current. A click on a VM tab SHALL make it current. A return to an organization SHALL show its last current VM tab. The current tab SHALL show `http://<ip>:3080/workspace` of its VM in an iframe. A VM without `ip` SHALL show no iframe.

#### Scenario: Switch tab
- **GIVEN** the first tab is current
- **WHEN** the user clicks the second tab
- **THEN** the second tab is current
- **AND** the page shows the iframe of the second VM

#### Scenario: Iframe keeps its state
- **GIVEN** the user worked in the iframe of the first VM
- **WHEN** the user switches to the second tab and back
- **THEN** the iframe of the first VM was not reloaded

#### Scenario: Return to an organization
- **GIVEN** the second VM tab of `truenas` is current
- **WHEN** the user selects `personal` and then `truenas` again
- **THEN** the second VM tab of `truenas` is current, and its iframe was not reloaded

#### Scenario: VM without IP
- **WHEN** the user clicks the tab of a VM with `ip` `null`
- **THEN** the tab is current
- **AND** the page shows no visible iframe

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

### Requirement: Rename by right-click
A right-click on a tab SHALL open a context menu with the item "Rename". Choosing "Rename" SHALL replace the label with a text field that holds the title. Enter or a focus loss SHALL save the text through `rename_vm`.

#### Scenario: Rename
- **WHEN** the user right-clicks a tab, chooses "Rename", types `build box` and presses Enter
- **THEN** the tab label is `build box`
- **AND** after a page reload the label is still `build box`

#### Scenario: Rename in another browser
- **GIVEN** the page is open in two browsers
- **WHEN** the user renames a tab in one browser
- **THEN** the other browser shows the new label without a reload

### Requirement: Codeg secret stays on the server
The page SHALL not contain or request the codeg secret. All codeg API calls SHALL go through the backend.

#### Scenario: No secret in the browser
- **WHEN** the page loads and runs
- **THEN** no response to the browser from vm-herd contains the value of `CODEG_BEARER`

### Requirement: Organization selector
Above the VM tabs, the page SHALL show one tab per organization in `list_organizations` order. Each label SHALL be the organization title. On load the first organization SHALL be selected. A click on an organization tab SHALL select it.

#### Scenario: Select an organization
- **GIVEN** `truenas` is selected and has VM `192.168.0.254`
- **AND** `personal` has VM `192.168.0.198`
- **WHEN** the user clicks the `Personal` tab
- **THEN** the VM tabs show only `192.168.0.198`

#### Scenario: Organization without VMs
- **WHEN** the user selects an organization that has no VMs
- **THEN** the page shows no VM tabs and no iframe

### Requirement: Organization indicator
Left of each organization label, the page SHALL show a spinner when at least one VM of the organization is busy. Otherwise it SHALL show a green checkmark. The indicator SHALL follow `vm_updated` notifications without a page reload.

#### Scenario: One VM busy
- **GIVEN** `truenas` has two VMs and neither is busy
- **WHEN** one of them becomes busy
- **THEN** the `TrueNAS` tab shows a spinner

#### Scenario: Busy VM in another organization
- **GIVEN** `personal` is selected
- **WHEN** a VM of `truenas` becomes busy
- **THEN** the `TrueNAS` tab shows a spinner and the `Personal` tab keeps its green checkmark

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

### Requirement: Mount by right-click
A right-click on a VM tab of a `cattle` organization SHALL open a context menu with the items "Rename" and "Mount". "Mount" SHALL call `mount_vm` for that VM. On an error the page SHALL show the error message in an alert. A VM tab of a `pet` organization SHALL have no "Mount" item.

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
- **THEN** the page shows an alert with `foreign mount at /dev/one`

### Requirement: Mounted indicator
After the busy indicator, a mounted VM tab SHALL show a storage icon labelled "Mounted". A VM that is not mounted SHALL show no storage icon. The icon SHALL follow `vm_updated` and the initial `list_vms` without a page reload.

#### Scenario: Mount moves the icon
- **GIVEN** the tab `172.30.0.11` shows the storage icon
- **WHEN** the user mounts `172.30.0.12`
- **THEN** the tab `172.30.0.12` shows the storage icon and the tab `172.30.0.11` does not

#### Scenario: Initial state
- **GIVEN** the daemon shows the directory of `172.30.0.11` at the `dst` of `One`
- **WHEN** the user opens the page
- **THEN** the tab `172.30.0.11` shows the storage icon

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

### Requirement: IP line in the context menu
The context menu of a VM tab SHALL start with a text line about the IP. With `ip_pending` `true` it SHALL show a spinner labelled "Resolving" and then "Waiting for IP" when `ip` is `null`, or the `ip` when it is known. With `ip_pending` `false` it SHALL show the `ip`, or "Unknown IP" when `ip` is `null`. The line SHALL follow `vm_updated` without a page reload.

#### Scenario: First start
- **GIVEN** the VM `ip-box` has `ip` `null` and the user chose "Start"
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with a spinner and `Waiting for IP`

#### Scenario: Known IP checked again
- **GIVEN** the VM `172.30.0.11` has `ip` `172.30.0.11` and `ip_pending` `true`
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with a spinner and `172.30.0.11`

#### Scenario: IP known
- **GIVEN** the VM `172.30.0.11` has `ip_pending` `false`
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with `172.30.0.11` and no spinner

#### Scenario: No IP
- **GIVEN** the stopped VM `ip-box` has `ip` `null`
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with `Unknown IP` and no spinner

#### Scenario: Address arrives
- **GIVEN** the menu of `ip-box` shows `Waiting for IP`
- **WHEN** the page receives `vm_updated` with `"ip": "172.30.0.13"` and `"ip_pending": false`
- **THEN** the menu shows `172.30.0.13` and no spinner
- **AND** the current tab shows the iframe of `http://172.30.0.13:3080/workspace`

### Requirement: Provision item in the context menu
After the IP line, the context menu of a VM tab SHALL show one item that reflects `provision`. With `"running"` it SHALL show a spinner labelled "Provisioning" and the text "Provisioning". With `"failed"` it SHALL show a red cross and the text "Provision failed". With `"done"` it SHALL show a green checkmark and the text "Provisioned". The cross and the checkmark SHALL keep their colour while the item is focused. With `null` the menu SHALL have no provision item. The item SHALL follow `vm_updated` without a page reload.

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

#### Scenario: State changes while the menu is open
- **GIVEN** the menu of `ip-box` shows `Provisioning`
- **WHEN** the page receives `vm_updated` with `"provision": "done"` for `ip-box`
- **THEN** the item shows a green checkmark and `Provisioned`

### Requirement: Provision dialog
A click on the provision item SHALL open a dialog titled `<VM title>: <item text>`. The dialog SHALL show the output of the last run as a terminal: a monospace, dark, scrolling block that keeps the latest output in view. On open the page SHALL call `provision_output` for the VM and SHALL then append the `text` of every `provision_output` notification for that VM. When `vm_updated` changes `provision` of the VM, the title SHALL follow.

#### Scenario: Output of a failed run
- **GIVEN** the menu of `ip-box` shows `Provision failed` and the stored output contains `fatal:`
- **WHEN** the user clicks the item
- **THEN** a dialog titled `ip-box: Provision failed` opens
- **AND** its terminal contains `fatal:`

#### Scenario: Output arrives while open
- **GIVEN** the dialog of `ip-box` is open with the title `Provisioning`
- **WHEN** the page receives `provision_output` with `"id"` of `ip-box` and `"text": "TASK [Mount the work directory]\n"`
- **THEN** the terminal ends with `TASK [Mount the work directory]`

#### Scenario: Run ends while open
- **GIVEN** the dialog of `ip-box` is open with the title `Provisioning`
- **WHEN** the page receives `vm_updated` with `"provision": "done"` for `ip-box`
- **THEN** the dialog title is `ip-box: Provisioned`

### Requirement: Provision again button
The dialog SHALL show a button labelled "Provision again" when `provision` of the VM is `"failed"` or `"done"`, and no such button while it is `"running"`. A click SHALL call `provision_vm` for the VM and SHALL empty the terminal. On an error the page SHALL show the error message in an alert.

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
- **THEN** the page shows an alert with `VM 'ip-box' has no IP`

### Requirement: Close button
The dialog SHALL show a button labelled "Close" in every provision state, as the last button. A click SHALL close the dialog.

#### Scenario: Close during a run
- **GIVEN** the dialog of `ip-box` is open with the title `Provisioning`
- **WHEN** the user clicks "Close"
- **THEN** the dialog is gone
- **AND** the run goes on
