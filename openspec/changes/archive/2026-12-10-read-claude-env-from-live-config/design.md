# Design

## Context

- `provision.run` builds the playbook variables from the `Vm` and `Organization` rows. `claude_extra_env` comes from `Organization.claude_env`, which `sync_organizations` writes on start.
- `Context.config` is a `LiveConfig`. Its `current()` rereads `config.yaml` when the size or the modification time changes, and keeps the parsed `Config` otherwise. The MCP tools already use it.
- `load_config` raises `OSError` for an unreadable file, `ValidationError` for an invalid one, and `yaml.YAMLError` for bad YAML or a duplicate key.

## Goals / Non-Goals

**Goals:**
- One source for `claude_env`: `config.yaml`.

**Non-Goals:**
- `mounts` or the other stored organization fields.
- A change to start-up validation.

## Decisions

**Read the config in `provision.run`, inside the existing `try`, before `create_subprocess_exec`.** Both the run after the first IP and "Provision again" go through `run`, so both see the live file. On `OSError`, `ValidationError` or `yaml.YAMLError`, the run appends `<path>: <error>` to the output and finishes as `failed`, like the existing `OSError` branch of the process start. Alternative: fall back to the last valid config. Rejected, because a silent fallback writes values the user no longer has in the file.

**Look up the organization by name with `config.organizations.get(organization.name)`.** A missing name gives `{}`. A row stays in the database when the file drops its organization, and its VMs still need a run.

**Drop the column with a new migration.** The downgrade adds it back with `server_default="{}"`. The old code then fills it on its next start.

## Risks / Trade-offs

- [An invalid edit of `config.yaml` now fails provision runs, which ran before] → The output names the file and the error, and the fix is one edit plus "Provision again".
- [The first run after an IP can now fail on a broken file] → Same as above. The user sees "Provision failed" in the VM menu.

## Migration Plan

- `docker compose up` runs the `migrate` service, which drops the column.
- Rollback: the downgrade adds the column back.
