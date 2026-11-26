# Spec Delta

## MODIFIED Requirements

### Requirement: Organization table sync
On each start, the backend SHALL store every organization of `config.yaml` in the `organization` table with `name`, `title`, `order`, `type`, `template`, `dst` and `overlay`. `overlay` SHALL be the overlay of the file as JSON, or `NULL` when the file has none. A known name SHALL keep its `id` and its `order`. Its `title`, `type`, `template`, `dst` and `overlay` SHALL follow the file. A new name SHALL get an `order` after the highest `order` in the table, in file order. A row whose name is no longer in the file SHALL stay unchanged.

#### Scenario: New organization
- **GIVEN** the table has `truenas` with id 1 and order 0
- **WHEN** the backend starts with `personal` added to the file
- **THEN** the table has `truenas` with id 1 and `personal` with a new id, order 1, `type` `pet`, `template` `Ubuntu-CLI`, `dst` `/home/themylogin/Dev/%s` and `overlay` `NULL`

#### Scenario: First start
- **GIVEN** the table is empty
- **WHEN** the backend starts with the example file
- **THEN** `truenas` has order 0 and `personal` has order 1

#### Scenario: Title and order change
- **GIVEN** `truenas` has order 0 and `personal` has order 1
- **WHEN** the file renames `truenas` to `title: iX` and moves it to the second position
- **THEN** after the next start, `truenas` has title `iX` and order 0, and `personal` has order 1

#### Scenario: New organization after a reorder
- **GIVEN** the user moved `personal` before `truenas`, so `personal` has order 0 and `truenas` has order 1
- **WHEN** the backend starts with `lab` added to the top of the file
- **THEN** `personal` has order 0, `truenas` has order 1 and `lab` has order 2

#### Scenario: dst change
- **WHEN** the file changes the `dst` of `truenas` to `/home/themylogin/Dev/ix`
- **THEN** after the next start, `truenas` has `dst` `/home/themylogin/Dev/ix`

#### Scenario: template change
- **WHEN** the file changes the `template` of `truenas` to `TrueNAS-25.*`
- **THEN** after the next start, `truenas` has `template` `TrueNAS-25.*`

#### Scenario: Overlay added and removed
- **GIVEN** `truenas` has `overlay` `NULL`
- **WHEN** the file gives `truenas` the overlay of the example file and the backend starts
- **THEN** `truenas` has an `overlay` whose `individual.directories` is `[".idea"]`
- **WHEN** the file drops the `overlay` and the backend starts again
- **THEN** `truenas` has `overlay` `NULL`

#### Scenario: Organization removed from the file
- **GIVEN** the table has `personal`
- **WHEN** the backend starts with a file without `personal`
- **THEN** the `personal` row is unchanged

## ADDED Requirements

### Requirement: VM order
Each VM SHALL have an `order` within its organization. A new VM SHALL get an `order` after the highest `order` of its organization, or 0 when the organization has no VM. The dev seed SHALL give its VMs positions in the same way.

#### Scenario: New VM at the end
- **GIVEN** `truenas` has VMs with order 0 and 1
- **WHEN** the user creates the VM `box` in `truenas`
- **THEN** `box` has order 2

#### Scenario: First VM of an organization
- **GIVEN** `personal` has no VM
- **WHEN** the user creates the VM `box` in `personal`
- **THEN** `box` has order 0

#### Scenario: Existing VMs after the upgrade
- **GIVEN** a database without `vm.order` where `truenas` has VMs 1 and 3, and `personal` has VM 2
- **WHEN** the migrations run
- **THEN** VM 1 has order 0, VM 3 has order 1, and VM 2 has order 0
