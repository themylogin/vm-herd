# ubuntu-template-build Specification

## Purpose

Defines the command that builds a vm-herd-vm template from the Ubuntu 26.04 server ISO: the ISO cache, the unattended install, the provision run with `contrib/ubuntu/playbook.yml`, and the creation of the template.

## Requirements

### Requirement: Command
`python -m vm_herd.contrib.create_ubuntu_template <name>` SHALL build the vm-herd-vm template `<name>` in the backend container. The command SHALL take exactly one argument. Its first step SHALL list the templates of vm-herd-vm, and an existing template of that name SHALL end the command before any other work. It SHALL print each step to stdout as it starts it. A failed step SHALL end the command with exit code 1 and a message that names the cause.

#### Scenario: Run through Compose
- **WHEN** the user runs `docker compose run --rm backend python -m vm_herd.contrib.create_ubuntu_template Ubuntu-CLI`
- **THEN** the command builds the template `Ubuntu-CLI` and exits with code 0

#### Scenario: No argument
- **WHEN** the user runs the command without an argument
- **THEN** it exits with code 2 and a usage line that names `name`

#### Scenario: Template exists
- **GIVEN** `list_templates` of vm-herd-vm holds `Ubuntu-CLI`
- **WHEN** the user runs the command for `Ubuntu-CLI`
- **THEN** it exits with code 1 and prints `Template 'Ubuntu-CLI' exists`
- **AND** it sends no other call to vm-herd-vm, downloads nothing and writes nothing under `DATA_DIR/cache`

#### Scenario: Daemon error
- **GIVEN** vm-herd-vm answers `start_vm` with the error `VBoxManage: error: The machine is locked`
- **WHEN** the command reaches that step
- **THEN** it exits with code 1 and prints `VBoxManage: error: The machine is locked`

### Requirement: ISO cache
The command SHALL use `DATA_DIR/cache/ubuntu-26.04.1-live-server-amd64.iso`. When the file is missing, the command SHALL download `https://releases.ubuntu.com/26.04/ubuntu-26.04.1-live-server-amd64.iso` into `DATA_DIR/cache` and create the directory when needed. Before use, the SHA-256 of the file SHALL equal `cc8a95cde20f6ced61a322420de00f10cc3c90ced545daa46cb9c1a117f1d927`. A file with another digest SHALL fail the command with a message that names the file.

#### Scenario: First run downloads
- **GIVEN** `DATA_DIR/cache` does not exist
- **WHEN** the command runs
- **THEN** it creates `DATA_DIR/cache`, downloads the ISO to `DATA_DIR/cache/ubuntu-26.04.1-live-server-amd64.iso` and goes on

#### Scenario: Cached file
- **GIVEN** `DATA_DIR/cache/ubuntu-26.04.1-live-server-amd64.iso` exists with the digest above
- **WHEN** the command runs
- **THEN** it sends no download request and uses the file

#### Scenario: Broken download
- **GIVEN** the download stops after 100 MB
- **WHEN** the command checks the digest
- **THEN** it exits with code 1, the message contains `ubuntu-26.04.1-live-server-amd64.iso`, and no file with that name stays in `DATA_DIR/cache`

#### Scenario: Wrong cached file
- **GIVEN** `DATA_DIR/cache/ubuntu-26.04.1-live-server-amd64.iso` holds other bytes
- **WHEN** the command runs
- **THEN** it exits with code 1 and the message contains `ubuntu-26.04.1-live-server-amd64.iso`

### Requirement: Remastered ISO
The command SHALL use `DATA_DIR/cache/ubuntu-26.04.1-live-server-amd64-remaster-v1.iso`. When the file is missing, the command SHALL write it: the cached ISO plus `/autoinstall.yaml`, and `/boot/grub/grub.cfg` with `autoinstall` on each `linux` line and `set timeout=1`. The ISO SHALL boot on BIOS and on EFI as the cached ISO does. `v1` names the recipe; a change to the autoinstall text or the GRUB edit SHALL change it.

