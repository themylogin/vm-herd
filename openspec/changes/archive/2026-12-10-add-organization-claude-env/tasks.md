# Tasks

## 1. Config and storage

- [x] 1.1 Add `claude_env: dict[EnvName, str] = {}` to `OrganizationConfig` in `vm_herd/organizations.py`, with the name validator; verify with new cases in `tests/test_organizations.py` for a valid map, a number value, `1FOO` and `MY-VAR`, each asserting the error text
- [x] 1.2 Add `Organization.claude_env` (Text, `server_default="{}"`) to `vm_herd/models.py` and a migration `migrations/versions/<timestamp>-add_organization_claude_env.py` after `add_vm_template`; verify in `tests/test_migrations.py` that old rows get `{}` and the downgrade drops the column
- [x] 1.3 Write `claude_env` as JSON in `sync_organizations`; verify in `tests/test_organizations.py` that the column follows the file and returns to `{}` when the file drops the key

## 2. Provisioning

- [x] 2.1 Pass `claude_extra_env` from the organization row in `vm_herd/provision.py`; add it to the debug message of `tests/ansible/playbook.yml` and verify in `tests/test_provision.py` that a run reports `{"ANTHROPIC_MODEL": "claude-opus-5-5"}` and `{}` for an organization without it
- [x] 2.2 Rename the fixed map to `claude_base_env` in `ansible/codeg-vars.yml` and set `claude_env` to `claude_base_env | combine(claude_extra_env)`; set `claude_extra_env: {}` in the `vars` of `ansible/control-codeg.yml`; verify with `ansible-playbook --syntax-check` on both playbooks in the `check` profile
- [x] 2.3 Verify the merge with a local `ansible localhost -m debug` run of `codeg-vars.yml` for `{}`, `{"ANTHROPIC_MODEL": "x"}` and `{"IS_SANDBOX": "0"}`, and compare the output with the spec scenarios

## 3. Documentation

- [x] 3.1 Describe `claude_env` in `README.md`: the config example, the override of fixed variables, "Provision again" for existing VMs, no effect on the control codeg, and plain-text storage; verify the example passes `load_config`

## 4. Integration

- [x] 4.1 Run the `test` and `check` Compose profiles after an image rebuild and verify they pass
- [x] 4.2 Add `claude_env` to one organization, click "Provision again" on one of its VMs, and verify the codeg agent settings show the extra variable
