# Design

## Context

See proposal.md - Why. `ansible/playbook.yml` ends with the task "Enable and start the codeg server" and the handler "Restart codeg-server". The play already has `codeg_token` from `CODEG_BEARER` and the variable `workdir` from the run. `vm_herd/codeg.py` reaches codeg at `http://<ip>:3080/api/<method>` with `POST`, a JSON body and `Authorization: Bearer <token>`; the codeg web UI uses the same transport.

Observed in the codeg 0.42.0 archive (`contrib/codeg/codeg.tar`):

- The web bundle calls `open_folder {path}`, `list_open_folder_details {}` (the open folders of the workspace sidebar), `list_folders {}` (folders found in agent conversation histories), `acp_list_agents {}`, `acp_update_agent_env {agentType, enabled, env, modelProviderId}` and `acp_detect_agent_local_version {agentType}`. `agentType` is the plain string `claude_code`; the database column holds it JSON-encoded as `"claude_code"`.
- Agent objects from `acp_list_agents` carry `agent_type`, `enabled`, `env` (an object of variable names to values) and `installed_version`.
- `codeg-server` opens its SQLite database with `journal_mode=WAL` and applies its migrations before it listens (`Applying all pending migrations`, then `[SERVER] Listening on:`). The web UI polls `/api/health`.
- The codeg registry entry for `claude_code` is `@agentclientprotocol/claude-agent-acp@0.100.0`, the version `contrib/claude-agent-acp/claude-agent-acp.tar` installs.

Observed on the live VM `developer` (codeg 0.42.0) during task 1.1:

- `POST /api/health` with the bearer answers `200 {"status":"ok","version":"0.42.0"}`. Without the bearer it answers 401; `GET` answers 405. The wait task therefore uses `POST` with `codeg_headers`.
- `POST /api/list_open_folder_details {}` answers a plain array of the open workspace folders; each item has `id`, `path`, `name`, `last_opened_at`, `kind`. On `developer` it holds `/root/work`; on the freshly provisioned `192.168.0.246` it was empty.
- `POST /api/list_folders {}` answers a plain array of folders found in conversation histories, each with `path`, `name`, `agent_types`, `conversation_count`. `/root/.claude` is the shared `CLAUDE_DIR`, so every VM answers the same ~35 paths, `/root/work` included. A first draft used it as the guard and skipped `open_folder` on a VM with an empty workspace.
- `POST /api/acp_list_agents {}` answers a plain array of 20 agents; each item has `agent_type`, `enabled`, `env` (object), `installed_version` (string or null), `available`, `is_acp_adapter` and more. The filters in this design use these names as they are.

The user did these steps by hand on a VM; a dump of `codeg.db` afterwards showed one `folder` row (`work`, `/root/work`, open) and the `agent_setting` row for `claude_code` with `installed_version=0.100.0` and the four variables in `env_json`.

## Goals / Non-Goals

**Goals:**
- One run leaves the codeg workspace of the VM with the work directory open and the `claude_code` agent ready to use.
- A second run reports no changed task for these steps.
- codeg owns its database: the playbook never opens `codeg.db`.

**Non-Goals:**
- A codeg folder for any path other than `workdir`.
- Settings of other agents, model providers or codeg system settings.
- A Python code path for these calls. The backend client `vm_herd/codeg.py` stays a reader for the activity poller.

## Decisions

### API calls from the playbook, not SQL into `codeg.db`

The alternative was `sqlite3` on the VM: wait for the file, `INSERT OR IGNORE` the folder row, `UPDATE` the agent row. Rejected because codeg writes in WAL mode, so the file size says nothing about progress; because the row needs codeg's timestamp format and defaults; and because codeg may hold agent state in memory, which would force a restart after the patch. The API does the validation and the in-memory update itself. Cost: six `uri` tasks and one `set_fact` instead of one command.

### Readiness is `/api/health`, not a sleep or a file watch