#### Scenario: ISO content
- **WHEN** the command has written `DATA_DIR/cache/ubuntu-26.04.1-live-server-amd64-remaster-v1.iso`
- **THEN** `xorriso -indev <file> -osirrox on -extract /autoinstall.yaml -` prints the autoinstall file
- **AND** every `linux` line of `/boot/grub/grub.cfg` in it contains ` autoinstall `
- **AND** `/boot/grub/grub.cfg` contains `set timeout=1`

#### Scenario: Reused
- **GIVEN** `DATA_DIR/cache/ubuntu-26.04.1-live-server-amd64-remaster-v1.iso` exists
- **WHEN** the command runs
- **THEN** it runs no `xorriso` and uses the file

#### Scenario: Interrupted write
- **GIVEN** `xorriso` fails or is killed while it writes
- **WHEN** the command runs again
- **THEN** no `ubuntu-26.04.1-live-server-amd64-remaster-v1.iso` exists before the new write, and the command writes it again

#### Scenario: Key changed
- **GIVEN** the remaster file exists and the user changed `SSH_PUB_KEY`
- **WHEN** the user deletes the remaster file and runs the command
- **THEN** the command writes a new remaster file with the new key

### Requirement: Autoinstall content
The `autoinstall.yaml` SHALL install the `ubuntu-server-minimal` source with the `direct` storage layout on the first disk, install the SSH server, give `root` the public key at `SSH_PUB_KEY_PATH` as its only login, set the hostname to `ubuntu`, and power the machine off at the end instead of a reboot.

#### Scenario: Generated file
- **GIVEN** `/ssh/id_rsa.pub` holds `ssh-rsa AAAAB3Nza... themylogin@workstation`
- **WHEN** the command generates `autoinstall.yaml`
- **THEN** it holds `source: {id: ubuntu-server-minimal}`, `storage: {layout: {name: direct}}`, `ssh: {install-server: true}`, `shutdown: poweroff`
- **AND** its `user-data` holds `hostname: ubuntu`, `disable_root: false` and the user `root` with `ssh_authorized_keys: ["ssh-rsa AAAAB3Nza... themylogin@workstation"]`

#### Scenario: Installed system
- **WHEN** the install of the ISO ends
- **THEN** the machine is powered off
- **AND** after the next boot, `ssh -i SSH_KEY root@<ip> hostname` prints `ubuntu` with no password prompt

### Requirement: Build machine
The command SHALL build in the machine `template-build-<name>`. It SHALL first destroy a machine of that name when `list_vms` lists one, as a failed run leaves it. Then it SHALL create the machine from the `vm` block of `contrib/ubuntu/template.yaml` with no template and the remastered ISO, start it, and wait until its state is `poweroff`. Then it SHALL eject the ISO, start the machine again, wait for its IP, and wait until port 22 of that IP accepts a connection.

#### Scenario: Creation call
- **GIVEN** `contrib/ubuntu/template.yaml` has `vm: {os_type: Debian_64, cpus: 4, memory: 6144, disks: 1, disk_size: 100, bridge_adapter: enp3s0.30, efi: false}`
- **AND** `.env` has `DATA_DIR=/home/themylogin/Dev/.vm-herd/vm-herd`
- **AND** `list_vms` lists `template-build-Ubuntu-CLI` from a failed run
- **WHEN** the command creates the machine for `Ubuntu-CLI`
- **THEN** it sends `destroy_vm` with `{"name": "template-build-Ubuntu-CLI"}`
- **AND** then `create_vm` with `{"name": "template-build-Ubuntu-CLI", "template": null, "os_type": "Debian_64", "cpus": 4, "memory": 6144, "disks": 1, "disk_size": 100, "bridge_adapter": "enp3s0.30", "efi": false, "iso": "/home/themylogin/Dev/.vm-herd/vm-herd/cache/ubuntu-26.04.1-live-server-amd64-remaster-v1.iso"}`
- **AND** then `start_vm` with `{"name": "template-build-Ubuntu-CLI"}`

#### Scenario: No leftover machine
- **GIVEN** `list_vms` does not list `template-build-Ubuntu-CLI`
- **WHEN** the command creates the machine for `Ubuntu-CLI`
- **THEN** it sends no `destroy_vm` before `create_vm`

