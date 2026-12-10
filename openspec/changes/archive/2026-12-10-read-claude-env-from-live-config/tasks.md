# Tasks

## 1. Provision reads the live config

- [x] 1.1 In `vm_herd/provision.py`, read `context.config.current()` at the start of `run` and pass the `claude_env` of the organization, or `{}` when the file has no such organization; make `context_for` in `tests/test_provision.py` use a `config.yaml` in `tmp_path`, and verify that a run passes `{"ANTHROPIC_MODEL": "claude-opus-5-5"}`, that a file change between two runs reaches the second run, and that a missing organization gives `{}`
- [x] 1.2 Fail the run on `OSError`, `ValidationError` or `yaml.YAMLError` from the config, with `<path>: <error>` in the output and no playbook start; verify in `tests/test_provision.py` that a file with `MAX_THINKING_TOKENS: 8000` gives the state `failed` and an output that names the path and `MAX_THINKING_TOKENS`

## 2. Remove the stored copy

- [x] 2.1 Remove `row.claude_env` from `sync_organizations`, `Organization.claude_env` from `vm_herd/models.py` and the `claude_env` parameter of `add_organization` in `tests/conftest.py`; remove `test_sync_stores_the_claude_env_and_empties_it_with_the_file`; verify with `grep -rn claude_env vm_herd tests` that only config, provision and their tests use the name
- [x] 2.2 Add a migration after `2026-12-10_13-09-add_organization_claude_env.py` that drops the column and adds it back on downgrade; verify in `tests/test_migrations.py` that the column is gone at head and comes back with `{}` on downgrade

## 3. Documentation

- [x] 3.1 Update the `claude_env` paragraph in `README.md`: no restart is needed, an invalid file fails the run, and vm-herd no longer stores the values in its database; verify the paragraph names no database copy

## 4. Integration

- [x] 4.1 Rebuild the `check` image and run the `check` profile; verify ruff, format, mypy and pytest pass
- [x] 4.2 With the stack running, change `claude_env` of one organization, click "Provision again" on one of its VMs without a restart, and verify the codeg agent settings show the change
