# Spec Delta

## ADDED Requirements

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

### Requirement: Provision dialog
A click on the provision item SHALL open a dialog titled with the item text. The dialog SHALL show the output of the last run as a terminal: a monospace, dark, scrolling block that keeps the latest output in view. On open the page SHALL call `provision_output` for the VM and SHALL then append the `text` of every `provision_output` notification for that VM. When `vm_updated` changes `provision` of the VM, the title SHALL follow.

#### Scenario: Output of a failed run
- **GIVEN** the menu of `ip-box` shows `Provision failed` and the stored output contains `fatal:`
- **WHEN** the user clicks the item
- **THEN** a dialog titled `Provision failed` opens
- **AND** its terminal contains `fatal:`

#### Scenario: Output arrives while open
- **GIVEN** the dialog of `ip-box` is open with the title `Provisioning`
- **WHEN** the page receives `provision_output` with `"id"` of `ip-box` and `"text": "TASK [Mount the work directory]\n"`
- **THEN** the terminal ends with `TASK [Mount the work directory]`

#### Scenario: Run ends while open
- **GIVEN** the dialog of `ip-box` is open with the title `Provisioning`
- **WHEN** the page receives `vm_updated` with `"provision": "done"` for `ip-box`
- **THEN** the dialog title is `Provisioned`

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
The dialog SHALL show a button labelled "Close" in every provision state. A click SHALL close the dialog.

#### Scenario: Close during a run
- **GIVEN** the dialog of `ip-box` is open with the title `Provisioning`
- **WHEN** the user clicks "Close"
- **THEN** the dialog is gone
- **AND** the run goes on
