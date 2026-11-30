# Tasks

## 1. Config and storage

- [x] 1.1 Add the Alembic revision `add_organization_mounts` after `3b39eeb3c453`. It adds `organization.mounts` as `Text`, not null, server default `'[]'`, and its downgrade drops the column. Add `mounts` to the `Organization` model. Verify with a `tests/test_migrations.py` case: a row from before the revision reads `mounts` `[]` after `upgrade head`.
- [x] 1.2 Add the `Mount` model and `OrganizationConfig.mounts` in `vm_herd/organizations.py`, with the duplicate-`dst` validator. Verify with `tests/test_organizations.py` cases for every scenario of "Mounts validation" and for the new example file.
- [x] 1.3 Make `sync_organizations` write `mounts` as JSON. Verify with a `tests/test_organizations.py` case for the "Mounts added and removed" scenario, with the literal JSON text.
- [x] 1.4 Document `mounts` in `README.md`: the example `config.yaml`, one paragraph on `src`, `dst` and `readonly`, the NFS export of each `src`, and the reboot after a `readonly` change. Verify that the README example loads with `load_config`.

## 2. Provisioning

- [x] 2.1 Make `provision.start` and `provision.run` pass `mounts` from the organization row. Print `mounts` in the `debug` line of `tests/ansible/playbook.yml`. Give `add_organization` in `tests/conftest.py` a `mounts` argument. Verify with `tests/test_provision.py`: a seeded organization with one read-only entry shows it in the debug line, and one without entries shows `[]`.
- [x] 2.2 Add the looped mount task to `ansible/playbook.yml` after "Mount the claude directory". Verify with `ansible-playbook --syntax-check` in the check image, with `mounts` holding one read-only entry.
- [x] 2.3 Update the provisioning paragraph of `README.md`: the playbook also mounts each `mounts` entry. Verify that the paragraph names `mounts` and `ro`.

## 3. Integration

- [x] 3.1 Run the compose `check` and `test` profiles. Verify that ruff, mypy and pytest pass.
- [ ] 3.2 Ask the user to add a `mounts` entry for `/root/.config/git`, restart the stack and click "Provision again" on a dev VM. Verify on the VM that `git config --global --list` shows the exported config and that a write to `/root/.config/git` fails.
