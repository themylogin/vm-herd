# Spec Delta

## ADDED Requirements

### Requirement: Drag to reorder organizations
The user SHALL be able to drag an organization tab sideways along the organization tabs. While the button is held, the dragged tab SHALL follow the pointer, and the other tabs SHALL move aside, so the row shows the new order before the release. On release the page SHALL call `reorder_organizations` with every organization id in the new order.

#### Scenario: Move the last organization to the front
- **GIVEN** the organization tabs are `One`, `Two`, `Three`
- **WHEN** the user drags `Three` to the left end of the row and releases
- **THEN** the organization tabs are `Three`, `One`, `Two`
- **AND** after a page reload they are still `Three`, `One`, `Two`

#### Scenario: New order shows before the release
- **GIVEN** the organization tabs are `One`, `Two`, `Three`
- **WHEN** the user drags `One` past the middle of `Two` and holds the button
- **THEN** the organization tabs are `Two`, `One`, `Three`
- **AND** the backend has received no reorder call yet

### Requirement: Drag to reorder VMs
The user SHALL be able to drag a VM tab sideways along the VM tabs of the selected organization. While the button is held, the dragged tab SHALL follow the pointer, and the other tabs SHALL move aside, so the row shows the new order before the release. On release the page SHALL call `reorder_vms` with the selected organization and every VM id of it in the new order.

#### Scenario: Swap two VMs
- **GIVEN** the VM tabs of `One` are `172.30.0.11`, `172.30.0.12`
- **WHEN** the user drags `172.30.0.12` to the left end of the row and releases
- **THEN** the VM tabs are `172.30.0.12`, `172.30.0.11`
- **AND** after a page reload they are still `172.30.0.12`, `172.30.0.11`

#### Scenario: Iframes survive a reorder
- **GIVEN** the user worked in the iframes of `172.30.0.11` and `172.30.0.12`, and `172.30.0.11` is current
- **WHEN** the user drags `172.30.0.11` to the right end of the row and releases
- **THEN** `172.30.0.11` is current, and neither iframe was reloaded

### Requirement: A drag does not select
A drag SHALL not select the dragged tab and SHALL not open its iframe. A press and release without a drag SHALL select the tab, as before. The tab SHALL not be selected on the press alone.

#### Scenario: Drag an inactive VM tab
- **GIVEN** `172.30.0.11` is the current VM tab
- **WHEN** the user drags `172.30.0.12` to the left end of the row and releases
- **THEN** `172.30.0.11` is still the current VM tab

#### Scenario: Drag an inactive organization tab
- **GIVEN** `One` is selected
- **WHEN** the user drags `Three` to the left end of the row and releases
- **THEN** `One` is still selected

#### Scenario: Click still selects
- **WHEN** the user clicks `172.30.0.12`
- **THEN** `172.30.0.12` is the current VM tab

### Requirement: Active tab keeps its colors on hover
The selected organization tab and the current VM tab SHALL keep their background and text colors while the pointer is over them. Other tabs SHALL keep their hover colors.

#### Scenario: Hover the current VM tab
- **GIVEN** `172.30.0.11` is the current VM tab
- **WHEN** the pointer moves over it
- **THEN** its background and text colors do not change

#### Scenario: Hover the selected organization tab
- **GIVEN** `One` is selected
- **WHEN** the pointer moves over it
- **THEN** its background and text colors do not change

### Requirement: Unchanged drags and reorder errors
A drag that ends with the tabs in their old order SHALL call nothing. When a reorder call fails, the page SHALL show the error message in the error dialog and SHALL put the tabs back in their old order.

#### Scenario: Drag back to the start
- **WHEN** the user drags `One` a few pixels to the right and releases it in its old place
- **THEN** the backend receives no reorder call

#### Scenario: Reorder fails
- **GIVEN** another browser created a VM in `One` that this page does not show yet
- **WHEN** the user drags a VM tab of `One` to another position, releases, and the backend answers with an error
- **THEN** the page shows the error dialog with the error message
- **AND** the VM tabs are back in their old order

### Requirement: Tabs follow reorder notifications
On `organizations_reordered` the page SHALL show the organization tabs in the order of `ids`. On `vms_reordered` the page SHALL show the VM tabs of that organization in the order of `ids`. The selected organization, the current VM tab of each organization and every iframe SHALL stay as they are.

#### Scenario: Reorder in another browser
- **GIVEN** the page is open in two browsers
- **WHEN** the user drags `Three` to the front in one browser
- **THEN** the other browser shows `Three`, `One`, `Two` without a reload

#### Scenario: VM reorder in another browser
- **GIVEN** the page is open in two browsers
- **WHEN** the user drags `172.30.0.12` to the front in one browser
- **THEN** the other browser shows `172.30.0.12`, `172.30.0.11` without a reload
