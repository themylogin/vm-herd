# Design

## Context

See proposal.md - Why. The lookups below used the codeg 0.42.0 on this workstation (`127.0.0.1:3080`) and the claude-agent-acp 0.100.0 in `/opt/claude-agent-acp`.

The codeg API has no default chat mode:

- The web bundle sends `acp_set_mode {connectionId, modeId}`. It changes the mode of one live connection only.
- When the user picks a mode, the page saves it per agent in browser `localStorage`, key `codeg:selector-prefs` (`{"claude_code": {"modeId": …}}`). Only the mode picker of the page writes this key. An `acp_set_mode` call from outside the browser does not.
- A new chat sends the saved mode as `acp_connect {…, preferredModeId}`. With no saved mode it sends `null`, and the agent picks the mode.
- vm-herd shows codeg at `http://<ip>:3080`, so each VM is its own browser origin. A fresh VM has no saved mode in any browser.
- `acp_list_agents` shows `config_file_path: /root/.claude/settings.json` for `claude_code`. `acp_update_agent_config` writes `configJson` to that file.

claude-agent-acp picks the first mode of a session in `resolveInitialPermissionMode` (`dist/session-mode.js`):

1. An explicit mode of the client. codeg sends one only when the browser holds a saved mode.
2. For a resumed session, the mode of the last user record in the transcript.
3. Otherwise `permissions.defaultMode` of the merged Claude settings.

The settings merge reads `/root/.claude/settings.json`, `<cwd>/.claude/settings.json`, `<cwd>/.claude/settings.local.json` and `/etc/claude-code/managed-settings.json`. The SDK filter `filterEscalatingDefaultMode` drops `bypassPermissions` from the project and the local file only. It keeps the value from the user and the managed file.

Bypass needs `ALLOW_BYPASS`: a non-root process, or `IS_SANDBOX` in the environment. codeg runs the agent as `root` with `IS_SANDBOX=1` from the requirement "claude_code agent settings". The chats on this workstation run with `--allow-dangerously-skip-permissions --permission-mode=default`, so bypass is open and only the default is missing. The mode picker names the mode "Bypass permissions".

## Goals / Non-Goals

**Goals:**
- A new `claude_code` chat on a provisioned VM starts in `bypassPermissions` with no click.
- Each VM holds its own setting; nothing outside the VM changes.

**Non-Goals:**
- A switch of the mode of chats that are live during the run.
- The default mode of other codeg agents.
- Other keys in the managed settings.

## Decisions

### Managed settings file on the VM, not the codeg API

The playbook writes `/etc/claude-code/managed-settings.json`. This file is on the VM disk, outside the NFS mounts.

Alternative: `acp_update_agent_config` with `permissions.defaultMode` in `configJson`. Rejected: codeg writes that JSON to `/root/.claude/settings.json`. That path is `CLAUDE_DIR` on the workstation, which every VM and the Claude of the user share. One run would change the default mode everywhere. The call also replaces the whole file, so the playbook would have to merge the keys of the user.

Alternative: `acp_set_mode` on each connection. Rejected: a fresh VM has no connection, and later chats start in "Manual" again.

Alternative: switch the mode of the open draft chat during the run, so that codeg reuses it for later chats. Rejected: codeg reuses only the mode that the browser saves when the user picks it. The playbook runs without a browser, and a fresh VM has no live chat connection.

Alternative: `.claude/settings.local.json` in the work directory. Rejected: the SDK filter drops `bypassPermissions` from that file.

### `managed-settings.json`, not `managed-settings.d/`

The SDK also reads drop-in files from `/etc/claude-code/managed-settings.d/`. Nothing else writes managed settings on a VM, so one file is enough. The drop-in directory would add a second directory with no effect now.

### Two tasks after "Unpack claude-agent-acp"

```yaml
- name: Create the Claude managed settings directory
  ansible.builtin.file:
    path: /etc/claude-code
    state: directory
    mode: "0755"

- name: Set bypass permissions as the default Claude mode
  ansible.builtin.copy:
    dest: /etc/claude-code/managed-settings.json
    content: "{{ {'permissions': {'defaultMode': 'bypassPermissions'}} | to_nice_json }}\n"
    mode: "0644"
```

`copy` does not create a missing parent directory, so the `file` task comes first. Both tasks compare the state and report no change on a second run. The tasks sit next to the agent archive they configure, before the codeg server starts. They notify no handler: claude-agent-acp reads the settings when it creates a session, so no restart is needed. The play has `gather_facts: false` and runs as `root`, so the owner is `root` without an `owner` key.

## Risks / Trade-offs

- [Managed settings are the top tier, so the user cannot set another default in `/root/.claude/settings.json`] → The mode picker still changes the mode of each chat. A different default is a change to this playbook.
- [A saved browser mode overrides the managed default for that VM in that browser] → This is intended: the last mode the user picks wins. Clear `codeg:selector-prefs` for that origin to go back to the default.
- [`IS_SANDBOX` missing from the agent environment] → claude-agent-acp then logs `Ignoring permission mode bypassPermissions` and starts in "Manual". "Provision again" sets `IS_SANDBOX` again through the existing environment task.
- [A future claude-agent-acp changes how it picks the first mode] → `README.md` "New codeg version" gets a check of the mode of a new chat.
- [No automatic test of the real playbook] → Same gap as the other playbook tasks. Task 1.1 is the syntax check and tasks 2.1 to 2.3 the manual run.

## Migration Plan

1. `docker compose up -d --build`. No migration, no Compose change.
2. Existing provisioned VMs: click "Provision again". New chats then start in "Bypass permissions".
3. Rollback: remove the two tasks and delete `/etc/claude-code/managed-settings.json` on each VM.
