# Design

## Context

- `ansible/codeg-vars.yml` defines `claude_env` with the four fixed variables. `ansible/codeg-agent.yml` compares it with the codeg agent list and writes the whole environment through `acp_update_agent_env`.
- Both `ansible/playbook.yml` (VMs) and `ansible/control-codeg.yml` (control codeg) load `codeg-vars.yml` and import `codeg-agent.yml`.
- `provision.py` passes per-run variables as one JSON `-e` argument. It reads the organization row at each run.
- `mounts` already goes the same way: `config.yaml` → `OrganizationConfig` → JSON text column → `-e`.

## Goals / Non-Goals

**Goals:**
- Per-organization extra variables for the VM `claude_code` agent, with the same flow as `mounts`.

**Non-Goals:**
- Extra variables for the control codeg.
- A global `claude_env` key at the top level of `config.yaml`.
- Secret handling. Values stay in plain text, like the rest of `config.yaml`.
- A restart of running agent sessions after a change.

## Decisions

**A new variable `claude_extra_env`, merged in `codeg-vars.yml`.** An `-e` variable has the highest priority in Ansible. If the run passed `claude_env`, it would replace the four fixed variables. So `codeg-vars.yml` renames the fixed map to `claude_base_env` and sets `claude_env: "{{ claude_base_env | combine(claude_extra_env) }}"`. `codeg-agent.yml` stays unchanged. Alternative: merge in Python and pass the full `claude_env`. Rejected, because the fixed variables then live in two places.

**The control codeg sets `claude_extra_env: {}` in the `vars` of `control-codeg.yml`.** It has no organization. An explicit empty map shows this better than a `default({})` filter that also hides a missing `-e` variable on a VM run.

**Config values override the fixed variables.** `combine` gives the right side priority. The user can then turn off `IS_SANDBOX` or the attribution header for one organization. Alternative: reject the four fixed names in validation. Rejected, because it blocks a legitimate change and adds a rule.

**Store `claude_env` as a JSON text column with `server_default="{}"`.** Same as `mounts`. The migration gives old rows `{}`. The migration file follows the `%Y-%m-%d_%H-%M-{slug}.py` naming.

**Validate keys with a regular expression `[A-Za-z_][A-Za-z0-9_]*` in an `AfterValidator`.** Values are `str`, and pydantic rejects a YAML number for a `str` field. The pydantic error location already holds the key, and the key validator message names the key too.

## Risks / Trade-offs

- [The new variables reach a VM only after a provision run] → The README tells the user to click "Provision again".
- [A config value can turn off a safety variable such as `IS_SANDBOX`] → This is the intended behavior. The README states it.
- [Values are in the vm-herd database and the codeg database of each VM in plain text] → The README states that `claude_env` is not a secret store. The `uri` task prints no request body without `-v`, so the provision output does not show values.

## Migration Plan

- `docker compose up` runs the `migrate` service, which adds the column with `{}` for every row.
- Rollback: the downgrade drops the column. The VMs keep their codeg environment until the next run of the old playbook.
