# Design

## Context

See proposal.md - Why. Today the backend learns the IP of a started VM in `vm_herd/ips.py` and stops there. The backend container runs as root, holds no SSH key and knows nothing about the workstation address. The VM row has no template data; the `workdir` key of a vm-herd-vm template is parsed away. vm-herd-bak reached the same goal with paramiko and hand-written loop units (`vm_herd/vm/units.py` there). Decisions the user made for this change: `CLAUDE_DIR` comes from `.env`; the VM row stores the template `workdir`; a run starts by itself only when the VM was never provisioned; the mounts go through `ansible.posix.mount` into `/etc/fstab` with `x-systemd.automount`.

## Goals / Non-Goals

**Goals:**
- One place that runs Ansible against a VM, streams its output to the database and to the clients, and records the result.
- The playbook is plain Ansible: a user can run it by hand from the `ansible` directory with the same variables.
- Tests run the real `ansible-playbook` against a local test playbook. No mock of Ansible.

**Non-Goals:**
- NFS exports on the workstation. The user exports `DATA_DIR` and `CLAUDE_DIR` outside vm-herd.
- Installing `nfs-common` or codeg on the VM. The template provides them.
- Re-provisioning on every start. The user re-runs through the dialog.
- Cancelling a run.

## Decisions

### Image user through build args, not `user:` in Compose

`compose.yaml` passes `UID` and `GID` as build args to the `runtime` target. The Dockerfile adds the group and user `vm-herd` with these ids, creates `/data` owned by them, and ends the stage with `USER vm-herd`. The three services on this target (`migrate`, `backend`, `seed`) share one YAML anchor for the `build` block.

Why not `user: "${UID}:${GID}"`: a bare uid has no `/etc/passwd` entry and no home. `ansible-playbook` looks up the current user and needs a writable home for its temporary files, so it fails under a bare uid. `useradd -m` gives both. `/data` must exist in the image with the right owner, because Docker copies the owner of an image directory into a new named volume (the e2e stack uses one).

### `ansible` as a locked Python dependency

`pyproject.toml` gets `ansible`. The community package bundles `ansible.posix`, which has `mount`. `uv.lock` pins it. Alternative: `ansible-core` plus `ansible-galaxy collection install` in the Dockerfile. Rejected: a second, unlocked download step at build time. `openssh-client` is installed with apt in the `runtime` stage, because Ansible drives the `ssh` binary.

### Ansible settings in `ansible/ansible.cfg`

The file sets `host_key_checking = False`, `interpreter_python = auto_silent` and `ssh_args = -o UserKnownHostsFile=/dev/null`. The Dockerfile `base` stage sets `ANSIBLE_CONFIG=/app/ansible/ansible.cfg`, next to `CONFIG_PATH` and the other paths. Why: VMs are created from templates and reuse DHCP addresses, so a host key at a known address changes often. Without the second option OpenSSH keeps the old key and warns on every later run.

`base` also sets `PLAYBOOK_PATH=/app/ansible/playbook.yml`, `SSH_KEY_PATH=/ssh/id_rsa` and `SSH_PUB_KEY_PATH=/ssh/id_rsa.pub`. `compose.yaml` mounts `${SSH_KEY:?}` and `${SSH_PUB_KEY:?}` read-only at these paths and passes `HOST_IP` and `CLAUDE_DIR` as environment.

### Playbook content

`ansible/playbook.yml` has one play on `all` with `gather_facts: false` and two tasks:

1. `ansible.posix.mount` with `path: "{{ workdir }}"`, `src: "{{ host_ip }}:{{ workdir_src }}"`, `fstype: nfs`, `opts: vers=3,local_lock=all,_netdev,nofail,x-systemd.automount`, `state: mounted`.
2. The same for `/root/.claude` from `{{ host_ip }}:{{ claude_dir }}`.

