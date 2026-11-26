# Proposal

## Why

A provisioned VM runs codeg, but its workspace is empty. The user has to open the work directory in the codeg UI and type the Claude Code environment into the agent settings on every new VM. The agent also shows as "not installed" until codeg detects the version of claude-agent-acp. The playbook can do these three steps through the codeg HTTP API right after it starts the server.

## What Changes

- The playbook waits for the codeg server to answer `/api/health` after it starts the unit. This replaces any sleep or file watching: codeg runs its database migrations before it listens.
- The playbook opens the work directory of the VM as a codeg folder with `open_folder`, when `list_open_folder_details` does not list it yet.
- The playbook sets the environment of the `claude_code` agent with `acp_update_agent_env`, when `acp_list_agents` shows a different environment. The environment is `CLAUDE_CODE_ATTRIBUTION_HEADER=0`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, `CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS=1`, `IS_SANDBOX=1`.
- The playbook asks codeg to detect the installed claude-agent-acp version with `acp_detect_agent_local_version`, when the agent has no `installed_version`.
- All calls go to `http://127.0.0.1:3080/api/<method>` on the VM with the `CODEG_BEARER` token, the same transport the backend uses in `vm_herd/codeg.py`.
- A second run of the playbook reports no changed task for these steps.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: new requirements for the wait on the codeg server, the codeg folder of the work directory and the `claude_code` agent settings. Existing requirements stay as they are.

## Impact

- `ansible/playbook.yml`: one `uri` task that waits for health, two `uri` reads, three conditional `uri` writes, two play variables (the API address with headers and the Claude Code environment).
- `README.md`: the provisioning paragraph names the three codeg steps.
- No Python, database, Compose or frontend change. The unit and e2e tests keep their own test playbook and are not affected.
- The archived design of `add-codeg-install` recorded "no `codeg.db` step". This change keeps that: it writes through the API, not into `codeg.db`.
