# Spec Delta

## ADDED Requirements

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
- **AND** the current tab shows the iframe of `http://172.30.0.13:3080/workspace`