`vers=3,local_lock=all` are the vm-herd-bak options. `_netdev,nofail` keep a dead workstation from blocking the boot. `x-systemd.automount` makes systemd mount on first access and try again on every later access, which replaces the vm-herd-bak loop. `state: mounted` mounts now, so the first run leaves the VM ready without a reboot. `mount(8)` drops `x-*` options before it calls `mount.nfs`, so the immediate mount works.

Alternative: write the vm-herd-bak loop unit through `ansible.builtin.template` and `ansible.builtin.systemd_service`. Rejected by the user in favour of the standard module.

### Variables pass as one JSON `-e` argument

The run executes `ansible-playbook -i <ip>, -u root --private-key <SSH_KEY_PATH> -e <json> <PLAYBOOK_PATH>` with `PYTHONUNBUFFERED=1` in its environment, so every line reaches the pipe at once. The JSON holds `host_ip`, `workdir_src`, `workdir`, `claude_dir` and `ssh_pub_key`. One JSON argument avoids five `-e key=value` pairs and any quoting question for paths.

### `Context` moves to `vm_herd/context.py`

`provision.py` needs `Context`, `broadcast` and `vm_json`; `api.provision_vm` needs `provision.start`. Both in `api.py` and `provision.py` would be an import cycle. `Context`, `vm_json`, `broadcast` and `apply_states` move from `api.py` to a new `vm_herd/context.py`. `api.py`, `ips.py`, `machines.py`, `mounts.py`, `activity.py` and the tests import from there. `api.py` keeps only JSON-RPC methods and their TypedDicts. Alternative: a module import cycle with lazy annotations. Rejected: it works by accident of import order.

`Context` gets `ansible: AnsibleConfig` (frozen dataclass: `playbook`, `ssh_key`, `ssh_pub_key`, `host_ip`, `claude_dir`) and `provisions: dict[int, asyncio.Task[None]]`. `create_app` takes the `AnsibleConfig`; `__main__.py` builds it from the environment.

### Provision runner in `vm_herd/provision.py`

- `start(context, vm)`: sets `provision_state = "running"`, `provision_output = ""`, commits, broadcasts `vm_updated`, then stores `asyncio.create_task(run(context, vm.id))` in `context.provisions`. Callers see the `running` state when `start` returns, so `provision_vm` can answer `null` with the state set.
- `run(context, vm_id)`: starts the subprocess with `stdout=PIPE, stderr=STDOUT`, reads it line by line, appends each line to `provision_output` in its own commit and broadcasts `provision_output` with that line. On exit it sets `done` for code 0, else `failed`, commits, broadcasts `vm_updated`. An exception while starting (for example a missing program) lands in the output as its message and ends in `failed`. On cancellation the process is killed.
- `fail_interrupted(context)`: called in `lifespan` before the pollers start. Sets every `running` row to `failed` and appends `vm-herd stopped during this run\n`.
- `api.provision_vm` checks the row, then `ip is None` → `Error(-32000, f"VM {name!r} has no IP")`, `provision_state == "running"` → `Error(-32000, f"VM {name!r} has a running provision")`, else `start`.
- `ips.resolve_once` calls `start` after it stored an address when `provision_state is None`.

Line-level commits are cheap: a playbook prints a few hundred lines. They give the dialog live output and make the stored text survive a crash mid-run.

### Database

One migration `add_vm_provisioning` adds to `vm`: `workdir` (`String`, not null, `server_default="/root/work"` for the two dev rows, same pattern as `template` on `organization`), `provision_state` (`String`, nullable) and `provision_output` (`Text`, not null, `server_default=""`). `Template` in `templates.py` gets `workdir: str`, so a template without the key fails validation with the template name in the message (existing path). `create_vm` copies `templates[template].workdir` into the row. `seed.py` passes `workdir="/root/work"` and `provision_output=""`.

### Frontend

