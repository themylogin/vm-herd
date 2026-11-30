# Design

## Context

See proposal.md - Why. `create_mcp(context, codeg_for)` in `vm_herd/mcp.py` builds the tools from the `Context`. `Context.workdir` is `/data/workdir` in the container; `Context.vm_dir()` builds the host path, which vm-herd-fs needs, not the container path. Each `Vm` row stores `workdir`, the template `workdir` at creation. `load_config` validates `config.yaml` with Pydantic models that have `extra="forbid"`, and `sync_organizations` copies the organizations into the table. The `runtime` Dockerfile stage installs only `openssh-client`; the `control-codeg-backend` stage already installs `gh` from the GitHub apt repository. `tests/test_mcp.py` drives the tools with the in-memory `mcp.Client`.

## Goals / Non-Goals

**Goals:**
- One tool that runs only commands the operator listed, in a directory the operator can reason about.
- Errors that tell the agent what is allowed instead of only what failed.

**Non-Goals:**
- Running commands inside the VM over SSH. The command runs in the backend container on the NFS-shared work directory.
- A shell. `command` is an argument list; pipes, globs and redirects are not interpreted.
- Per-organization command lists. `allowed_commands` is global.
- Streaming output. The tool returns after the process ends.

## Decisions

### `allowed_commands` lives in `Config`, not in the table

`Config.allowed_commands: list[AllowedCommand] = []`, where `AllowedCommand` wraps the entry text and its `shlex.split` tokens, validated at load. `__main__` passes `config.allowed_commands` into `create_app`, which puts it on `Context`. The table keeps nothing: the list is global, not per organization, and the backend reads it once at start like every config value.

Alternative: a config column or table. Rejected: nothing else reads it, and a restart already reloads `config.yaml`.

### Reload on size or mtime change

`AllowedCommands` in `vm_herd/organizations.py` holds the config path, the current list and the `(st_size, st_mtime_ns)` of the last read. `current()` stats the file in `asyncio.to_thread`, and when the signature differs it runs `load_config` in a thread too, so the whole file is validated before the list changes. `Context.allowed_commands` is this object; `__main__` builds it from `CONFIG_PATH` with an empty list and no signature, so the first run loads the file. The organizations keep the start-time sync; a reload touches only the list.

Alternative: `watchdog` or inotify. Rejected: a stat per run is enough, and the backend already reads the file only on demand.

Alternative: reload the organizations too. Rejected: `sync_organizations` writes the table and would need the same treatment in every RPC method.

### Token match: equality, or `*` as `.*`

A mask token with no `*` must equal the argument. A token with `*` becomes the regex `".*".join(map(re.escape, token.split("*")))` and must `fullmatch` the argument. The command must have exactly as many arguments as the mask has tokens. This is what the request describes: only `*` is a wildcard.

Alternative: `fnmatch`. Rejected: `?` and `[...]` would also become wildcards, and the organizations spec already uses `fnmatch` semantics for `template`; mixing two meanings of a mask in one file invites mistakes.

An argument that starts with `-` never matches a token with `*`, so `gh pr view --web --repo truenas/x --comments` does not match `gh pr view * --repo truenas/* --comments`. A flag is allowed only where the mask spells it out. The check is `not argument.startswith("-")` before the regex, so a mask such as `--repo=truenas/*` stays impossible by design: a mask token with `*` describes a value, never a flag.

### cwd resolution

`posixpath.normpath(cwd)` first, so `..` cannot climb out. Then `cwd == vm.workdir` or `cwd.startswith(vm.workdir + "/")`; otherwise `ToolError(f"cwd must be {vm.workdir} or a path inside it")`. The relative part is `cwd[len(vm.workdir) + 1:]`, and the container directory is `f"{context.workdir}/{organization.name}/{vm.name}"` plus `/` and the relative part when it is not empty. `Context.vm_dir()` is not used, because it builds the host path.

A missing directory surfaces as `FileNotFoundError` from `create_subprocess_exec`; the tool turns it into `ToolError` that names the `cwd` the client gave, since that is the path the agent knows.

### Subprocess

`asyncio.create_subprocess_exec(*command, cwd=directory, stdout=PIPE, stderr=PIPE)`, then `asyncio.wait_for(process.communicate(), 120)`. On `TimeoutError` the tool kills the process, awaits it and raises `ToolError("command did not finish in 120 seconds")`. Output decodes as UTF-8 with `errors="replace"`, so binary output cannot break the JSON result. The process inherits the backend environment, which carries `GH_TOKEN`.

`create_mcp` gets a `timeout_seconds` parameter with default 120, like `poll_seconds`, so the timeout test passes a small value and a `sleep` mask.

### Lookups by name

`select(Vm).join(Organization).where(Organization.name == organization, Vm.name == vm_name)`, after a lookup of the organization alone so the two errors differ: `No organization named 'nope'` and `No VM named 'ghost' in organization 'truenas'`.

### `gh` in the runtime image

The `runtime` stage repeats the apt steps of `control-codeg-backend` for `gh`: `curl`, `ca-certificates`, the keyring and the sources list, then `gh` and `git`. `compose.yaml` passes `GH_TOKEN: ${GH_TOKEN:?}` to the backend; `compose.e2e.yaml` sets `GH_TOKEN: e2e-token`. `git` lets the operator list `git` commands and lets `gh` read the repository of the work directory.

Alternative: mount the host `~/.config/gh`. Rejected by the user.

## Risks / Trade-offs

- [A value that starts with `-`, such as a negative number, never matches `*`] → None of the listed commands takes one; the README states the rule.
- [`gh` output on the shared directory is independent of the VM, so a stopped VM still answers] → Documented; the tool does not need the VM.
- [The backend image grows by `gh`, `git` and `curl`] → Small next to `ansible`; `apt-get` cleans its lists in the same layer.
- [A long `stdout` goes into one MCP result] → The listed commands print pages of text at most; no limit now.
