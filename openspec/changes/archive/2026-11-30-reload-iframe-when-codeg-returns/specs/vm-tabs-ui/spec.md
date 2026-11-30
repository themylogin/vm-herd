# Spec Delta

## ADDED Requirements

### Requirement: Reload after codeg returns
When the page receives `codeg_reachable` for a VM, it SHALL reload the iframe of that VM, whether its tab is current or hidden. A VM with no iframe on the page SHALL get none from the notification. Other iframes SHALL stay as they are.

#### Scenario: Current frame reloads
- **GIVEN** the tab of `boot-box` is current and its iframe shows `http://172.30.0.13:3080/workspace`
- **WHEN** the codeg of `boot-box` becomes unreachable and then reachable again
- **THEN** the iframe of `boot-box` loads its page again, once

#### Scenario: Hidden frame reloads
- **GIVEN** the user visited the tab of `boot-box` and then made another VM tab current
- **WHEN** the codeg of `boot-box` becomes unreachable and then reachable again
- **THEN** the iframe of `boot-box` loads its page again, once
- **AND** the current iframe was not reloaded

#### Scenario: Never visited tab
- **GIVEN** the user never clicked the tab of `boot-box`
- **WHEN** the codeg of `boot-box` becomes unreachable and then reachable again
- **THEN** the page loads no iframe
- **AND** a later click on the tab loads its iframe once

## REMOVED Requirements

### Requirement: Reload after the first provision
**Reason**: The first provision run installs and starts codeg on the VM. The poller sees the VM unreachable before that and reachable after it, so "Reload after codeg returns" reloads the frame. A second mechanism for the same event is not needed.
**Migration**: None. The page reloads the frame on `codeg_reachable` instead.
