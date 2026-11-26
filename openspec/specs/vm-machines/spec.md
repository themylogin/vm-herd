# vm-machines Specification

## Purpose

Defines how vm-herd creates, starts and stops the virtual machine behind a VM through vm-herd-vm, and how it knows whether a VM runs.

## Requirements

### Requirement: vm-herd-vm address
`VM_HERD_VM_URL` in `.env` SHALL be required. It is the base URL of the vm-herd-vm daemon. The backend SHALL send every vm-herd-vm call as a JSON-RPC 2.0 request to `POST <VM_HERD_VM_URL>/api`.

#### Scenario: VM_HERD_VM_URL missing
- **WHEN** `.env` has no `VM_HERD_VM_URL` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `VM_HERD_VM_URL`

#### Scenario: Request path
- **GIVEN** `VM_HERD_VM_URL` is `http://host.docker.internal:8743`
- **WHEN** the backend calls a vm-herd-vm method
- **THEN** it sends `POST http://host.docker.internal:8743/api` with a JSON-RPC 2.0 body

### Requirement: Machine name
The daemon machine of a VM SHALL be named `<organization name>-<VM name>`. The backend SHALL use this name in every `create_vm`, `start_vm`, `stop_vm`, `destroy_vm` and `vm_ip` call, and SHALL match `list_vms` items of the daemon by this name.

#### Scenario: Name of a new machine
- **WHEN** the user creates the VM `suspicious-cartwright` in the organization `truenas`
- **THEN** the backend sends `create_vm` with `"name": "truenas-suspicious-cartwright"`

#### Scenario: Same VM name in two organizations
- **GIVEN** `truenas` and `other` both have the VM `box`
- **THEN** their machines are `truenas-box` and `other-box`

#### Scenario: Name of a destroyed machine
- **WHEN** the user deletes the VM `box` of `truenas`
- **THEN** the backend sends `destroy_vm` with `"name": "truenas-box"`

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

### Requirement: Machine creation
After the row and the work directory of a new VM exist, the backend SHALL call `create_vm` at the daemon with the machine name, the chosen template, `cpus`, `memory`, `disks` and `disk_size` from the request, and `os_type`, `bridge_adapter` and `efi` from the template. A template that is not a template of the organization SHALL fail the creation before any row exists.

#### Scenario: Daemon call
- **GIVEN** `truenas` has `template: "TrueNAS-*"` and the daemon lists `TrueNAS-25.10` with the defaults above
- **WHEN** the user creates `suspicious-cartwright` in `truenas` with template `TrueNAS-25.10`, 2 CPUs, 4096 MB, 3 disks of 32 GB
- **THEN** the backend sends `create_vm` with params `{"name": "truenas-suspicious-cartwright", "template": "TrueNAS-25.10", "os_type": "Debian_64", "cpus": 2, "memory": 4096, "disks": 3, "disk_size": 32, "bridge_adapter": "enp3s0", "efi": true}`

#### Scenario: Template of another organization
- **GIVEN** the daemon lists `Ubuntu-CLI` and `truenas` has `template: "TrueNAS-*"`
- **WHEN** the user creates a VM in `truenas` with template `Ubuntu-CLI`
- **THEN** the creation fails with an error that contains `Ubuntu-CLI`
- **AND** the `vm` table has no new row and no directory was created

### Requirement: Failed machine creation leaves nothing
When the daemon answers `create_vm` with an error or does not answer, the backend SHALL delete the new row and its work directory and SHALL report the daemon's message to the caller. When the creation sent `bind`, the backend SHALL first call `unbind` for the work directory. When that `unbind` fails, the backend SHALL keep the work directory and still report the `create_vm` message. No client SHALL learn about the VM.

#### Scenario: Daemon rejects the name
- **GIVEN** the daemon answers `create_vm` with error `-32602` and message `name: taken`
- **WHEN** the user creates `suspicious-cartwright` in `truenas`
- **THEN** the caller gets an error with message `name: taken`
- **AND** the `vm` table has no row `suspicious-cartwright` in `truenas`
- **AND** `workdir/truenas/suspicious-cartwright` does not exist

#### Scenario: Daemon down
- **GIVEN** nothing listens on `VM_HERD_VM_URL`
- **WHEN** the user creates a VM
- **THEN** the caller gets an error that names the connection failure
- **AND** the `vm` table has no new row

#### Scenario: Bound work directory
- **GIVEN** `DATA_DIR` is `/srv/vm-herd`, `truenas` has `overlay` with `shared`, and the daemon answers `create_vm` with error `-32602` and message `name: taken`
- **WHEN** the user creates `suspicious-cartwright` in `truenas`
- **THEN** the backend sends `unbind` with params `{"dst": "/srv/vm-herd/workdir/truenas/suspicious-cartwright"}`
- **AND** then `workdir/truenas/suspicious-cartwright` does not exist
- **AND** the caller gets an error with message `name: taken`

