# Spec Delta

## MODIFIED Requirements

### Requirement: Templates of an organization
The templates of an organization SHALL be the daemon templates whose name matches the organization `template` glob, in daemon order. Each template SHALL carry `workdir`, the mount point of the work directory on the VM, and the `cpus`, `memory`, `disks` and `disk_size` of its `vm` block. A template without `workdir`, or whose `vm` block lacks one of `os_type`, `cpus`, `memory`, `disks`, `disk_size`, `bridge_adapter` or `efi`, SHALL fail the listing with an error that names the template.

#### Scenario: Glob match
- **GIVEN** the daemon lists `TrueNAS-25.04`, `TrueNAS-25.10` and `Ubuntu-CLI`
- **AND** `truenas` has `template: "TrueNAS-*"`
- **WHEN** the backend lists the templates of `truenas`
- **THEN** the result is `TrueNAS-25.04` and `TrueNAS-25.10`, in this order

#### Scenario: Template defaults
- **GIVEN** the template `TrueNAS-25.10` has `workdir: /root/work` and `vm: {os_type: Debian_64, cpus: 4, memory: 6144, disks: 6, disk_size: 16, bridge_adapter: enp3s0, efi: true}`
- **WHEN** the backend lists the templates of `truenas`
- **THEN** the item of `TrueNAS-25.10` has `cpus` 4, `memory` 6144, `disks` 6 and `disk_size` 16

#### Scenario: No match
- **GIVEN** the daemon lists only `Ubuntu-CLI`
- **WHEN** the backend lists the templates of `truenas`
- **THEN** the result is empty

#### Scenario: Incomplete template
- **GIVEN** the template `TrueNAS-25.10` has no `memory`
- **WHEN** the backend lists the templates of `truenas`
- **THEN** the listing fails with an error that contains `TrueNAS-25.10`

#### Scenario: Template without workdir
- **GIVEN** the template `TrueNAS-25.10` has no `workdir`
- **WHEN** the backend lists the templates of `truenas`
- **THEN** the listing fails with an error that contains `TrueNAS-25.10` and `workdir`

## ADDED Requirements

### Requirement: Work directory mount point of a VM
A new VM SHALL store the `workdir` of its template as its own `workdir`. The value SHALL not change when the template changes later.

#### Scenario: Creation copies the mount point
- **GIVEN** the template `TrueNAS-25.10` has `workdir: /root/work`
- **WHEN** the user creates `box` in `truenas` with template `TrueNAS-25.10`
- **THEN** the row of `box` has `workdir` `/root/work`

#### Scenario: Template changes afterwards
- **GIVEN** `box` has `workdir` `/root/work` and the daemon template now has `workdir: /srv/work`
- **WHEN** the backend reads the row of `box`
- **THEN** its `workdir` is still `/root/work`
