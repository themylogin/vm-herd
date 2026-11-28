# Design

## Context

On a VM, the playbook unpacks `contrib/codeg/codeg.tar` and `contrib/claude-agent-acp/claude-agent-acp.tar` at `/`. systemd then runs `/opt/codeg/codeg-server` on port 3080 with `CODEG_TOKEN`. The VM mounts `CLAUDE_DIR` over NFS at `/root/.claude`. Then the playbook sets up codeg through its API. The control codeg runs the same software in a container on the workstation.

Facts from a probe of codeg-server 0.42.0, run from `/tmp`:

- The binary needs glibc 2.34 or later. claude-agent-acp 0.100.0 is a Node script and needs Node 22 or later. The archive holds no `node`.
- As root, codeg keeps its data in `/root/.local/share/codeg`: `codeg.db` and `logs`. It also writes skills to `/root/.codeg`. `CODEG_DATA_DIR` moves only the first part.
- `POST /api/mcp_upsert_local_server` with `serverId`, `spec` and `apps: ["claude_code"]` writes `mcpServers.<id>` into `~/.claude.json`. It also writes `"enabledPlugins": {"<id>@local": true}` into `~/.claude/settings.json`. The codeg settings page uses the same call.
- `POST /api/mcp_scan_local` lists the servers in `~/.claude.json`.

The backend listens on port 8000 in the Compose network. The MCP server is at `http://backend:8000/mcp`.

## Goals / Non-Goals

**Goals:**
- Use the same codeg and claude-agent-acp builds as the VMs, from the same archives.
- Give the control codeg the same agent setup as a VM: bypass permissions and the `claude_code` environment.
- Keep all state of the control codeg in `CONTROL_CODEG_DATA_DIR`. A rebuild loses nothing.
- Change no setting in `CLAUDE_DIR/settings.json` when the container starts or the setup runs.

**Non-Goals:**
- No folder opens in the control codeg. The user opens one in the workspace, and codeg keeps it in its database.
- No SSH client config. The agent passes its own `ssh` options for host keys.
- No frontend tab for the control codeg, and no use of `CONTROL_CODEG_URL`.

## Decisions

### Image: a `control-codeg` target in the root `Dockerfile`

The target starts `FROM node:24-bookworm-slim`. Bookworm has glibc 2.36. It installs `openssh-client` and `git`. `ADD contrib/codeg/codeg.tar /` and `ADD contrib/claude-agent-acp/claude-agent-acp.tar /` unpack the archives, because `ADD` extracts a local tar. The build context is already the repository root, so the archives are in it.

Alternative: a separate `control-codeg/Dockerfile`. It needs the repository root as context anyway, so a target in the existing file is simpler.

Alternative: unpack the archives at container start from a read-only `contrib` mount. This makes each start slower and keeps the image incomplete.

### Managed settings in the image

One `RUN` line in the `control-codeg` stage writes `/etc/claude-code/managed-settings.json` with `{"permissions": {"defaultMode": "bypassPermissions"}}`. The content is fixed, so the image holds it. The VM playbook writes the same file.

### Port: publish `CONTROL_CODEG_PORT` on the container port 3080

Compose maps `${CONTROL_CODEG_PORT:?}:3080`. codeg keeps its default port, as on the VMs. Setting `CODEG_PORT` changes nothing that a user sees.

### Data: mount `CONTROL_CODEG_DATA_DIR` at `/root`

codeg writes to `/root/.local/share/codeg` and `/root/.codeg`. Claude Code writes `/root/.claude.json`. One mount at `/root` keeps all of them. `/root/.ssh` is part of it, so the user puts the SSH keys of the control codeg into `CONTROL_CODEG_DATA_DIR/.ssh`, and Compose mounts no key file. Only `CLAUDE_DIR` sits below it, at `/root/.claude`. Docker creates that mount point inside `CONTROL_CODEG_DATA_DIR`.

Alternative: `CODEG_DATA_DIR=/data` plus a file mount for `/root/.claude.json`. Claude Code replaces that file with a rename, and a rename onto a mounted file fails. `/root/.codeg` stays outside too.

Alternative: `CLAUDE_CONFIG_DIR`. It moves `.claude.json` into the shared `CLAUDE_DIR`, where the VMs would see it.

### MCP registration: `claude mcp add` in a start script

The image gets a start script as its command. The script runs the `claude` binary from the claude-agent-acp archive. It removes the user-scope server `vm-herd` and ignores the error when there is none. Then it adds `vm-herd` again with `--scope user --transport http`, the URL `http://backend:8000/mcp` and the header `Authorization: Bearer $MCP_BEARER`. Then it runs `exec /opt/codeg/codeg-server`. The remove and add on each start pick up a new `MCP_BEARER`. `claude mcp add` writes `/root/.claude.json` and a backup of it in `/root/.claude/backups`, as every Claude Code session does. It does not change `settings.json`.

Alternative: `mcp_upsert_local_server` of the codeg API. The probe showed that it also writes `enabledPlugins` into `~/.claude/settings.json`. In the container this file is the shared `CLAUDE_DIR`, so every VM agent gets the plugin entry.

