# Proposal

## Why

The playbook puts `claude_env` into the codeg agent env of each VM. Two layers override that env: codeg lays the `env` of `~/.claude/settings.json` over it when it starts the agent, and Claude Code applies that file again. `~/.claude` is one NFS directory that all VMs share. So a key in its `env` gives every organization the same value, and the per-organization `claude_env` cannot change it.

## What Changes

- The playbook writes `claude_env` as the `env` of `/etc/claude-code/managed-settings.json` on each VM. Managed settings are local to the VM and are the strongest settings layer of Claude Code, so they beat the shared `~/.claude/settings.json`.
- The codeg `claude_code` agent env holds only the four fixed variables again, on VMs and on the control codeg.
- A VM that got `claude_env` in its codeg agent env from an earlier run loses those keys there at its next run, and gets them in the managed settings file.
- A `claude_env` key still overrides a fixed variable of the same name in the Claude Code process.
- The config format, validation and the read of `config.yaml` at the start of a run stay the same.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: the managed settings file gets `env`, and the `claude_code` agent settings go back to the four fixed variables.

## Impact

- `ansible/playbook.yml`, `ansible/codeg-vars.yml`, `ansible/control-codeg.yml`.
- `README.md`.
- No Python change: the run already passes `claude_extra_env`.
- codeg features that read the agent env themselves, such as the model picker and usage limits, no longer see `claude_env`. A managed `env` key also beats the model that the user picks in a chat.
- `claude_env` reaches only new chats. A running chat keeps its environment.
