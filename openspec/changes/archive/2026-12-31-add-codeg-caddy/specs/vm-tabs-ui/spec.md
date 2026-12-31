# Spec Delta

## MODIFIED Requirements

### Requirement: Current tab
Each organization SHALL have exactly one current VM tab, if it has VMs. On the first visit to an organization, its VM with the `active_vm_id` of `list_organizations` SHALL be current, or its first VM tab when it has no such VM. A click on a VM tab SHALL make it current. A return to an organization SHALL show its last current VM tab. The current tab SHALL show `http://<ip>:3081/workspace` of its VM in an iframe. A VM without `ip` SHALL show no iframe.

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
- **AND** the current tab shows the iframe of `http://172.30.0.13:3081/workspace`

### Requirement: Reload after codeg returns
When the page receives `codeg_reachable` for a VM, it SHALL reload the iframe of that VM, whether its tab is current or hidden. A VM with no iframe on the page SHALL get none from the notification. Other iframes SHALL stay as they are.

#### Scenario: Current frame reloads
- **GIVEN** the tab of `boot-box` is current and its iframe shows `http://172.30.0.13:3081/workspace`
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
