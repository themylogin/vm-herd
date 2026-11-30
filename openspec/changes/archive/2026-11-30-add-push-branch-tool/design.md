# Design

## Context

See proposal.md - Why. `run_command` in `vm_herd/mcp.py` resolves a VM path to `context.workdir/<org>/<vm>/<rest>` and reloads `config.yaml` through `AllowedCommands.current()`. `Context.ansible.ssh_key` is `/ssh/id_rsa`, which Compose mounts read-only and Ansible uses as root. `/data` is `DATA_DIR` in the container. The `runtime` image has `git` and `openssh-client`; the `dev` image, which `test` and `e2e` build on, has neither. The backend process runs as root; the agent's repository on the NFS share may belong to another uid.

## Goals / Non-Goals

**Goals:**
- No program from the agent's repository runs in the backend, whatever `.git` contains.
- The destination URL is a literal that passed a mask; no git config rewrites it.
- A real `git push` with the key the operator already trusts.

**Non-Goals:**
- Tags, several branches per call, or deleting remote branches.
- Worktrees and `.git` files. The directory must hold a `.git` directory.
- Pinned host keys. The operator asked for trust on first use.
- Moving `run_command` out of the repository directory. `gh --repo` runs no hooks and no `fsmonitor`; the risk is in git itself.

## Decisions

### One reloading config object

`AllowedCommands` becomes `LiveConfig` with `current()` returning the whole `Config`. `Context.config` replaces `Context.allowed_commands`. `run_command` reads `.allowed_commands`, `push_branch` reads `.allowed_repos`. One stat, one reload path, one set of tests. `Config.allowed_repos: list[str] = []`, each entry `min_length=1`.

### URL mask: `*` is one path segment

`matches_url(mask, url)`: split the mask at `*`, escape the parts, join with `[^/]*`, and `fullmatch`. Then every text a `*` matched must not start with `-`. `truenas/*` therefore matches `middleware.git` and not `../evil/x.git`. This differs from the command masks, where `*` may contain `/`, so it is a second function, not a flag on `matches`.

### Read the remote URL with `git config --file`

`git config --file <dir>/.git/config --get remote.<remote>.url`. `--file` reads only that file: no repository discovery, so no ownership check and no `includeIf`. `include.path` can pull in another file, but git only parses it as config; nothing runs. `url.*.insteadOf` applies at transport time in the repository that pushes, which is the scratch repository, so the literal value is what the push uses. `remote` must match `[A-Za-z0-9._-]+` and not start with `-`, so it cannot become an option.

Alternative: parse `.git/config` in Python. Rejected: git's quoting and include rules are easy to get subtly wrong.

### Scratch repository, two git calls

A `tempfile.mkdtemp()` under `/tmp`, `git init -q --bare`, then:

1. Fetch: `git -C <scratch> -c protocol.allow=never -c protocol.file.allow=always fetch -q --no-tags --upload-pack "git -c safe.directory=* upload-pack" -- file://<quoted dir> refs/heads/<branch>`. The `file://` form makes git spawn `git-upload-pack` in the agent's repository. upload-pack runs no hooks, and its only command option, `uploadpack.packObjectsHook`, is honored from protected config only, never from `.git/config`. The file transport strips `-c` settings from the environment of upload-pack, so `safe.directory=*` goes on the `--upload-pack` command line instead. There it counts as protected config, applies to that one process, and lets it open a repository of another uid; this is the ownership answer. `FETCH_HEAD` then holds the commit; `git rev-parse FETCH_HEAD` gives `commit`.
2. Push: `git -C <scratch> -c protocol.allow=never -c protocol.ssh.allow=always -c protocol.https.allow=always push [--force] -- <url> FETCH_HEAD:refs/heads/<remote_branch>`. `ext::`, `file://`, plain paths and `git://` are refused by the protocol allow list.

Both steps get a minimal environment: `PATH`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_TERMINAL_PROMPT=0`, `HOME=/nonexistent`. The push adds `GIT_SSH_COMMAND=ssh -i <ssh_key> -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=<known_hosts>`. `GH_TOKEN` is not passed. The scratch directory is removed in `finally`.

`known_hosts` is `/data/known_hosts`, passed as `KNOWN_HOSTS_PATH` from the Dockerfile like the other `*_PATH` values, into `create_app` and `Context.known_hosts`. OpenSSH as root reads another user's 0600 key; its permission check only rejects a key the current user owns with mode wider than 0600.

### Branch names

`branch` and `remote_branch` must not start with `-` and must pass `git check-ref-format refs/heads/<name>`. The error names the value.

### Protocol allow list as a parameter

`create_mcp(..., push_protocols=("ssh", "https"))`. Tests pass `("file",)` and push into bare repositories under `tmp_path`; the `ext::` scenario shows the list still blocks other protocols. Without this seam the tests would need an sshd.

### git in the test image

The `dev` stage installs `git`. Tests build real repositories with `git init`, `git commit`, hooks and `core.fsmonitor`, and run as root in the container, so the ownership scenario can `chown -R 1000` the repository.

## Risks / Trade-offs

- [`safe.directory=*` disables git's ownership check for upload-pack] → It is the only program that opens the agent's repository, and it takes no commands from repository config. Every other git call runs in the scratch repository or with `--file`.
- [Trust on first use: the first push to a host accepts whatever key answers] → The operator chose this. A changed key later fails with the usual OpenSSH message, and the README names `DATA_DIR/known_hosts`.
- [A fetch over NFS of a large repository copies every object the branch needs into `/tmp`] → The push needs them anyway; the scratch directory goes away after the call. The 300-second timeout covers both steps together.
- [The SSH scenarios have no automated test] → Verified by hand against a dev VM and a real remote; the task says so.
