# Spec Delta

## ADDED Requirements

### Requirement: Template line in the context menu
In the context menu of a VM tab of a `cattle` organization, a text line with the `template` of the VM SHALL follow the IP line, before the first item. When `template` is the empty string, the menu SHALL have no template line. The context menu of a VM tab of a `pet` organization SHALL have no template line.

#### Scenario: Cattle VM created from a template
- **GIVEN** the cattle VM `order-box` was created with template `Four` and has `ip` `172.30.0.13`
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with `172.30.0.13 (order-box)` and then the line `Four`
- **AND** the first menu item follows the line `Four`

#### Scenario: Cattle VM without a stored template
- **GIVEN** the cattle VM `172.30.0.11` has `template` `""`
- **WHEN** the user right-clicks its tab
- **THEN** the menu starts with the IP line and the first menu item follows it
- **AND** the menu has no text line between them

#### Scenario: Pet VM
- **GIVEN** `Two` is `pet` and its VM `172.30.0.13` has `template` `Two`
- **WHEN** the user right-clicks its tab
- **THEN** the menu does not contain the text `Two` before the first item
