# Proposal

## Why

The `claude_code` agent environment in codeg is fixed to four variables in the playbook. The user cannot give the agents of an organization extra variables, such as a model name or an API base URL, without a code change.

## What Changes

- `config.yaml` gets an optional `claude_env` map per organization. Keys are environment variable names. Values are strings.
- The backend validates `claude_env` on start and stores it in the organization row.
- A provision run passes the stored map to the playbook.
- The playbook sets the `claude_code` environment to the four fixed variables merged with `claude_env`. A `claude_env` key overrides a fixed variable with the same name.
- The control codeg keeps only the four fixed variables.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: the config file format gets `claude_env`, with validation and storage.
- `vm-provisioning`: the playbook command passes `claude_env`, and the `claude_code` agent settings merge it with the fixed variables.

## Impact

- `vm_herd/organizations.py`, `vm_herd/models.py`, a new Alembic migration, `vm_herd/provision.py`.
- `ansible/codeg-vars.yml`, `ansible/playbook.yml`.
- Tests: `tests/test_organizations.py`, `tests/test_migrations.py`, `tests/test_provision.py`, `tests/ansible/playbook.yml`.
- `README.md`.
- Existing VMs get the new variables only after "Provision again".
