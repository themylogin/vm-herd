# Spec Delta

## ADDED Requirements

### Requirement: Machine name in the IP line
In the context menu of a VM tab of a `cattle` organization, the IP line SHALL end with the VM `name` in parentheses after the IP text. A VM tab of a `pet` organization SHALL show the IP text alone.

#### Scenario: Cattle VM with an IP
- **GIVEN** the cattle VM `order-box` has `ip` `172.30.0.13` and `ip_pending` `false`
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with `172.30.0.13 (order-box)`

#### Scenario: Cattle VM without an IP
- **GIVEN** the stopped cattle VM `ip-box` has `ip` `null`
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with `Unknown IP (ip-box)`

#### Scenario: Renamed cattle VM
- **GIVEN** the cattle VM `order-box` has `ip` `172.30.0.13` and the user renamed its tab to `build box`
- **WHEN** the user right-clicks the tab `build box`
- **THEN** the menu starts with `172.30.0.13 (order-box)`

#### Scenario: Pet VM
- **GIVEN** `Two` is `pet` and its VM `172.30.0.13` has `ip` `172.30.0.13`
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with `172.30.0.13` and no parentheses

## MODIFIED Requirements

### Requirement: Rename by right-click
A right-click on a tab of a `cattle` organization SHALL open a context menu with the item "Rename". Choosing "Rename" SHALL replace the label with a text field that holds the title. Enter or a focus loss SHALL save the text through `rename_vm`. The context menu of a tab of a `pet` organization SHALL have no "Rename" item.

#### Scenario: Rename
- **WHEN** the user right-clicks a tab, chooses "Rename", types `build box` and presses Enter
- **THEN** the tab label is `build box`
- **AND** after a page reload the label is still `build box`

#### Scenario: Rename in another browser
- **GIVEN** the page is open in two browsers
- **WHEN** the user renames a tab in one browser
- **THEN** the other browser shows the new label without a reload

#### Scenario: Pet tab has no Rename
- **GIVEN** `Two` is `pet`
- **WHEN** the user right-clicks a VM tab of `Two`
- **THEN** the menu has no "Rename"

### Requirement: Rename by double-click
A double-click on a VM tab of a `cattle` organization SHALL replace the label with the same text field as "Rename" in the context menu. A double-click on a VM tab of a `pet` organization SHALL change nothing.

#### Scenario: Double-click
- **WHEN** the user double-clicks a tab, types `build box` and presses Enter
- **THEN** the tab label is `build box`
- **AND** after a page reload the label is still `build box`

#### Scenario: Double-click on a pet tab
- **GIVEN** `Two` is `pet`
- **WHEN** the user double-clicks a VM tab of `Two`
- **THEN** the page shows no text field
- **AND** the tab label stays as it is

### Requirement: Mount by right-click
A right-click on a VM tab of a `cattle` organization SHALL open a context menu with the items "Rename" and "Mount". In the menu of a mounted VM, a green item "Mounted" SHALL stand in place of "Mount", and a click on it SHALL call nothing. "Mount" SHALL call `mount_vm` for that VM. On an error the page SHALL show the error dialog. A VM tab of a `pet` organization SHALL have no "Mount" item.

#### Scenario: Mount
- **GIVEN** `One` is `cattle`
- **WHEN** the user right-clicks the tab `172.30.0.11` and chooses "Mount"
- **THEN** the backend receives `mount_vm` for that VM

#### Scenario: Pet menu
- **GIVEN** `Two` is `pet`
- **WHEN** the user right-clicks a VM tab of `Two`
- **THEN** the menu has no "Rename" and no "Mount"

#### Scenario: Mounted VM menu
- **GIVEN** the tab `172.30.0.11` shows the storage icon
- **WHEN** the user right-clicks it
- **THEN** the menu starts its items with a green `Mounted` item and has no `Mount` item
- **AND** a click on `Mounted` sends no `mount_vm`

#### Scenario: Mount fails
- **GIVEN** the daemon rejects the mount with the message `foreign mount at /dev/one`
- **WHEN** the user chooses "Mount"
- **THEN** the error dialog shows `foreign mount at /dev/one`

### Requirement: Menu order
After the IP line, the items of the context menu SHALL follow this order: "Mount" or "Mounted", "Start" or "Stop", the provision item, "Rename", "Delete". An item that the VM does not have SHALL leave no gap.

#### Scenario: Cattle VM with a provision
- **GIVEN** the cattle VM `ip-box` runs, is not mounted and has `provision` `"done"`
- **WHEN** the user right-clicks its tab
- **THEN** the menu items are `Mount`, `Stop`, `Provisioned`, `Rename`, `Delete`

#### Scenario: Pet VM
- **GIVEN** the pet VM `172.30.0.13` runs and has `provision` `null`
- **WHEN** the user right-clicks its tab
- **THEN** the menu items are `Stop`, `Delete`
