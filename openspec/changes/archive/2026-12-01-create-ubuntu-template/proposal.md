# Proposal

## Why

The `Ubuntu-CLI` template of vm-herd-vm is built by hand: install Ubuntu in a VirtualBox window, run `contrib/ubuntu/playbook.yml`, copy the disk. Each rebuild repeats the steps and drifts. One command must build the template from the Ubuntu ISO and the playbook, so a rebuild is a rerun.

## What Changes

- New command `python -m vm_herd.contrib.create_ubuntu_template <name>`, run as `docker compose run --rm backend python -m vm_herd.contrib.create_ubuntu_template Ubuntu-CLI`.
- The command downloads `ubuntu-26.04.1-live-server-amd64.iso` into `DATA_DIR/cache` when it is not there, and checks its SHA-256.
- The command caches a remastered ISO next to it, `ubuntu-26.04.1-live-server-amd64-remaster-v1.iso`, written only when it is missing: the Ubuntu ISO plus `autoinstall.yaml` (minimal server, one disk, hostname `ubuntu`, the vm-herd public key for `root`, power off at the end) and a GRUB config with `autoinstall` on the kernel line. `v1` is the version of that recipe.
- The command creates a machine from the `vm` block of `contrib/ubuntu/template.yaml` with the remastered ISO, starts it, waits for the power-off, ejects the ISO, starts it again, waits for its IP and runs `contrib/ubuntu/playbook.yml` against it as `root`.
- The command checks first that no template of that name exists. With an existing template it prints a message and exits before any download or machine work. Remove the template directory by hand to rebuild it.
- Then the command shuts the machine down, saves the machine as the template with the content of `contrib/ubuntu/template.yaml`, and destroys the machine.
- The backend image gets `xorriso`.
- The `VmHerdVm` client gets `create_vm_from_iso`, `create_template` and `eject_iso`. The `create_vm` call of the UI stays as it is.
- vm-herd-vm does not change.
- The provision run of vm-herd sets the hostname of a `pet` VM to the VM name. A `cattle` VM keeps its hostname.

## Capabilities

### New Capabilities
- `ubuntu-template-build`: what the command guarantees: the cached ISO, the unattended install, the provision run, and the template that replaces the old one.

### Modified Capabilities
- `vm-provisioning`: the run passes `hostname` to the playbook, and the playbook sets the hostname of a `pet` VM.

## Impact

- New `vm_herd/contrib/__init__.py` and `vm_herd/contrib/create_ubuntu_template.py`.
- `vm_herd/vm_herd_vm.py`: three new methods.
- `Dockerfile`: `xorriso` in the runtime and dev images, `CACHE_PATH=/data/cache` and `CONTRIB_PATH=/app/contrib`.
- `contrib/ubuntu/playbook.yml`: the comment block names the command instead of `bootstrap-ubuntu-2604.yml`.
- `README.md`: a section on the command.
- `vm_herd/provision.py` and `ansible/playbook.yml`: the `hostname` variable and one task.
- `tests/test_vm_herd_vm.py`, `tests/test_provision.py`, new `tests/test_create_ubuntu_template.py`.
- vm-herd-vm: no API is missing. `create_template` fails when the template exists, and the command exits early in that case instead of replacing it. `create_vm` takes `iso`, `eject_iso` empties the drive while the machine runs, `list_vms` shows `poweroff` when the installer powers off, and `vm_ip` finds the address after the second boot.
