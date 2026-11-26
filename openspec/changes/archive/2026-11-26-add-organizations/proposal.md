# Proposal

## Why

The VMs belong to different organizations, for example TrueNAS work VMs and personal VMs. The user wants to see the VMs of one organization at a time. The user also wants to see at a glance which organization has an agent at work. The organizations come from a config file, because later features need their `type`, `template` and `dst`.

## What Changes

- New required `DATA_DIR` in `.env`. Compose mounts it into `migrate`, `backend` and `seed`. It holds the database file and `config.yaml`. It replaces the named volume `data`. In this repository it is `./data`, and a new `.gitignore` excludes it.
- On start, the backend reads and validates `config.yaml`. An invalid file stops the backend.
- New table `organization` (`id`, `name` unique, `title`, `order`). On each start, the backend inserts new organizations from the file and updates `title` and `order` of known ones. Organizations that are no longer in the file stay in the table.
- **BREAKING**: every VM belongs to one organization (`vm.organization_id`, required). The dev seed takes `<organization>=<ip>` pairs.
- API: new method `list_organizations`. VM items get `organization_id`.
- UI: an organization tab strip above the VM tabs. The selected organization shows only its VMs. Each organization tab has a spinner when one of its VMs is busy, and a green checkmark otherwise.
- The two existing VMs move into the new database once, by hand: one into `truenas`, one into `personal`.

## Capabilities

### New Capabilities

- `organizations`: the data directory, the `config.yaml` format and its validation, the `organization` table and its sync, and VM membership.

### Modified Capabilities

- `vm-api`: VM items carry `organization_id`, and `list_organizations` is new.
- `vm-tabs-ui`: an organization selector above the VM tabs, an organization indicator, and VM tabs for the selected organization only.

## Impact

- Backend: new `vm_herd/organizations.py`, changes to `models.py`, `api.py`, `__main__.py` and `seed.py`, a new Alembic revision, and new dependencies `pydantic` and `pyyaml`.
- Compose: `DATA_DIR` mounts, no named volume, a new dev seed command, and an e2e config with a third fake VM.
- Frontend: `src/main.tsx`.
- Data: the database moves from the volume `vm-herd_data` to `DATA_DIR`.
