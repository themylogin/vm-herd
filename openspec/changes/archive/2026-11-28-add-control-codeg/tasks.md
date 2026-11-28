# Tasks

## 1. Control codeg key on the VMs

- [x] 1.1 Add `CONTROL_CODEG_SSH_PUB_KEY_PATH=/ssh/control-codeg/id_rsa.pub` to the `ENV` of the `base` stage in `Dockerfile`. Add the field `control_codeg_ssh_pub_key` to `AnsibleConfig` in `vm_herd/context.py`, and read it in `vm_herd/__main__.py`. Verify with `mypy` in the check run.
- [x] 1.2 Pass `control_codeg_ssh_pub_key` in the variables of `provision.run`. Add `control key {{ control_codeg_ssh_pub_key }}` to the debug message of `tests/ansible/playbook.yml`. Update `ANSIBLE` in `tests/conftest.py` and the literal `DEBUG_LINE` in `tests/test_provision.py` with `/ssh/control-codeg/id_rsa.pub`. Verify that `tests/test_provision.py` passes.
- [x] 1.3 Add the task "Authorize the control codeg key" after "Wait for SSH" in `ansible/playbook.yml`. Use `ansible.posix.authorized_key` with `user: root` and `key: "{{ lookup('file', control_codeg_ssh_pub_key) }}"`. Verify with `ansible-playbook --syntax-check ansible/playbook.yml` in the runtime image.
- [x] 1.4 Add `${CONTROL_CODEG_DATA_DIR:?}/.ssh:/ssh/control-codeg:ro` to the `backend` volumes in `compose.yaml`. Verify that `docker compose config` shows this mount and needs no `CONTROL_CODEG_SSH_*` variable.
- [x] 1.5 In `README.md`, add the "authorized_keys" step with `CONTROL_CODEG_DATA_DIR/.ssh/id_rsa.pub` to the playbook description. State that VMs provisioned earlier need "Provision again". Verify that the README names no `CONTROL_CODEG_SSH_*` variable.
- [x] 1.6 Run `docker compose --profile check run --rm --build check`. Verify that ruff, mypy and pytest pass.

## 2. Control codeg container

- [x] 2.1 Add the start script `control-codeg/start.sh`. It runs the `claude` binary at `/opt/claude-agent-acp/lib/node_modules/@agentclientprotocol/claude-agent-acp/node_modules/@anthropic-ai/claude-agent-sdk-linux-x64/claude`. It runs `mcp remove --scope user vm-herd` and ignores its error. Then it runs `mcp add --scope user --transport http vm-herd http://backend:8000/mcp --header "Authorization: Bearer $MCP_BEARER"`. Then it runs `exec /opt/codeg/codeg-server`. Verify in 2.6 that the script adds one entry on each start.
- [x] 2.2 Add the `control-codeg` stage to `Dockerfile`: `FROM node:24-bookworm-slim`, install `openssh-client` and `git`, and `ADD` both `contrib` archives at `/`. Write `/etc/claude-code/managed-settings.json` with `{"permissions": {"defaultMode": "bypassPermissions"}}` and mode `0644`. Copy the start script and make it the `CMD`. Verify with `docker compose build control-codeg`. Then verify that `node --version`, `ssh -V`, `git --version`, `/opt/codeg/codeg-server --help` and `cat /etc/claude-code/managed-settings.json` run in the image.
- [x] 2.3 Add the `control-codeg` service to `compose.yaml`. Set `target: control-codeg`, `ports: ["${CONTROL_CODEG_PORT:?}:3080"]`, `restart: unless-stopped`, and the environment `CODEG_TOKEN`, `CODEG_STATIC_DIR` and `MCP_BEARER`. Mount `${CONTROL_CODEG_DATA_DIR:?}:/root` and `${CLAUDE_DIR:?}:/root/.claude`, and no key file. Verify that `docker compose config` without `CONTROL_CODEG_PORT` or `CONTROL_CODEG_DATA_DIR` stops with an error that names the variable.
- [x] 2.4 Move `codeg_token`, `codeg_headers` and `claude_env` from `ansible/playbook.yml` to `ansible/codeg-vars.yml`. Move the tasks from "Wait for the codeg server" through "Detect the claude_code version in codeg" to `ansible/codeg-agent.yml`, but not the folder tasks. In `ansible/playbook.yml`, load the file with `vars_files`, keep `codeg_api`, and `import_tasks` the agent file before the folder tasks. Verify with `ansible-playbook --syntax-check ansible/playbook.yml` in the runtime image.
- [x] 2.5 Add `ansible/control-codeg.yml`: one play on `localhost` with `gather_facts: false`, `codeg_api: http://control-codeg:3080/api`, the same `vars_files`, and `import_tasks: codeg-agent.yml`. Add the `control-codeg-setup` service to `compose.yaml`: the runtime image, `command: ["ansible-playbook", "-i", "localhost,", "-c", "local", "ansible/control-codeg.yml"]`, `CODEG_BEARER`, and `depends_on: control-codeg: condition: service_started`. Verify with `--syntax-check` and in 2.6.
- [x] 2.6 Put a test key pair into `CONTROL_CODEG_DATA_DIR/.ssh` and run `docker compose up -d --build control-codeg control-codeg-setup`. Verify these points:
  - `POST http://localhost:$CONTROL_CODEG_PORT/api/health` with the `CODEG_BEARER` token answers 200 with version `0.42.0`.
  - `POST /api/mcp_scan_local` lists `vm-herd` for `claude_code`.
  - `POST /api/acp_list_agents` shows `claude_code` enabled, with the four environment variables and version `0.100.0`.
  - `docker compose logs control-codeg-setup` ends with `failed=0`. A second `docker compose up -d control-codeg-setup` ends with `changed=0`.
  - `CONTROL_CODEG_DATA_DIR/.local/share/codeg/codeg.db` exists on the workstation.
  - `CLAUDE_DIR/settings.json` has the same content as before the start.
  - After `docker compose restart control-codeg`, `CONTROL_CODEG_DATA_DIR/.claude.json` holds one `vm-herd` entry.
- [x] 2.7 In `README.md`, add a "Control codeg" section. Name these points:
  - the port and the token;
  - the two mounts, the keys in `CONTROL_CODEG_DATA_DIR/.ssh` with mode `0600`, and the root-owned `.claude` mount point;
  - the `vm-herd` MCP entry, "Bypass permissions" and the setup service;
  - the warning that an MCP server added in the codeg settings page writes `enabledPlugins` into `CLAUDE_DIR/settings.json`.

  Add the two `CONTROL_CODEG_*` settings to the `.env` example. Add a step to "New codeg version" that checks the `claude` path of the start script. Name `ansible/codeg-agent.yml` as the codeg tasks in that section. Verify that each `CONTROL_CODEG_*` variable of `compose.yaml` appears in the README.

## 3. Integration

- [x] 3.1 Run `docker compose up -d --build`. Click "Provision again" on one running VM. Verify that the run ends with "Provisioned" and that the codeg frame of the VM still shows its work folder. Then run `docker compose exec control-codeg ssh -o StrictHostKeyChecking=accept-new root@<VM IP> true`. Verify that it exits with status 0.
- [x] 3.2 Ask the user to open `http://localhost:$CONTROL_CODEG_PORT/` and start a `claude_code` chat. Verify that the chat shows "Bypass permissions" and that the agent lists the `vm-herd` tools. Verify that `list_organizations` returns the organizations of `config.yaml` without a permission request.