#### Scenario: Install ends
- **GIVEN** `list_vms` shows `template-build-Ubuntu-CLI` as `running` twice and then as `poweroff`
- **WHEN** the command waits for the install
- **THEN** it asks every 5 seconds and then sends `eject_iso` and `start_vm` with `{"name": "template-build-Ubuntu-CLI"}`

#### Scenario: Install does not end
- **GIVEN** `list_vms` shows `template-build-Ubuntu-CLI` as `running` for 60 minutes
- **WHEN** the command waits for the install
- **THEN** it exits with code 1 with a message that contains `template-build-Ubuntu-CLI`, and the machine stays

#### Scenario: IP and SSH
- **GIVEN** `vm_ip` answers `null` twice and then `192.168.3.7`
- **WHEN** the command waits after the second start
- **THEN** it asks every 5 seconds, then connects to `192.168.3.7:22` every 2 seconds until the connection succeeds, for at most 300 seconds

### Requirement: Provision run
The command SHALL run `contrib/ubuntu/playbook.yml` with `ansible-playbook` against the IP as `root` with the private key at `SSH_KEY_PATH` and the extra variable `ssh_public_key` set to the content of `SSH_PUB_KEY_PATH`. The output of the run SHALL go to stdout as it comes. A run that exits with a code other than 0 SHALL fail the command and leave the machine running.

#### Scenario: Playbook command
- **GIVEN** the machine has the IP `192.168.3.7`
- **WHEN** the command provisions it
- **THEN** it runs `ansible-playbook -i 192.168.3.7, -u root --private-key /ssh/id_rsa -e {"ssh_public_key": "<content of /ssh/id_rsa.pub>"} /app/contrib/ubuntu/playbook.yml`

#### Scenario: Playbook fails
- **WHEN** `ansible-playbook` exits with code 2
- **THEN** the command exits with code 1 and sends no `stop_vm`, `create_template` or `destroy_vm`

### Requirement: Template creation
After the provision run, the command SHALL empty `/etc/machine-id` on the machine, power it off over SSH, and wait until its state is `poweroff`. Then it SHALL send `create_template` from the build machine with the full content of `contrib/ubuntu/template.yaml`, and `destroy_vm` for the build machine, in this order.

#### Scenario: Creation calls
- **GIVEN** `contrib/ubuntu/template.yaml` holds `workdir: /root/work` and the `vm` block above
- **WHEN** the provision run of `Ubuntu-CLI` succeeds and the machine is `poweroff`
- **THEN** the command sends `create_template` with `{"vm": "template-build-Ubuntu-CLI", "name": "Ubuntu-CLI", "template": {"workdir": "/root/work", "vm": {"os_type": "Debian_64", "cpus": 4, "memory": 6144, "disks": 1, "disk_size": 100, "bridge_adapter": "enp3s0.30", "efi": false}}}`
- **AND** then `destroy_vm` with `{"name": "template-build-Ubuntu-CLI"}`

#### Scenario: Clones differ
- **GIVEN** the template `Ubuntu-CLI` was built by the command
- **WHEN** the user creates two VMs from it and starts both
- **THEN** `cat /etc/machine-id` prints a different value on each, and each gets its own IP
- **AND** `hostname` prints `ubuntu` on each until its provision run

#### Scenario: Rebuild
- **GIVEN** the template `Ubuntu-CLI` exists
- **WHEN** the user removes `<vm.templates>/Ubuntu-CLI` on the workstation and runs the command again
- **THEN** `list_templates` holds `Ubuntu-CLI` once, with `disk1.vdi` from the new build

### Requirement: Image content
The backend image SHALL hold `xorriso`, and `CACHE_PATH` SHALL be `/data/cache` and `CONTRIB_PATH` `/app/contrib`. Compose SHALL keep `contrib` mounted at `/app/contrib` in the backend.

#### Scenario: Tools in the image
- **WHEN** the backend image is built
- **THEN** `xorriso -version` succeeds in the container
- **AND** `/app/contrib/ubuntu/playbook.yml` and `/app/contrib/ubuntu/template.yaml` exist in a running backend container
