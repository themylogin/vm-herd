# Spec Delta

## MODIFIED Requirements

### Requirement: Current tab
Each organization SHALL have exactly one current VM tab, if it has VMs. On the first visit to an organization, its VM with the `active_vm_id` of `list_organizations` SHALL be current, or its first VM tab when it has no such VM. A click on a VM tab SHALL make it current. A return to an organization SHALL show its last current VM tab. The current tab SHALL show `http://<ip>:3080/workspace` of its VM in an iframe. A VM without `ip` SHALL show no iframe.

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

#### Scenario: Reload keeps the current VM
- **GIVEN** the user clicked the second VM tab of `truenas`
- **WHEN** the user reloads the page
- **THEN** the second VM tab of `truenas` is current, and the page shows its iframe

#### Scenario: Stored VM in another organization
- **GIVEN** the user clicked the second VM tab of `personal` and then the `TrueNAS` tab
- **WHEN** the user reloads the page and clicks the `Personal` tab
- **THEN** the second VM tab of `personal` is current

#### Scenario: Stored VM deleted
- **GIVEN** the user clicked the second VM tab of `truenas` and then deleted that VM
- **WHEN** the user reloads the page
- **THEN** the first VM tab of `truenas` is current

### Requirement: Organization selector
Above the VM tabs, the page SHALL show one tab per organization in `list_organizations` order. Each label SHALL be the organization title. On load the organization with `"active": true` SHALL be selected, or the first organization when none is active. A click on an organization tab SHALL select it.

#### Scenario: Select an organization
- **GIVEN** `truenas` is selected and has VM `192.168.0.254`
- **AND** `personal` has VM `192.168.0.198`
- **WHEN** the user clicks the `Personal` tab
- **THEN** the VM tabs show only `192.168.0.198`

#### Scenario: Organization without VMs
- **WHEN** the user selects an organization that has no VMs
- **THEN** the page shows no VM tabs and no iframe

#### Scenario: Reload keeps the organization
- **GIVEN** the user clicked the `Personal` tab
- **WHEN** the user reloads the page
- **THEN** `Personal` is selected

#### Scenario: Nothing stored
- **GIVEN** no organization is active
- **WHEN** the user opens the page
- **THEN** the first organization is selected, and its first VM tab is current

## ADDED Requirements

### Requirement: Selection is stored
A click that selects an organization tab SHALL call `activate_organization` for it. A click that makes a VM tab current, and a new VM tab that becomes current after "Create", SHALL call `activate_vm` for that VM. A drag SHALL call neither. An open page SHALL not change its selection when another page stores one. On an error the page SHALL show the error dialog.

#### Scenario: Clicks store the selection
- **WHEN** the user clicks the `Personal` tab and then its second VM tab
- **THEN** the backend receives `activate_organization` for `personal` and then `activate_vm` for that VM

#### Scenario: Drag stores nothing
- **WHEN** the user drags an inactive VM tab to another position and releases
- **THEN** the backend receives no `activate_vm`

#### Scenario: Other open page
- **GIVEN** the page is open in two browsers, and both show `truenas`
- **WHEN** the user clicks the `Personal` tab in one browser
- **THEN** the other browser still shows `truenas`
- **AND** after a reload the other browser shows `Personal`
