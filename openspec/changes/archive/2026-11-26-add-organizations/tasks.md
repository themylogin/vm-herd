# Tasks

## 1. Data directory and config

- [x] 1.1 Mount `${DATA_DIR:?}:/data` into `migrate`, `backend` and `seed`, and remove the named volume. Add `CONFIG_PATH=/data/config.yaml` to the Dockerfile. Set `DATA_DIR=./data` in `.env`, and add a `.gitignore` with `/data`. Verify that `docker compose config` fails without `DATA_DIR` and passes with it, and that `git status` does not list files in `data/`.
- [x] 1.2 Add `pydantic` and `pyyaml` (and `types-PyYAML` for mypy), and write `load_config` in `vm_herd/organizations.py`. Verify with `tests/test_organizations.py`: the example file loads, and each invalid case from the spec raises (no organization, unknown key, duplicate name, unknown type, relative `dst`, NUL byte, pet without `%s`). A missing `dst` directory passes.

## 2. Database

- [x] 2.1 Add the `Organization` model and `Vm.organization_id`, and generate the Alembic revision. Verify that `migrate` on an empty `DATA_DIR` creates both tables with the unique `name` and the NOT NULL foreign key.
- [x] 2.2 Write `sync_organizations`. Verify with pytest: a new name is inserted, a known name keeps its id and gets the new `title` and `order`, and a name missing from the file stays unchanged.
- [x] 2.3 Call `load_config` and `sync_organizations` in `vm_herd/__main__.py` and `vm_herd/seed.py`. Change the seed to `<organization>=<ip>` pairs and update the dev seed command. Verify that the backend does not start with an invalid `config.yaml`, and that the seed with `nope=192.168.0.1` fails without adding a row.
- [x] 2.4 Migrate the data by hand: put the user's `config.yaml` into `DATA_DIR`, run `migrate`, start `backend`, and copy the two VM rows with their ids and titles from the volume `vm-herd_data` (`.254` into `truenas`, `.198` into `personal`). Verify that `list_vms` returns both VMs with the title `192.168.0.198 xx`, then remove the volume.

## 3. API

- [x] 3.1 Add `list_organizations` and `organization_id` in `vm_herd/api.py` and `app.py`. Update the test helpers and the expected VM shapes in `tests/test_api.py` and `tests/test_activity.py`, and add a `list_organizations` test. Verify that `docker compose --profile check run --rm --build check` passes.

## 4. UI

- [x] 4.1 In `frontend/src/main.tsx`, add the organization `Tabs` above the VM tabs with the indicator, filter the VM tabs, keep the current VM per organization, and keep the iframes of all visited VMs. Make the organization strip `#3c6da5` with white labels and the selected organization tab `#d3e3fd`. Leave the VM strip as it is. Verify that the frontend builds and the dev stack serves the page on port 3081.
- [x] 4.2 Add `tests/e2e/config.yaml`, the fake VM `vm-c`, and the `/data` override in `compose.e2e.yaml`. Move the existing e2e tests into organization `one`, and add tests for organization selection, the organization indicator, a busy VM in the other organization, and the return to an organization. Verify that the e2e run passes, then run `down -v`.
- [x] 4.3 Document `DATA_DIR`, `config.yaml` and the new seed command in `README.md`. Verify that the documented commands run as written.
- [x] 4.4 Ask the user to check the page in the browser: the organization strip, the indicators, and the switch between organizations.
