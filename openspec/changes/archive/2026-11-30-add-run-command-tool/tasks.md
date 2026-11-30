# Tasks

## 1. Config

- [x] 1.1 Add `allowed_commands: list[str] = []` to `Config` in `vm_herd/organizations.py` with a validator that `shlex.split`s each entry and rejects an empty entry or unbalanced quotes with an error that names `allowed_commands`; keep the tokens on the model. Verify `tests/test_organizations.py` covers "File without the key", "Empty entry", "Unbalanced quote" and "Quoted token" with literal expected tokens.
- [x] 1.2 Add `allowed_commands` to `Context` and to `create_app`, and pass `config.allowed_commands` from `vm_herd/__main__.py`. Verify `docker compose --profile check run --rm check` passes mypy with every `create_app` caller in `tests/` updated.

## 2. Tool

- [x] 2.1 Add `run_command(organization, vm_name, command, cwd=None)` to `vm_herd/mcp.py` with the name lookups, the empty-command error, the mask match and the error that lists the entries. Verify `tests/test_mcp.py` covers "Allowed command" (mask `echo *`, result `{"returncode": 0, "stdout": "hi\n", "stderr": ""}`), "Failing command", "Unknown organization", "Unknown VM", "Empty command", "Mask with a wildcard inside a token", "Extra argument", "Other repository owner", "Flag in place of a wildcard", "No wildcard matches a joined argument" and "Empty allowed list", and that the tool list names `run_command`.
- [x] 2.2 Add the cwd resolution with `normpath`, the prefix check and the container directory under `context.workdir`, and the `FileNotFoundError` mapping. Verify tests with a `tmp_path` work directory and `pwd` cover "Path below the workdir", "Omitted cwd", "cwd outside the workdir", "cwd that climbs out of the workdir" and "Missing directory", asserting the literal directory in `stdout`.
- [x] 2.3 Add the timeout through `create_mcp(..., timeout_seconds=120)` with kill and `ToolError`. Verify a test with `timeout_seconds=1` and mask `sleep *` gets `isError` and a text that contains `1 seconds`, and the process is gone.

## 3. Image and settings

- [x] 3.1 Install `gh` and `git` in the `runtime` stage of `Dockerfile` with the apt steps of `control-codeg-backend`. Verify `docker compose build backend` succeeds and `docker compose run --rm backend gh --version` and `git --version` print versions.
- [x] 3.2 Add `GH_TOKEN: ${GH_TOKEN:?}` to the backend in `compose.yaml` and `GH_TOKEN: e2e-token` in `compose.e2e.yaml`. Verify `docker compose config` fails without `GH_TOKEN` in `.env` and passes with it.
- [x] 3.3 Document `GH_TOKEN` in the `.env` block, `allowed_commands` with the mask rules in the `config.yaml` section, and `run_command` with its arguments, the cwd rules and the timeout in the "MCP server" section of `README.md`. Verify each sentence has at most 25 words.

## 4. Reload

- [x] 4.1 Add `AllowedCommands(path)` to `vm_herd/organizations.py` with `current()` that stats the file, reloads it on a changed size or mtime, and raises on an invalid or missing file; make it the type of `Context.allowed_commands` and build it from `CONFIG_PATH` in `__main__.py`. Verify `tests/test_organizations.py` covers a first read, an unchanged file (the loader is not called), a changed file and an invalid file that keeps the old list.
- [x] 4.2 Make `run_command` call `current()` before the mask check and map its error to a tool error. Verify `tests/test_mcp.py` covers "New mask without a restart", "Removed mask" and "Invalid file after start", and the README says that a changed `allowed_commands` needs no restart.

## 5. Integration

- [x] 5.1 Run `docker compose --profile check run --rm check` and the e2e stack. Verify ruff, mypy, pytest and the e2e tests pass.
