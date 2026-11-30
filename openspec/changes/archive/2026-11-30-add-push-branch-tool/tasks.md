# Tasks

## 1. Config

- [x] 1.1 Add `allowed_repos: list[str] = []` with non-empty entries to `Config`, rename `AllowedCommands` to `LiveConfig` with `current()` returning `Config`, and rename `Context.allowed_commands` to `Context.config`; update `run_command`, `__main__.py` and every test caller. Verify `tests/test_organizations.py` covers "File without the key", "Empty entry" and "Two masks" for `allowed_repos`, the reload tests still pass, and the full check profile is green.
- [x] 1.2 Add `KNOWN_HOSTS_PATH=/data/known_hosts` to the Dockerfile `ENV`, pass it through `__main__.py` and `create_app` into `Context.known_hosts`. Verify mypy passes with every caller updated.

## 2. Tool

- [x] 2.1 Extract the `cwd` resolution of `run_command` into a function that both tools call, add `matches_url` and the branch and remote name checks, and add `push_branch` up to the remote URL check: directory, `.git` directory, `git config --file`, mask match with the error that lists `allowed_repos`. Verify `tests/test_mcp.py` covers "Allowed URL", "Other owner", "Wildcard does not cross a slash", "Missing remote", "Empty allowed list", "Not a repository", "Path outside the workdir", "Unknown VM", "Invalid branch name" and that the tool list names `push_branch`.
- [x] 2.2 Install `git` in the `dev` Dockerfile stage and add the scratch repository fetch and push with the minimal environment, the protocol allow lists, `push_protocols` on `create_mcp`, `GIT_SSH_COMMAND` and the cleanup. Verify tests with bare remotes under `tmp_path` and `push_protocols=("file",)` cover "Push a branch", "Other remote branch name", "Non-fast-forward without force", "Force push", "Unknown branch", "insteadOf is ignored", "Hook in the agent's repository", "fsmonitor in the agent's repository", "Repository owned by another user", "Remote with another protocol" and "Global git configuration".
- [x] 2.3 Add the 300-second timeout over both steps through `create_mcp(..., push_timeout_seconds=300)`. Verify a test with a bare remote whose `pre-receive` hook sleeps and `push_timeout_seconds=1` gets `isError` with a text that contains `1 seconds`, and the scratch directory is gone.

## 3. Docs and manual check

- [x] 3.1 Document `allowed_repos` with the segment rule, `push_branch` with its arguments, the two-step push, `SSH_KEY` and `DATA_DIR/known_hosts` in `README.md`. Verify each new sentence has at most 25 words.
- [x] 3.2 Rebuild the backend, call `push_branch` through `http://localhost:3081/mcp` for a branch of a real repository on a dev VM, and check the remote and `DATA_DIR/known_hosts`. Verify the push arrives, "First push to a host" holds, and a second push reuses the stored host key.

## 4. Integration

- [x] 4.1 Run `docker compose --profile check run --rm check` and the e2e stack. Verify ruff, mypy, pytest and the e2e tests pass.
