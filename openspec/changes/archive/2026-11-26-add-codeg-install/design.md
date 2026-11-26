# Design

## Context

See proposal.md - Why. `ansible/playbook.yml` has two `ansible.posix.mount` tasks. The backend image holds `ansible/` at `/app/ansible`; the run passes `host_ip`, `workdir_src`, `workdir`, `claude_dir` and `ssh_pub_key`. vm-herd-bak streamed `codeg.tar` and `claude-agent-acp.tar` into `tar x -C /` over paramiko, then wrote `codeg-server.service` from a template with escaped `Environment=` values, ran `systemctl enable --now` and polled `systemctl is-active`. Its archives are built by `ansible/codeg/playbook.yml` and `ansible/claude-agent-acp/playbook.yml`, which install the software on a VM and fetch a tar back. The user decided: no `codeg.db` step.

## Goals / Non-Goals

**Goals:**
- One `ansible-playbook` run leaves the VM with mounts, codeg and claude-agent-acp installed, and the codeg server running.
- The archives are plain files the user can rebuild with the copied playbooks and replace without touching the image.

**Non-Goals:**
- Baking the archives into the image. They are 620 MB and change on their own schedule.
- Installing `codeg.db` or the skeleton directory from vm-herd-bak.
- Checking that the server answers HTTP. `systemd_service` fails when the start fails; the activity poller shows the rest.

## Decisions

### `contrib` is a sibling of `ansible`, found through `playbook_dir`

`contrib/` lives at the repository root. Compose mounts `./contrib:/app/contrib:ro` on the backend. The playbook reads `{{ playbook_dir }}/../contrib/codeg/codeg.tar`, which is `/app/contrib/...` in the image and `contrib/...` in a checkout. No new variable, environment entry or `AnsibleConfig` field. Alternative: a `CONTRIB_PATH` setting passed as `contrib_dir`. Rejected: one more knob for a path that never differs.

The e2e stack keeps `volumes: !override` on the backend and gets no contrib mount; its test playbook does not unpack anything.

### `ansible.builtin.unarchive` instead of streaming

Two tasks with `src: <archive>`, `dest: /`, default `remote_src: false`. Ansible copies the archive to the VM and extracts it. Before extraction it runs `tar --diff`, so an archive whose content the VM already holds reports `ok`, which keeps the "Second run" scenario true. Cost: every run copies 620 MB over the LAN first (tens of seconds). Alternative: `creates: /opt/codeg/codeg-server` to skip the copy. Rejected: a replaced archive would never land on an existing VM, and "Provision again" is the way to update one.

### Unit file as a Jinja template

`ansible/codeg-server.service.j2`:

```
[Unit]
Description=codeg server
After=network.target
RequiresMountsFor={{ workdir }} /root/.claude
StartLimitIntervalSec=0

[Service]
Environment="CODEG_TOKEN={{ codeg_token | replace('\\', '\\\\') | replace('"', '\\"') | replace('%', '%%') }}" "CODEG_STATIC_DIR=/opt/codeg/web"
ExecStart=/opt/codeg/codeg-server
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

`RequiresMountsFor` replaces the vm-herd-bak `After=<mount units>`: systemd resolves it to the units of the two fstab paths, and for an `x-systemd.automount` path it pulls the automount unit, so a dead workstation does not block the server. The three `replace` filters are the vm-herd-bak `VALUE_ESCAPES` for `Environment=` (`\`, `"`, `%`; no `$`, because `Environment=` does not expand variables).

`ansible.builtin.template` writes it to `/etc/systemd/system/codeg-server.service` and notifies the handler. `ansible.builtin.systemd_service` with `name: codeg-server`, `enabled: true`, `state: started`, `daemon_reload: true` follows. Handler `Restart codeg-server`: `systemd_service` with `state: restarted` and `daemon_reload: true`. Both `unarchive` tasks notify the same handler, so a new codeg build restarts the server.

### Token from the environment, not from `-e`

The play sets `codeg_token: "{{ lookup('ansible.builtin.env', 'CODEG_BEARER') }}"`. The backend process has `CODEG_BEARER` and the run inherits `os.environ`, so nothing changes in `provision.py`. A manual run needs `CODEG_BEARER` exported. Alternative: pass it in the `-e` JSON. Rejected: the secret would show in `ps` and in any future command logging.

### Task order in the playbook

1. Mount the work directory
2. Mount the claude directory
3. Unpack codeg.tar
4. Unpack claude-agent-acp.tar
5. Write codeg-server.service
6. Enable and start codeg-server

Mounts first because the unit references the mount paths; archives before the unit because `ExecStart` and `CODEG_STATIC_DIR` come from `codeg.tar`.

## Risks / Trade-offs

- [620 MB copied on every run] → Acceptable for a LAN; the first run dominates a VM's life. Document the cost in the README.
- [Archives absent on a fresh clone] → `unarchive` fails with a message that names the file; the dialog shows it. The README names the two build playbooks.
- [`unarchive` keeps the archive copy in the remote temp directory] → Ansible removes its temp files after the task; `/tmp` on the VM needs 400 MB free during the run.
- [Token with special characters] → covered by the escape filters; the spec scenario names it.
- [No automatic test of the real playbook] → same gap as the mounts; task 3.3 is a syntax check, task 4.1 the manual run.

## Migration Plan

1. Copy `contrib/` (with archives) from vm-herd-bak; `git status` must show only the playbooks.
2. `docker compose up -d --build`; no migration, no image rebuild needed for the archives later.
3. Existing provisioned VMs: click "Provision again" to get codeg.
4. Rollback: remove the volume and the playbook tasks; VMs keep what they have.
