# Spec Delta

## ADDED Requirements

### Requirement: Reconnect after a lost connection
When the WebSocket to `/rpc` closes, the page SHALL open a new one. It SHALL try again every 2 seconds until a connection succeeds. The page SHALL not reload itself. The selected organization, the current VM tabs and the codeg frames SHALL stay as they are.

#### Scenario: Notifications arrive after a reconnect
- **GIVEN** the page is open and its connection to `/rpc` dropped
- **WHEN** the backend accepts connections again, and an open codeg tab of the current VM changes to `in_progress`
- **THEN** the tab shows the busy spinner within 10 seconds
- **AND** the current iframe was not reloaded

### Requirement: Resync after a reconnect
After a new connection succeeds, the page SHALL load `list_organizations`, `list_vms` and `get_control` again and SHALL show their result.

#### Scenario: VM created while disconnected
- **GIVEN** the page is open and its connection to `/rpc` dropped
- **WHEN** another client creates a VM in the selected organization, and the page reconnects
- **THEN** the page shows the tab of the new VM without a page reload

### Requirement: Calls while disconnected
A call made while the page has no connection SHALL fail with the message `Not connected`. A call whose answer was pending when the connection closed SHALL fail with the message `Connection lost`. The page SHALL show these messages like every other call error.

#### Scenario: Action while disconnected
- **GIVEN** the page is open and its connection to `/rpc` dropped
- **WHEN** the user chooses "Mount" on a VM tab
- **THEN** a dialog titled `Error` shows `Not connected`