Alternative: `/etc/claude-code/managed-mcp.json`. It takes exclusive control of MCP servers, so the user cannot add others in codeg.

The container does not wait for the backend, because `claude mcp add` does not connect to the server.

### Agent settings: a one-shot `control-codeg-setup` service with shared Ansible tasks

codeg takes the agent environment and the version detection only through its API, so codeg must run first. The start script cannot do this before `exec codeg-server`. A one-shot Compose service `control-codeg-setup` runs after `control-codeg` starts. It uses the runtime image, which already holds `ansible-playbook`, and gets `CODEG_BEARER`. It runs `ansible-playbook -i localhost, -c local ansible/control-codeg.yml`. This follows the pattern of the `migrate` service. Each `docker compose up` runs it again, and its tasks write only on a difference.

The VM playbook already holds these tasks. They move to two shared files:

- `ansible/codeg-vars.yml`: `codeg_token`, `codeg_headers` and `claude_env`.
- `ansible/codeg-agent.yml`: the health wait, the agent list, the pick of `claude_code`, the environment and the version detection.

`ansible/playbook.yml` and `ansible/control-codeg.yml` load the variables with `vars_files` and the tasks with `import_tasks`. Each playbook sets its own `codeg_api`: `http://127.0.0.1:3080/api` on a VM, `http://control-codeg:3080/api` in the setup service. In the VM playbook, the work directory tasks then come after the agent tasks. The health wait still comes before every other codeg request.

Alternative: put the four values into the container environment. codeg may not pass its own environment to the agents, and this does not detect the version.

Alternative: copy the tasks into a second playbook. Two copies drift apart when codeg changes.

### Environment of the services

`control-codeg` gets `CODEG_TOKEN: ${CODEG_BEARER:?}`, `CODEG_STATIC_DIR: /opt/codeg/web`, `MCP_BEARER: ${MCP_BEARER:?}` and `restart: unless-stopped`. `control-codeg-setup` gets `CODEG_BEARER: ${CODEG_BEARER:?}` and depends on `control-codeg` with `service_started`.

### Key on the VM: `ansible.posix.authorized_key`

A new task after "Wait for SSH" runs `ansible.posix.authorized_key` for `root`. Its key is `lookup('file', control_codeg_ssh_pub_key)`. The lookup reads the file in the backend container. The module keeps the other keys and reports no change when the key is there. The playbook already uses the `ansible.posix` collection.

Compose mounts `CONTROL_CODEG_DATA_DIR/.ssh` read-only at `/ssh/control-codeg` in the backend, so `.env` needs no key path. A mount of the single file is worse: when `id_rsa.pub` is missing, Docker creates an empty directory of that name in the key directory. The directory mount also gives the backend the private key read-only. The backend already holds `SSH_KEY`, which opens every VM. The `Dockerfile` base sets `CONTROL_CODEG_SSH_PUB_KEY_PATH=/ssh/control-codeg/id_rsa.pub`, as it does for `SSH_PUB_KEY_PATH`. `AnsibleConfig` gets the field `control_codeg_ssh_pub_key`, and `provision.run` passes it as `control_codeg_ssh_pub_key`.

## Risks / Trade-offs

- [An MCP server that the user adds in the codeg settings page writes `enabledPlugins` into the shared `CLAUDE_DIR/settings.json`] → This applies to the control codeg and to every VM, and it already happens on the VMs. codeg has no setting against it. A read-only `settings.json` would break the codeg page and the settings of Claude, so this change does not block it. The README warns about it.
- [Each start removes and adds the `vm-herd` entry] → A manual change of that entry in codeg is lost on restart. Other entries stay.
- [The `claude` path inside the claude-agent-acp archive can change with a new build] → The start script fails at once and the container restarts in a loop. The "New codeg version" steps of the README get a line for this path.
- [The move of the codeg tasks changes the VM playbook] → The integration check runs "Provision again" on a real VM.
- [The `/root/.claude` mount point appears in `CONTROL_CODEG_DATA_DIR` as a root-owned empty directory] → It is harmless. The README names it.
- [The control codeg runs as `root` in "Bypass permissions" with the shared `CLAUDE_DIR` mounted read-write] → It has the same access as a VM agent, plus SSH to the VMs that the user gave it.
- [The workstation has no VM agent login yet] → The first chat in the control codeg asks for a login, as on a VM.

## Migration Plan

1. Create `CONTROL_CODEG_DATA_DIR/.ssh`. Put the key pair there as `id_rsa` with mode `0600` and `id_rsa.pub`. Remove `CONTROL_CODEG_SSH_KEY` and `CONTROL_CODEG_SSH_PUB_KEY` from `.env`.
2. Run `docker compose up -d --build`.
3. Click "Provision again" on each VM that the control codeg must reach.

Rollback: remove the two services and the key task, and run `docker compose up -d --remove-orphans`. The key stays in `authorized_keys` on the provisioned VMs until the user removes it.
