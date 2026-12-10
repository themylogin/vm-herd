# Proposal

## Why

The backend copies `claude_env` from `config.yaml` into the `organization` table on start, and only the provision run reads that copy. The copy forces a backend restart before a changed `claude_env` reaches a VM. It also keeps a third plain-text copy of the values in `vm-herd.db`.

## What Changes

- A provision run reads `claude_env` from `config.yaml` when it starts, through the config that the backend rereads when the file changes. A changed `claude_env` needs no restart, only "Provision again".
- A run for a VM whose organization is no longer in the file gets an empty `claude_env`.
- A run fails when `config.yaml` is invalid or unreadable at its start, and its output names the file and the error.
- **BREAKING**: the `claude_env` column of the `organization` table goes away. A migration drops it. No data is lost, because `config.yaml` holds the values.
- Start-up validation of `claude_env` stays as it is.
- `mounts` keeps its stored copy. It is out of scope for this change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: the requirement "Stored claude environment" goes away.
- `vm-provisioning`: the playbook command takes `claude_extra_env` from the live `config.yaml`, with rules for a missing organization and an invalid file.

## Impact

- `vm_herd/provision.py`, `vm_herd/organizations.py`, `vm_herd/models.py`, a new Alembic migration.
- Tests: `tests/test_provision.py`, `tests/test_organizations.py`, `tests/test_migrations.py`, `tests/conftest.py`.
- `README.md`.
