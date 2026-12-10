# Design

## Context

- `ansible/playbook.yml` writes `/etc/claude-code/managed-settings.json` with one `copy` task. Its content is `{'permissions': {'defaultMode': 'bypassPermissions'}} | to_nice_json`.
- `ansible/codeg-vars.yml` merges `claude_base_env` with `claude_extra_env` into `claude_env`. `ansible/codeg-agent.yml` writes `claude_env` to codeg. `ansible/control-codeg.yml` sets `claude_extra_env: {}`.
- From the codeg source: codeg builds the agent launch env from its database env, then lays the `env` of `~/.claude/settings.json` over it. The agent process inherits the rest of the codeg-server env.
- claude-agent-acp starts Claude Code with `settingSources: ["user", "project", "local"]`. Claude Code always loads managed settings, and they beat every other settings layer. The existing bypass mode already shows that claude-agent-acp uses this file.

## Goals / Non-Goals

**Goals:**
- `claude_env` reaches the Claude Code process of each VM and beats the shared `~/.claude/settings.json`.

**Non-Goals:**
- A change to the config format, validation or the read of `config.yaml`.
- Making codeg features that read the agent env themselves, such as the model picker or usage limits, see `claude_env`.
- Variables on the codeg-server systemd unit. They are the weakest layer and lose to both the codeg env and the shared file.

## Decisions

**Add `env: claude_extra_env` to the existing managed settings task.** One file, one task, and the existing idempotence of `copy` applies. The file always has `env`, also when it is `{}`. A conditional key adds a branch and makes no difference to Claude Code.

**Put the codeg agent env back to the four fixed variables.** `codeg-vars.yml` defines `claude_env` as the fixed map again. `claude_base_env` and the `combine` go away, and so does `claude_extra_env: {}` in `control-codeg.yml`. The existing `claude_agent.env != claude_env` check then removes keys that an earlier run added, with no extra task.

**Keep the variable name `claude_extra_env`.** The Python side and its tests stay unchanged. The name still means "variables beyond the fixed ones". Alternative: rename it to `claude_env`. Rejected, because an `-e` value named `claude_env` would replace the codeg map in `codeg-vars.yml`.

## Risks / Trade-offs

- [A managed `env` key beats the model that the user picks in a chat] → The README states it. Users must not put `ANTHROPIC_MODEL` in `claude_env` if they want the picker.
- [codeg features that read the agent env do not see `claude_env`] → The README states it. Out of scope.
- [The managed settings file has mode `0644`, so every user on the VM can read the values] → The VMs run their agents as `root`. The README already says not to put secrets in `claude_env`.
- [The order of the settings layers comes from the Claude Code docs and the codeg source, not from a test on a VM] → Task 3.2 checks it on a live VM with the same key in both files.

## Migration Plan

- "Provision again" on each VM moves its `claude_env` from the codeg env to the managed settings file.
- Rollback: the old playbook puts the keys back in codeg. The managed settings file keeps its `env` until the old playbook rewrites it without `env`, which it does on its next run.