#### Scenario: Unbind fails after a failed creation
- **GIVEN** `truenas` has `overlay` with `shared`, the daemon answers `create_vm` with error message `name: taken`, and vm-herd-fs answers `unbind` with an error
- **WHEN** the user creates `suspicious-cartwright` in `truenas`
- **THEN** the caller gets an error with message `name: taken`
- **AND** the `vm` table has no row `suspicious-cartwright` in `truenas`
- **AND** `workdir/truenas/suspicious-cartwright` still exists

### Requirement: Start
On request, the backend SHALL call `start_vm` at the daemon with the machine name of the VM. When the daemon answers `null`, the VM SHALL be running at once. When the daemon answers an error or does not answer, the backend SHALL report the daemon's message and the VM SHALL stay not running.

#### Scenario: Start
- **GIVEN** the VM `suspicious-cartwright` of `truenas` is not running
- **WHEN** the user starts it and the daemon answers `null`
- **THEN** the backend sent `start_vm` with params `{"name": "truenas-suspicious-cartwright"}`
- **AND** the VM is running

#### Scenario: Machine unknown to the daemon
- **GIVEN** the daemon answers `start_vm` with error `-32602` and message `name: unknown machine 'truenas-192.168.0.254'`
- **WHEN** the user starts the VM `192.168.0.254`
- **THEN** the caller gets an error with message `name: unknown machine 'truenas-192.168.0.254'`
- **AND** the VM is not running

### Requirement: Stop
On request, the backend SHALL call `stop_vm` at the daemon with the machine name of the VM. When the daemon answers `null`, the VM SHALL be not running and not busy at once. When the daemon answers an error or does not answer, the backend SHALL report the daemon's message and the VM SHALL stay running.

#### Scenario: Stop
- **GIVEN** the VM `suspicious-cartwright` of `truenas` is running and busy
- **WHEN** the user stops it and the daemon answers `null`
- **THEN** the backend sent `stop_vm` with params `{"name": "truenas-suspicious-cartwright"}`
- **AND** the VM is not running and not busy

#### Scenario: Daemon fails
- **GIVEN** the VM is running and the daemon answers `stop_vm` with error `-32000` and message `VBoxManage: error`
- **WHEN** the user stops it
- **THEN** the caller gets an error with message `VBoxManage: error`
- **AND** the VM is running

### Requirement: Running state from the daemon
On start and on refresh, the backend SHALL call `list_vms` at the daemon. A VM SHALL be running when the item with its machine name has `state` `running`. A VM with an item in another state, or with no item, SHALL be not running. When the call fails on start, the backend SHALL log a warning, start, and treat every VM as not running. When the call fails on refresh, the backend SHALL report the daemon's message and keep the states.

#### Scenario: Load on start
- **GIVEN** `truenas` has the VMs `a` and `b`, and `list_vms` returns `truenas-a` with state `running` and `truenas-b` with state `poweroff`
- **WHEN** the backend starts
- **THEN** `a` is running and `b` is not running

#### Scenario: No item
- **GIVEN** `list_vms` returns no item named `truenas-192.168.0.254`
- **WHEN** the backend starts
- **THEN** the VM `192.168.0.254` is not running

#### Scenario: Daemon down on start
- **GIVEN** nothing listens on `VM_HERD_VM_URL`
- **WHEN** the backend starts
- **THEN** the backend serves requests
- **AND** the log has a warning that names vm-herd-vm
- **AND** no VM is running

#### Scenario: Refresh picks up a change
- **GIVEN** the VM `a` is running and the daemon now lists `truenas-a` with state `poweroff`
- **WHEN** the user refreshes
- **THEN** `a` is not running and not busy

#### Scenario: Refresh fails
- **GIVEN** the VM `a` is running and nothing listens on `VM_HERD_VM_URL`
- **WHEN** the user refreshes
- **THEN** the caller gets an error that names the connection failure
- **AND** `a` is still running

### Requirement: IP resolution after Start
After a successful Start, the backend SHALL call `vm_ip` at the daemon with the machine name about every 5 seconds until the daemon answers an address. It SHALL then store the address as the `ip` of the VM. A failed call SHALL log a warning and SHALL not end the resolution.

#### Scenario: Address arrives
- **GIVEN** the user started the VM `box` of `truenas` and it has no `ip`
- **WHEN** the daemon answers `vm_ip` for `truenas-box` with `192.168.0.42`
- **THEN** the VM has `ip` `192.168.0.42` within 10 seconds

#### Scenario: No lease yet
- **GIVEN** the user started the VM `box` and the daemon answers `vm_ip` with `null`
- **WHEN** a resolution cycle runs
- **THEN** the `ip` of the VM is unchanged
- **AND** the backend asks again in the next cycle

#### Scenario: Known IP is checked again
- **GIVEN** the VM `box` has `ip` `192.168.0.42` and the user starts it
- **WHEN** the daemon answers `vm_ip` with `192.168.0.43`
- **THEN** the VM has `ip` `192.168.0.43`