`main.tsx` gets a second external store `terminal = { id: number | null, text: string }`. The notification handler appends `text` of `provision_output` when `params.id === terminal.id`. The context menu gets, after the IP line, a `ContextMenuItem` when `vm.provision !== null`: `LoaderCircle` + "Provisioning", `CircleX` (red) + "Provision failed", or `CircleCheck` (green) + "Provisioned". `onSelect` sets `terminal.id`, empties `text` and calls `provision_output` to fill it.

The dialog reuses `Dialog`/`DialogContent`/`DialogTitle`. The title is the item text of the current `provision` of that VM, read from the live `vms` store. The body is a `<pre>` with `h-96 overflow-y-auto bg-neutral-900 text-neutral-100 font-mono text-xs whitespace-pre-wrap`, and a `useEffect` on `text` sets `scrollTop = scrollHeight`. Under it a "Close" button closes the dialog and, when `provision !== "running"`, a button "Provision again" calls `provision_vm` through the existing `act` helper and sets `text` to `""`.

### Tests

`tests/ansible/playbook.yml` is one play with `connection: local`, `gather_facts: false`. It prints `Provisioning {{ inventory_hostname }}: {{ host_ip }}:{{ workdir_src }} on {{ workdir }}, {{ host_ip }}:{{ claude_dir }} on /root/.claude, key {{ ssh_pub_key }}` with `debug`, and fails with `fail: msg: boom` when `inventory_hostname == "172.30.0.99"`. Unit tests (`tests/test_provision.py`) build a `Context` with an `AnsibleConfig` that points at this file and run the real `ansible-playbook`; they assert the debug line in the output, the state transitions and the broadcasts. The e2e stack points `PLAYBOOK_PATH` at the same file: `compose.e2e.yaml` sets the backend `build.target` to `e2e` (it holds `tests`), `command: ["python", "-m", "vm_herd"]`, `HOST_IP`, `CLAUDE_DIR`, and `volumes: !override` without the key mounts. e2e tests give a started VM the IP `172.30.0.13` for success and `172.30.0.99` for failure through the fake vm-herd-vm. The fake vm-herd-vm templates and the unit-test templates gain `workdir`.

The real `ansible/playbook.yml` has no automatic test. It needs a VM with NFS access to the workstation. Task 7 covers one manual run.

## Risks / Trade-offs

- [Existing `DATA_DIR` files belong to root from earlier runs] → The migration plan chowns `DATA_DIR` to `UID:GID` once before the first start.
- [`x-systemd.automount` mounts on access, not in the background] → A process that reads the mount point while the workstation is down gets an error for that access and succeeds on the next one. The vm-herd-bak loop had the same window between retries.
- [`ansible.posix.mount` sees an `autofs` mount at the path after a reboot] → `state: mounted` treats a mounted path as done. A second run reports no change; the spec scenario "Second run changes nothing" covers it.
- [The template lacks `nfs-common`] → The run fails with the `mount.nfs` error in the terminal. The user fixes the template; out of scope here.
- [Large output in the database] → A playbook prints kilobytes, not megabytes. `Text` column, one row per VM, last run only.
- [`provision_output` notifications go to every client, not only the one with the dialog open] → Same fan-out as `vm_updated`; the volume is a few hundred small frames per run.
- [Backend restart during a run kills `ansible-playbook` mid-task] → `fail_interrupted` marks the row and the user re-runs; the playbook is idempotent.

## Migration Plan

1. Add `UID`, `GID`, `SSH_KEY`, `SSH_PUB_KEY`, `HOST_IP`, `CLAUDE_DIR` to `.env`.
2. `sudo chown -R "$UID:$GID" "$DATA_DIR"` once, so the migration and the backend can write the database.
3. Export `DATA_DIR` and `CLAUDE_DIR` over NFS to the VM network on the workstation.
4. `docker compose up -d --build`. The `migrate` service applies the new columns.
5. Rollback: `alembic downgrade -1` through the `migrate` service and the previous image. The new `.env` entries are harmless to the old image.