`codeg-server` migrates before it binds the port, so a 200 from `/api/health` means the schema and the seed rows exist. `ansible.builtin.uri` with `method: POST`, the bearer header, `until: health.status == 200`, `retries: 30`, `delay: 2` runs on the VM against `127.0.0.1`, so the check does not depend on the VM firewall or on the backend reaching the VM. The task that starts the unit stays as it is; `systemd_service` returns when the process is up, not when it listens.

### Read first, write only on a difference

`list_open_folder_details` and `acp_list_agents` run on every run with `changed_when: false`. Each write has a `when` on the read result:

- `open_folder` when `workdir not in folders.json | map(attribute='path')`.
- `acp_update_agent_env` when `claude_agent.env != claude_env`.
- `acp_detect_agent_local_version` when `claude_agent.installed_version is none`.

`claude_agent` is a `set_fact` of `agents.json | selectattr('agent_type', '==', 'claude_code') | first`. `first` on an empty list fails the task, which gives the "Agent missing" scenario its error with `claude_code` in the message. Alternative: call the three writes unconditionally with `changed_when: false`. Rejected: `open_folder` sets `last_opened_at` and `is_open` each time, and the playbook would hide a real change.

### Variables in the play

```yaml
vars:
  codeg_token: "{{ lookup('ansible.builtin.env', 'CODEG_BEARER') }}"
  codeg_api: http://127.0.0.1:3080/api
  codeg_headers:
    Authorization: "Bearer {{ codeg_token }}"
  claude_env:
    CLAUDE_CODE_ATTRIBUTION_HEADER: "0"
    CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: "1"
    CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS: "1"
    IS_SANDBOX: "1"
```

`codeg_api` and `codeg_headers` appear in six tasks, `claude_env` in two (the comparison and the body). The values are strings because codeg stores `env_json` as strings and the UI sends strings.

### Task order

1. Enable and start the codeg server (exists)
2. Wait for the codeg server
3. Read the codeg folders
4. Open the work directory in codeg
5. Read the codeg agents
6. Pick the claude_code agent (`set_fact`)
7. Set the claude_code environment in codeg
8. Detect the claude_code version in codeg

The folder steps come first because the VM tab shows the folder; the agent steps are independent of them. The version detection comes last: claude-agent-acp is unpacked earlier in the play, so the detection finds it.

### Write bodies

- `open_folder`: `{"path": "{{ workdir }}"}`. It adds the folder to the workspace, which `list_open_folder_details` lists afterwards. codeg derives the name from the last path part (`work` for `/root/work`), as the hand-made row shows.
- `acp_update_agent_env`: `{"agentType": "claude_code", "enabled": true, "env": claude_env, "modelProviderId": null}`. `enabled: true` repeats the current value; the API has no partial update.
- `acp_detect_agent_local_version`: `{"agentType": "claude_code"}`. codeg looks up the installed package and stores its version. A hard-coded `0.100.0` in the playbook was rejected: a rebuilt archive would store a stale version.

## Risks / Trade-offs

- [Response shapes of `list_open_folder_details` and `acp_list_agents` read from a minified bundle] → Task 1.1 recorded both responses from a live VM; see Context. The filters follow the recorded shape.
- [`/api/health` answers before the agent seed row exists] → The agent row is written by the migrations or at start, before the listener. If the live check in task 1.1 shows otherwise, the `set_fact` task gets `until: claude_agent is defined` with retries; the spec stays valid.
- [The `uri` module needs Python on the VM] → Ansible already needs it for the mount, unarchive and template tasks.
- [codeg API changes with a new version] → `README.md` "New codeg version" gets the playbook methods next to `vm_herd/codeg.py` as the second place that calls codeg.
- [No automatic test of the real playbook] → Same gap as the other playbook tasks; task 2.2 is the syntax check and task 3.1 the manual run.

## Migration Plan

1. `docker compose up -d --build`; no migration, no Compose change.
2. Existing provisioned VMs: click "Provision again". The run opens the folder and sets the agent.
3. Rollback: remove the seven tasks and three variables. VMs keep what codeg stored.
