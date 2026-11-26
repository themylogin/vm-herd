# Proposal

## Why

A VM that vm-herd creates from a template boots with no link to the workstation. The user has to mount the work directory and the claude directory by hand before codeg on the VM can work. vm-herd-bak did this over SSH with hand-written systemd units. vm-herd needs the same result, driven by Ansible, with the progress and the result visible on the page.

## What Changes

- `.env` gets six required entries: `UID`, `GID`, `SSH_KEY`, `SSH_PUB_KEY`, `HOST_IP` and `CLAUDE_DIR`.
- The backend image runs as the user `UID:GID`. Compose mounts the SSH key pair into the backend container.
- The repository gets an `ansible` directory. The image holds it. Its playbook puts the NFS mounts of the work directory and the claude directory into systemd on the VM, with `ansible.posix.mount` and `/etc/fstab`.
- After a Start, when the IP of a VM arrives and the VM was never provisioned, the backend runs the playbook against the VM as `root` with the mounted key.
- The VM row stores the provision state (`running`, `failed`, `done`) and the full output of the last run. The VM row also stores the `workdir` of its template, so the playbook knows the mount point on the VM.
- The context menu of a VM tab gets a provision item after the IP line: a spinner with "Provisioning", a red cross with "Provision failed", or a green checkmark with "Provisioned". A click opens a dialog with the output as a terminal. The dialog has a "Provision" button when no run is active.
- The API gets `provision_vm`, `provision_output`, the notification `provision_output`, and the `provision` field on VM items.
- A template without a `workdir` key fails the template listing.

## Capabilities

### New Capabilities

- `vm-provisioning`: how vm-herd configures a booted VM over SSH with Ansible: the configuration in `.env`, the image user and key mounts, the playbook content, when a run starts, how its state and output are stored.

### Modified Capabilities

- `vm-api`: `list_vms` items and `vm_updated` carry `provision`. New methods `provision_vm` and `provision_output`. New notification `provision_output`.
- `vm-machines`: a template needs `workdir`; the backend keeps it on the VM row.
- `vm-tabs-ui`: provision item in the context menu and the provision dialog with the terminal and the "Provision" button.

## Impact

- `.env`, `compose.yaml`, `compose.e2e.yaml`, `Dockerfile`: build args and user, key mounts, new environment, `openssh-client`, the `ansible` directory.
- `pyproject.toml`, `uv.lock`: new dependency `ansible`.
- New `ansible/playbook.yml` and `ansible/ansible.cfg`.
- `vm_herd/models.py`, new migration: columns `workdir`, `provision_state`, `provision_output` on `vm`.
- `vm_herd/api.py`, `vm_herd/app.py`, `vm_herd/ips.py`, `vm_herd/templates.py`, `vm_herd/seed.py`, `vm_herd/__main__.py`, new `vm_herd/provision.py`.
- `frontend/src/main.tsx`: menu item and dialog.
- Tests: new unit tests with a local test playbook, e2e tests with the same playbook, fake vm-herd-vm templates gain `workdir`.
- `README.md`: `.env` entries, provisioning paragraph.
