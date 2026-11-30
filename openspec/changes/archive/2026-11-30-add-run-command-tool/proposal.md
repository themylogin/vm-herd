# Proposal

## Why

An orchestrating agent needs to run a few fixed shell commands, such as `gh pr list`, in the work directory of a VM. Today the MCP server only starts codeg sessions, so each such command costs an agent turn on the VM.

## What Changes

- The MCP server gets the tool `run_command` with the arguments `organization` (the config key), `vm_name`, `command` (one list of arguments) and optional `cwd` (a path inside the VM).
- The tool runs the command in the backend container, in the directory that holds the work directory of the VM. It returns `returncode`, `stdout` and `stderr`.
- `config.yaml` gets a new optional top-level key `allowed_commands`: a list of masks such as `gh pr view * --repo truenas/* --comments`. A `*` in a mask token matches any text that does not start with `-`. The tool runs a command only when every argument matches a mask, token by token. Any other command gets a tool error that lists the masks.
- `cwd` is translated: the VM template `workdir` (for example `/root/freenas`) maps to `DATA_DIR/workdir/<organization>/<vm_name>` in the container, and the rest of the path is appended. An omitted `cwd` is the template `workdir`. A `cwd` outside the `workdir` gets a tool error that names the allowed `workdir`.
- A run that does not finish in 120 seconds is killed and gets a tool error.
- Before each run, the backend compares the size and mtime of `config.yaml` with the last read. When they differ, it reads the file again and uses its `allowed_commands`. A new mask works without a restart. An invalid file gives a tool error and keeps the old list.
- The backend image installs `gh` and `git`. `GH_TOKEN` in `.env` is required and reaches the backend, so `gh` is logged in.

Assumptions: `organization` and `vm_name` are names, not ids, as the request states. The VM does not need to run; the command reads the files on the workstation.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `mcp-server`: the tool list gains `run_command`; new requirements for the tool, the mask check, the cwd rules and the timeout.
- `organizations`: the config file format and its validation gain `allowed_commands`.

## Impact

- `vm_herd/organizations.py` (config model), `vm_herd/context.py`, `vm_herd/app.py`, `vm_herd/__main__.py`, `vm_herd/mcp.py`.
- `Dockerfile` (`gh` in the `runtime` stage), `compose.yaml` and `compose.e2e.yaml` (`GH_TOKEN`).
- Tests: `tests/test_organizations.py`, `tests/test_mcp.py`, `tests/conftest.py`.
- `README.md`: `.env` block, `config.yaml` section and the MCP tool list.
