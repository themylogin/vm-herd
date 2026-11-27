## MODIFIED Requirements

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

### Requirement: Provision item in the context menu
After the IP line, the context menu of a VM tab SHALL show one item that reflects `provision`. With `"running"` it SHALL show a spinner labelled "Provisioning" and the text "Provisioning". With `"failed"` it SHALL show a red cross and the text "Provision failed". With `"done"` it SHALL show a green checkmark and the text "Provisioned". With `null` the menu SHALL have no provision item. The item SHALL follow `vm_updated` without a page reload.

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

## ADDED Requirements

### Requirement: Memory field step
The memory field of the create dialog SHALL step in 2 GB, with a minimum of 2 GB.

#### Scenario: Step up
- **GIVEN** the memory field shows `6`
- **WHEN** the user presses the up arrow in the memory field
- **THEN** the memory field shows `8`

### Requirement: Dialog locked while creating
While `create_vm` runs, the fields of the create dialog SHALL be disabled, and a spinner SHALL replace "Create".

#### Scenario: Typing during the call
- **GIVEN** the user clicked "Create" and `create_vm` has not answered
- **WHEN** the user types in the name field
- **THEN** the name does not change

### Requirement: Provision icon colour on focus
The cross and the checkmark of the provision item SHALL keep their colour while the item is focused.

#### Scenario: Focused checkmark
- **GIVEN** `provision` of `box` is `"done"` and its context menu is open
- **WHEN** the user moves the focus to the provision item with the arrow keys
- **THEN** the checkmark stays green
