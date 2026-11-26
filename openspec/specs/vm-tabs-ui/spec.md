# vm-tabs-ui Specification

## Purpose

Defines the browser page that shows one tab per VM, the codeg workspace of the current VM, and the busy indicator of each VM.

## Requirements

### Requirement: Tab list
The page SHALL show one tab per VM in `list_vms` order. Each tab label SHALL be the VM title. The page SHALL be served on host port 3081.

#### Scenario: Page load
- **GIVEN** the table has two VMs
- **WHEN** the user opens `http://localhost:3081/`
- **THEN** the page shows two tabs with the VM titles

### Requirement: Current tab
Exactly one tab SHALL be current. On load the first tab SHALL be current. A click on a tab SHALL make it current. The current tab SHALL show `http://<ip>:3080/workspace` of its VM in an iframe.

#### Scenario: Switch tab
- **GIVEN** the first tab is current
- **WHEN** the user clicks the second tab
- **THEN** the second tab is current
- **AND** the page shows the iframe of the second VM

#### Scenario: Iframe keeps its state
- **GIVEN** the user worked in the iframe of the first VM
- **WHEN** the user switches to the second tab and back
- **THEN** the iframe of the first VM was not reloaded

### Requirement: Busy indicator
Left of the tab label, the page SHALL show a spinner when the VM is busy and a green checkmark when it is not busy. The indicator SHALL follow `vm_updated` notifications without a page reload.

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
