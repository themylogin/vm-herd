# Proposal

## Why

A new codeg chat on a VM starts in the "Manual" permission mode. The user then has to pick "Bypass permissions" in each new chat. The VMs are sandboxes and the `claude_code` agent already has `IS_SANDBOX=1`, so the ask-first mode only adds clicks.

## What Changes

- The playbook writes `/etc/claude-code/managed-settings.json` on the VM with `permissions.defaultMode` set to `bypassPermissions`.
- A new codeg chat on a provisioned VM then starts in "Bypass permissions". The user can still pick another mode in a chat. The browser keeps that pick for later chats on that VM.
- A chat that existed before the run keeps its mode when it continues. This is how claude-agent-acp resumes a session.
- A second run with an unchanged file reports no change.
- No change to the shared `CLAUDE_DIR`, to the backend or to the frontend.

Assumption: "open chat" means each chat that the user opens in codeg after the run. Provisioning does not switch the mode of a chat that is open during the run.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: new requirement "Bypass permissions for new chats". The playbook sets the default permission mode of Claude on the VM.

## Impact

- `ansible/playbook.yml`: one task for the directory `/etc/claude-code` and one task for the file.
- `README.md`: the provisioning paragraph names the default mode.
- No Python, database, Compose or frontend change. The unit and e2e tests use their own test playbook and stay as they are.