#### Scenario: Daemon fails
- **GIVEN** the user started the VM `box` and the daemon answers `vm_ip` with error `-32000` and message `ssh: connect to host 192.168.0.1 port 22: Connection refused`
- **WHEN** a resolution cycle runs
- **THEN** the log has a warning that names vm-herd-vm and the machine
- **AND** the backend asks again in the next cycle

### Requirement: IP resolution ends with the VM
The backend SHALL stop the resolution of a VM when the VM stops: after `stop_vm`, when a refresh finds its machine not running, or when the user deletes the VM. The backend SHALL not resolve a VM that it did not start.

#### Scenario: Stopped while resolving
- **GIVEN** the resolution of the VM `box` runs
- **WHEN** the user stops `box`
- **THEN** the backend sends no further `vm_ip` for `truenas-box`

#### Scenario: Refresh finds it stopped
- **GIVEN** the resolution of the VM `box` runs and the daemon lists `truenas-box` with state `poweroff`
- **WHEN** the user refreshes
- **THEN** the backend sends no further `vm_ip` for `truenas-box`

#### Scenario: Deleted while resolving
- **GIVEN** the resolution of the VM `box` runs
- **WHEN** the user deletes `box` and every step succeeds
- **THEN** the backend sends no further `vm_ip` for `truenas-box`

#### Scenario: Running on backend start
- **GIVEN** the VM `box` has no `ip` and the daemon lists `truenas-box` with state `running`
- **WHEN** the backend starts
- **THEN** the backend sends no `vm_ip` for `truenas-box`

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

### Requirement: Start after creation
After the machine of a new VM exists and the pet mount, if any, succeeded, the backend SHALL call `start_vm` at the daemon with the machine name. When the daemon answers `null`, the VM SHALL be running and its IP resolution SHALL begin. When the daemon answers an error or does not answer, the backend SHALL report the daemon's message, the VM SHALL stay, and the VM SHALL be not running.

#### Scenario: New VM boots
- **GIVEN** the daemon answers `create_vm` with `{"name": "truenas-suspicious-cartwright", "state": "poweroff", "mac": "08:00:27:5e:1a:9f"}`
- **WHEN** the user creates `suspicious-cartwright` in `truenas` and the daemon answers `start_vm` with `null`
- **THEN** the backend sent `start_vm` with params `{"name": "truenas-suspicious-cartwright"}` after `create_vm`
- **AND** the VM is running and its IP resolution runs

#### Scenario: Start fails
- **GIVEN** the daemon creates the machine and answers `start_vm` with error `-32000` and message `VBoxManage: error`
- **WHEN** the user creates `suspicious-cartwright` in `truenas`
- **THEN** the caller gets an error with message `VBoxManage: error`
- **AND** the VM `suspicious-cartwright` exists and is not running

#### Scenario: Pet mount fails before the start
- **GIVEN** `personal` is a `pet` organization and vm-herd-fs answers `mount` with an error
- **WHEN** the user creates `workstation` in `personal`
- **THEN** the backend sends no `start_vm`
- **AND** the VM exists and is not running

### Requirement: Machine destruction
When the user deletes a VM, the backend SHALL call `destroy_vm` at the daemon with the machine name before any other delete step. The daemon powers the machine off, so the backend SHALL send no separate `stop_vm`. An answer `null`, or error `-32602` (no such machine), SHALL count as done. Another error, or no answer, SHALL stop the delete with the daemon's message, and the VM SHALL stay.

#### Scenario: Running machine
- **GIVEN** the VM `box` of `truenas` is running
- **WHEN** the user deletes `box` and the daemon answers `destroy_vm` with `null`
- **THEN** the backend sent `destroy_vm` with params `{"name": "truenas-box"}` and no `stop_vm`

#### Scenario: Machine already gone
- **GIVEN** the daemon answers `destroy_vm` with error `-32602` and message `No VM named 'truenas-box'`
- **WHEN** the user deletes `box`
- **THEN** the delete goes on with the next step

#### Scenario: Daemon fails
- **GIVEN** the daemon answers `destroy_vm` with error `-32000` and message `VBoxManage: error`
- **WHEN** the user deletes `box`
- **THEN** the caller gets an error with message `VBoxManage: error`
- **AND** the VM `box` exists
- **AND** the backend sent no request to vm-herd-fs and removed no directory

#### Scenario: Daemon down
- **GIVEN** nothing listens on `VM_HERD_VM_URL`
- **WHEN** the user deletes `box`
- **THEN** the caller gets an error that names the connection failure
- **AND** the VM `box` exists

### Requirement: Delete ends the states of the VM
A deleted VM SHALL be not running, not busy and not mounted, and the backend SHALL not poll codeg on it.

#### Scenario: Busy VM deleted
- **GIVEN** the VM `box` is running and busy
- **WHEN** the user deletes `box` and every step succeeds
- **THEN** no later `list_vms` has `box`
- **AND** the backend sends no further codeg request to the `ip` of `box`
