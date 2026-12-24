# Proposal

## Why

Provisioning sets no timezone on a VM. A VM from the Ubuntu template runs in `Etc/UTC`. A TrueNAS VM runs in the zone of its middleware database, `America/Los_Angeles` by default. Docker does not give the backend container the workstation timezone, so the user must name the zone once in `.env`.

## What Changes

- **BREAKING** `.env` requires `TZ`, an IANA zone name such as `Europe/Berlin`. Compose passes it to the backend container. `docker compose up` stops when `.env` has no `TZ`.
- A provision run passes `TZ` to the playbook as the variable `timezone`.
- The playbook sets the VM timezone to `timezone`. On a VM without the TrueNAS middleware, it uses the Ansible `timezone` module.
- On a VM with `middlewared.service`, the playbook sets the zone through `midclt call system.general.update`. The middleware rewrites `/etc/localtime` from its database at every boot, so a plain `timedatectl` change does not last.
- The backend process uses `TZ` too, so its log lines show the workstation local time.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: the host settings require `TZ`, the playbook command passes `timezone`, and the playbook sets the VM timezone.

## Impact

- `compose.yaml`, `vm_herd/context.py`, `vm_herd/__main__.py`, `vm_herd/provision.py`.
- `ansible/playbook.yml`.
- Tests: `tests/conftest.py`, `tests/test_provision.py`, `tests/ansible/playbook.yml`.
- `README.md` and the user's `.env`.
- Existing VMs get the zone only after "Provision again".
