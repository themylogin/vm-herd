# Tasks

## 1. Contrib directory

- [x] 1.1 Create `contrib/` and copy `vm-herd-bak/ansible/codeg` and `vm-herd-bak/ansible/claude-agent-acp` into it, archives included; verify `ls contrib/codeg contrib/claude-agent-acp` shows `playbook.yml` and the `.tar` in each
- [x] 1.2 Add `/contrib/*/*.tar` to `.gitignore`; verify `git status --short contrib` lists the two playbooks and no archive

## 2. Compose

- [x] 2.1 Add `./contrib:/app/contrib:ro` to the backend volumes in `compose.yaml`; verify `docker compose config` renders the mount and `docker compose run --rm --no-deps backend ls /app/contrib/codeg` lists `codeg.tar`

## 3. Playbook

- [x] 3.1 Write `ansible/codeg-server.service.j2` from the design; verify it renders the escaped token with `ansible localhost -m template -a 'src=... dest=/tmp/x' -e codeg_token='a"b%c'` in the check image and `/tmp/x` holds `CODEG_TOKEN=a\"b%%c`
- [x] 3.2 Add to `ansible/playbook.yml`: `codeg_token` var from `CODEG_BEARER`, two `unarchive` tasks from `{{ playbook_dir }}/../contrib`, the `template` task, the `systemd_service` enable/start task, and the `Restart codeg-server` handler notified by the archives and the unit file; verify `ansible-playbook --syntax-check` passes in the check image with the `-e` variables
- [x] 3.3 README: contrib paragraph (what the two archives are, that git ignores them, how to rebuild one with its playbook against a VM, the 620 MB copy per run) and the codeg step in the provisioning paragraph; verify the documented rebuild command matches the playbook's `hosts` and `fetch` destination

## 4. Integration

- [x] 4.1 `docker compose up -d --build`, click "Provision again" on a provisioned VM; verify the dialog ends with `Provisioned`, `systemctl is-active codeg-server` prints `active` on the VM, the VM tab shows the codeg workspace, and a second "Provision again" reports `changed=0` for the archive tasks
