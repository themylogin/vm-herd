## MODIFIED Requirements

### Requirement: Work directory of a deleted VM
After the unbind step, the delete of a VM in a `cattle` organization SHALL remove the work directory of the VM with all its content. A missing directory SHALL count as removed. A removal that fails otherwise SHALL stop the delete with the error, and the VM SHALL stay. The delete of a VM in a `pet` organization SHALL keep the work directory.

#### Scenario: Cattle directory removed
- **GIVEN** `workdir/truenas/box` holds files
- **WHEN** the user deletes the VM `box` of `truenas` and every step succeeds
- **THEN** `workdir/truenas/box` does not exist

#### Scenario: Files of the VM's root removed
- **GIVEN** `workdir/truenas/box/middleware` and its files belong to root with mode `0755`
- **WHEN** the user deletes the VM `box` of `truenas` and every step succeeds
- **THEN** `workdir/truenas/box` does not exist

#### Scenario: Directory already gone
- **GIVEN** `workdir/truenas/box` does not exist
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the delete succeeds

#### Scenario: Pet directory kept
- **GIVEN** `workdir/personal/workstation` holds files
- **WHEN** the user deletes the VM `workstation` of `personal`
- **THEN** `workdir/personal/workstation` and its files still exist

#### Scenario: Removal fails
- **GIVEN** a file in `workdir/truenas/box` cannot be removed by the backend user
- **WHEN** the user deletes the VM `box`
- **THEN** the caller gets an error that names the file
- **AND** the VM `box` exists
