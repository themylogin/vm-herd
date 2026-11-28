# Spec Delta

## ADDED Requirements

### Requirement: Control tab
The organization tab row SHALL start with a tab labelled "Control", before all organization tabs. A click on it SHALL select it in place of an organization. While it is selected, the page SHALL show no VM tabs, no "Add VM" button and no IP. The Control tab SHALL have no context menu and no drag. A drag of an organization tab SHALL not move it before the Control tab.

#### Scenario: First tab of the row
- **WHEN** the user opens the page
- **THEN** the organization tab row starts with `Control`

#### Scenario: Select the Control tab
- **GIVEN** `truenas` is selected
- **WHEN** the user clicks the Control tab
- **THEN** the Control tab is selected, and the page shows no VM tabs

#### Scenario: No context menu
- **WHEN** the user right-clicks the Control tab
- **THEN** no menu opens

#### Scenario: No drag
- **WHEN** the user drags the Control tab to the right end of the row and releases
- **THEN** the row still starts with `Control`

#### Scenario: Organization dragged to the left end
- **WHEN** the user drags the last organization tab to the left end of the row and releases
- **THEN** the row still starts with `Control`

### Requirement: Control selection is not stored
A click on the Control tab SHALL call no backend method. After a reload, the page SHALL select the organization with `"active": true`, as before.

#### Scenario: Reload after Control
- **GIVEN** the user clicked the `Personal` tab and then the Control tab
- **WHEN** the user reloads the page
- **THEN** `Personal` is selected

### Requirement: Control iframe
While the Control tab is selected, the page SHALL show `<url>/workspace` in an iframe, where `url` is the `url` of `get_control`. A switch to an organization and back SHALL not reload it.

#### Scenario: Open the control codeg
- **GIVEN** `CONTROL_CODEG_URL` is `http://192.168.0.3:3082`
- **WHEN** the user clicks the Control tab
- **THEN** the page shows an iframe with `http://192.168.0.3:3082/workspace`

#### Scenario: Iframe keeps its state
- **GIVEN** the user worked in the control codeg iframe
- **WHEN** the user selects `personal` and then clicks the Control tab again
- **THEN** the page shows the same iframe, and it was not reloaded

### Requirement: Control indicator
The Control tab SHALL show a steering wheel icon, then the status icon, then the "Control" label. The status icon SHALL be a spinner while the control codeg is busy and a green checkmark while it is not busy. The indicator SHALL follow `control_updated` notifications without a page reload. The organization indicators SHALL not depend on the control codeg.

#### Scenario: Control codeg becomes busy
- **GIVEN** the Control tab shows a green checkmark
- **WHEN** the page receives `control_updated` with `"busy": true`
- **THEN** the Control tab shows a spinner
- **AND** the organization tabs keep their indicators

#### Scenario: Control codeg becomes idle
- **GIVEN** the Control tab shows a spinner
- **WHEN** the page receives `control_updated` with `"busy": false`
- **THEN** the Control tab shows a green checkmark
