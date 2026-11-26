# Tasks

## 1. Image, Compose and the ansible directory

- [x] 1.1 Add `ansible` to `pyproject.toml` dependencies and refresh `uv.lock` inside the `check` image; verify `docker compose --profile check run --rm --build check` still builds and `ansible-playbook --version` runs in it
- [x] 1.2 Write `ansible/playbook.yml` (two `ansible.posix.mount` tasks with `vers=3,local_lock=all,_netdev,nofail,x-systemd.automount`, `state: mounted`) and `ansible/ansible.cfg` (`host_key_checking = False`, `interpreter_python = auto_silent`, `ssh_args = -o UserKnownHostsFile=/dev/null`); verify `ansible-playbook --syntax-check ansible/playbook.yml -i localhost, -e '{"host_ip":"h","workdir_src":"/s","workdir":"/w","claude_dir":"/c","ssh_pub_key":"/k"}'` passes in the check image
- [x] 1.3 Dockerfile: `base` gets `ANSIBLE_CONFIG`, `PLAYBOOK_PATH`, `SSH_KEY_PATH`, `SSH_PUB_KEY_PATH`; `runtime` gets `ARG UID GID`, `groupadd`/`useradd -m vm-herd`, `/data` owned by it, `openssh-client`, `COPY ansible ansible`, `USER vm-herd`; verify `docker compose build backend` succeeds and `docker compose run --rm backend id -u` prints the `.env` `UID`
- [x] 1.4 `compose.yaml`: one anchored `build` block with `args: {UID, GID}` for `migrate`, `backend`, `seed`; backend `environment` gets `HOST_IP: ${HOST_IP:?}` and `CLAUDE_DIR: ${CLAUDE_DIR:?}`; backend `volumes` get `${SSH_KEY:?}:/ssh/id_rsa:ro` and `${SSH_PUB_KEY:?}:/ssh/id_rsa.pub:ro`; verify `docker compose config` fails with the variable name when one of the six entries is missing from `.env`, and renders the mounts when present

## 2. Database and template `workdir`

- [x] 2.1 Add `workdir`, `provision_state`, `provision_output` to `Vm` in `vm_herd/models.py` and write the migration `migrations/versions/<date>_add_vm_provisioning.py` with `server_default` `/root/work` and `""`; verify `tests/test_migrations.py` upgrades an old database and reads `workdir` `/root/work`, `provision_state` `NULL`, `provision_output` `""` on existing rows
- [x] 2.2 Add `workdir: str` to `Template` in `vm_herd/templates.py`; verify a new case in `tests/test_templates.py` fails a template without `workdir` with the template name and `workdir` in the message, and existing fixtures gain `workdir`
- [x] 2.3 `create_vm` stores `templates[template].workdir` on the row; `vm_herd/seed.py` passes `workdir="/root/work"` and `provision_output=""`; verify `tests/test_api.py` asserts the stored `workdir` after creation and the seed module still runs against a migrated database

## 3. Move `Context` out of `api.py`

- [x] 3.1 Create `vm_herd/context.py` with `Context`, `AnsibleConfig`, `vm_json`, `broadcast`, `apply_states`; `Context` gets `ansible` and `provisions`; `create_app` and `__main__.py` take and build `AnsibleConfig` from `PLAYBOOK_PATH`, `SSH_KEY_PATH`, `SSH_PUB_KEY_PATH`, `HOST_IP`, `CLAUDE_DIR`; update imports in `api.py`, `ips.py`, `machines.py`, `mounts.py`, `activity.py` and the tests; verify `ruff check`, `mypy` and `pytest --ignore=tests/e2e` pass unchanged in behavior

## 4. Provision runner and API

- [x] 4.1 Write `tests/ansible/playbook.yml` (`connection: local`, debug line with all five variables, `fail` for `172.30.0.99`); verify `ansible-playbook -i 172.30.0.13, tests/ansible/playbook.yml -e <json>` prints the line and `-i 172.30.0.99,` exits non-zero
- [x] 4.2 Write `vm_herd/provision.py` with `start`, `run` and `fail_interrupted`; verify `tests/test_provision.py` runs the real playbook and asserts: `running` then `done` with the debug line in `provision_output`; `failed` for `172.30.0.99` with `fatal` in the output; a missing program ends in `failed` with its message; `vm_updated` and one `provision_output` per line are broadcast; a new run empties the old output; `fail_interrupted` turns `running` into `failed` and appends `vm-herd stopped during this run`
- [x] 4.3 Add `provision_vm` and `provision_output` to `api.py`, register them in `app.py`, add `provision` to `VmJson`, call `fail_interrupted` in `lifespan` and cancel `context.provisions` on shutdown; verify `tests/test_api.py` covers `list_vms` with `provision`, `provision_vm` success, `-32602`, `no IP`, `running`, and `provision_output` for a finished run, an unprovisioned VM and an unknown id
- [x] 4.4 `ips.resolve_once` starts a run after it stores an address when `provision_state is None`; verify `tests/test_ips.py` asserts a run for a VM with state `null` and none for `done` and `failed`

## 5. Frontend and e2e

- [x] 5.1 `frontend/src/main.tsx`: `provision` on `Vm`, `terminal` store, `provision_output` handler, context menu item with spinner/red cross/green checkmark, provision dialog with `<pre>` terminal, auto-scroll and the "Provision" button; verify `npm run build` passes in `frontend/`
- [x] 5.2 `tests/e2e/fake_vm_herd_vm.py` templates gain `workdir: /root/work`; `compose.e2e.yaml` backend gets `build.target: e2e`, `command: ["python", "-m", "vm_herd"]`, `PLAYBOOK_PATH: /app/tests/ansible/playbook.yml`, `HOST_IP`, `CLAUDE_DIR`, and `volumes: !override` without key mounts; verify the e2e stack starts and the existing e2e tests pass
- [x] 5.3 e2e tests in `tests/e2e/test_ui.py`: a started VM with IP `172.30.0.13` shows `Provisioning` then `Provisioned` in its menu and the dialog holds the debug line; IP `172.30.0.99` shows `Provision failed`, the dialog holds `boom`, "Provision" re-runs and the terminal empties first; a VM with `provision` `null` has no item; a second browser sees the state change; verify `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e` passes

## 6. Documentation

- [x] 6.1 `README.md`: add `UID`, `GID`, `SSH_KEY`, `SSH_PUB_KEY`, `HOST_IP`, `CLAUDE_DIR` to the `.env` block with one sentence each, the chown step, the NFS export note, and a paragraph on provisioning (trigger, menu item, dialog, "Provision" button); verify every command in the README runs as written

## 7. Integration

- [x] 7.1 Run `docker compose --profile check run --rm --build check` and the e2e command; verify both pass
- [x] 7.2 On the workstation: add the `.env` entries, chown `DATA_DIR`, `docker compose up -d --build`, create and start a VM from a template with `workdir`; verify the menu shows `Provisioning` then `Provisioned`, and `mount | grep nfs` on the VM lists both mounts with `vers=3`
