# Proposal

## Why

Each VM needs some files from the workstation, such as a git config at `/root/.config/git`. Today the playbook mounts only the work directory and `CLAUDE_DIR`. There is no way to add a mount for one organization.

## What Changes

- An organization in `config.yaml` gets an optional `mounts` list. Each entry has `src`, `dst` and `readonly`. `src` and `dst` are absolute paths. `readonly` is optional and is `false` by default.
- Both `cattle` and `pet` organizations accept `mounts`.
- The backend stores the list in a new `mounts` column of the `organization` table, as JSON.
- Each provision run passes the list of the VM's organization to the playbook. The playbook adds one NFS mount per entry: `<HOST_IP>:<src>` on `<dst>`. It uses the options of the existing mounts. A `readonly` entry also gets `ro`.
- The user exports each `src` over NFS to the VM network. vm-herd does not do that.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: the config file format, its validation and the table sync gain `mounts`.
- `vm-provisioning`: the playbook command passes `mounts`, and the playbook content adds a mount per entry.

## Impact

- `vm_herd/organizations.py`, `vm_herd/models.py`, a new Alembic revision.
- `vm_herd/provision.py`, `ansible/playbook.yml`, `tests/ansible/playbook.yml`.
- Tests: `tests/test_organizations.py`, `tests/test_provision.py`, `tests/test_migrations.py`.
- `README.md`.
