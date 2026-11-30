# Proposal

## Why

An agent on a VM needs to publish its branch, sometimes with a force push. `run_command` cannot do this safely: git reads hooks and config from the agent's repository and would run that code in the backend with the SSH key. A dedicated tool pushes without ever running git inside the agent's repository.

## What Changes

- The MCP server gets the tool `push_branch(organization, vm_name, path, branch, remote?, remote_branch?, force?)`. `path` is a directory inside the VM, with the rules of `run_command`'s `cwd`. `remote` defaults to `origin`, `remote_branch` to `branch`, `force` to `false`.
- The backend reads the URL of `remote` from the file `.git/config` of that directory, without running anything in the repository. The URL must match one entry of the new config key `allowed_repos`, for example `git@github.com:truenas/*`. A `*` matches one path segment: any text without `/` that does not start with `-`. Any other URL gets a tool error that lists the masks.
- The backend fetches `refs/heads/<branch>` from the agent's repository into a fresh scratch repository, then pushes it from there to the literal URL as `refs/heads/<remote_branch>`. Hooks, `core.fsmonitor`, credential helpers and `insteadOf` rewrites of the agent's repository never run.
- The push uses the existing `SSH_KEY`, which the backend already uses as root for Ansible. SSH accepts a new host key on first use and stores it in `DATA_DIR/known_hosts`.
- `allowed_repos` reloads like `allowed_commands`: before each push, when `config.yaml` changed size or mtime.
- The tool returns the pushed commit and the output of git. A push that does not finish in 300 seconds is killed and gives a tool error.

Assumptions: the directory must hold a `.git` directory; a worktree or a `.git` file is an error. A URL may point at any host, not only GitHub; the masks decide.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `mcp-server`: the tool list gains `push_branch`; new requirements for the tool, the remote URL check, the two-step fetch and push, SSH host keys and the timeout. The config reload requirement covers `allowed_repos` too.
- `organizations`: the config file format and its validation gain `allowed_repos`.

## Impact

- `vm_herd/organizations.py` (config model, the reloading config object), `vm_herd/mcp.py` (the tool, shared path resolution with `run_command`), `vm_herd/context.py`, `vm_herd/app.py`, `vm_herd/__main__.py`.
- `compose.yaml`: nothing new; `/ssh/id_rsa` and `/data` are already mounted.
- Tests: `tests/test_organizations.py`, `tests/test_mcp.py` with real git repositories under `tmp_path`.
- `README.md`: `config.yaml` section and the MCP tool list.
