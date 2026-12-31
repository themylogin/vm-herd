# vm-herd

## ⚠️ Maintenance

This is the only section of this file that is not AI slop. The rest is still to be organized.

### 1.1. Updating claude

When Anthropic releases new models:

1. Rebuild the claude-agent-acp archive:
   ```
   cd contrib/claude-agent-acp
   docker run --rm -e DEBIAN_FRONTEND=noninteractive -v "$PWD":/w -w /w node:24-bookworm-slim sh -c \
     'apt-get update && apt-get install -y --no-install-recommends ansible ca-certificates && ansible-playbook -i localhost, -c local playbook.yml'
   ```
2. Click "Provision again" on each VM.
3. Run `docker compose up -d --build` to update the control codeg.

## 👎 AI slop README

One page with a tab for each organization and, below it, a tab for each VM of the selected organization. The current VM tab shows the codeg workspace of the VM. vm-herd stores the organization and the VM tabs that were last clicked in any browser, and the page opens there after a reload. Pages that are already open keep their tabs. A page reconnects to the backend on its own after a restart and then refreshes its tabs. A menu action while it is disconnected shows "Not connected". A spinner on a tab means that an open codeg tab on that VM is in progress. A green checkmark means that no open codeg tab is in progress. A purple spinner means that a running VM waits for its IP or for its provision run. It replaces the other two icons. An organization tab shows a spinner when one of its VMs does. The organization tabs start with a "Control" tab, which shows the [control codeg](#control-codeg). To rename a VM tab, double-click it, or right-click it and choose "Rename". The right end of the VM tabs shows the IP of the current VM. The right-click menu starts with the IP line. Then come "Mount" or "Mounted", "Start" or "Stop", the provision item, "Rename" and a red "Delete", in this order. Drag an organization tab or a VM tab sideways along its row; the other tabs move aside while you hold the button. A drag does not select the tab. Every open page follows, and the order stays after a restart.

The `+` button at the right end of the VM tabs adds a VM. It asks for a name, a template, the CPUs, the memory in GB, the number of disks and the disk size in GB. While vm-herd-vm copies the disks, the form is locked and a spinner replaces "Create". In a `cattle` organization the name is prefilled, in the style of Docker container names. The templates are the [vm-herd-vm](../vm-herd-vm) templates whose name matches the organization `template` glob. The chosen template fills the four size fields. The VM gets the work directory `DATA_DIR/workdir/<organization>/<name>`. In an organization with `overlay.shared`, vm-herd-fs then binds the shared entries into it. Then vm-herd-vm creates the machine `<organization>-<name>` from the template. A name that another VM of the organization has creates nothing. When the bind or vm-herd-vm fails, the VM is removed again and the dialog shows the error. After the machine exists and a pet VM is mounted, vm-herd starts the machine, so the IP lookup and the first provision run follow on their own. When the start fails, the dialog shows the error and the VM stays, stopped; start it from the right-click menu.

A VM whose machine is not running shows a grey "Stopped" icon instead of the spinner or checkmark, and vm-herd does not poll codeg on it. Right-click a stopped VM tab and choose "Start"; right-click a running one and choose "Stop". The tab shows a red spinner until vm-herd-vm answers. After a start, vm-herd asks vm-herd-vm for the IP of the machine every 5 seconds until it has one, and stores it. The first line of the right-click menu shows the IP: a spinner with "Waiting for IP" or with the old IP while vm-herd asks, the IP alone once it is known, or "Unknown IP" when the VM has none. A VM that already runs when vm-herd starts is not asked. vm-herd keeps the states in memory: it reads them from vm-herd-vm on start, again when a page asks for the VM list and the states are older than 5 minutes, and when you click the "Refresh" button at the right end of the organization tabs. The MCP tool `list_vms` reads them from vm-herd-vm on every call. A VM with no machine of that name at vm-herd-vm counts as stopped.

vm-herd shows work directories on the workstation through [vm-herd-fs](../vm-herd-fs). A VM of a `pet` organization is mounted right after its creation at the organization `dst` with `%s` replaced by the name. A VM of a `cattle` organization is mounted on request: right-click its tab and choose "Mount". The mounted VM of a cattle organization shows an orange storage icon after the spinner or checkmark. Its menu shows a green "Mounted" item in place of "Mount". A click on "Mounted" does nothing. The backend reads the mounted VMs from the daemon on start.

The right-click menu of a VM tab starts with its IP. For a `cattle` VM, the machine name follows in parentheses, for example `192.168.3.2 (nasty-cachalot)`. The next line shows the template the VM was created from, for example `TrueNAS-25.10`. A VM created before vm-herd stored templates shows no template line. Rename a `cattle` VM tab with "Rename" in that menu or with a double-click. A `pet` VM tab cannot be renamed, because its title is its machine name.

Right-click a VM tab and choose "Delete" to remove a VM. A dialog asks "Delete <title>?"; click "Delete" to go on or "Cancel" to keep the VM. The tab shows a red spinner while vm-herd works through these steps in order: it stops an active provision run, has vm-herd-vm power off and destroy the machine with its disks, unmounts the work directory when vm-herd-fs shows it, removes the shared bind mounts from the work directory, removes the work directory of a `cattle` VM, and deletes the VM from the database. The bind mounts go first, because `rm -rf` through a bind mount deletes the files of the shared store. A `pet` VM keeps its work directory, without the bind mounts. After the unmount, a `dst` without `overlay` is an empty directory, and a `dst` with `overlay` shows only the overlay directories. A step that fails stops the delete, keeps the VM and shows the error; choose "Delete" again when the cause is fixed. Steps that are already done, such as a machine that no longer exists, do not fail. The tab disappears in every open browser.

When an action from the right-click menu, "Refresh" or "Provision again" fails, a dialog titled "Error" shows the message.

When a started VM gets its IP and was never provisioned, vm-herd provisions it. It runs the Ansible playbook in `ansible/` against the VM as `root` with the SSH key from `.env`. A VM that just booted often refuses SSH for a while, so the playbook first tries to connect every 2 seconds for up to 300 seconds. When no connection succeeds in that time, the run fails. Then the playbook adds the key `CONTROL_CODEG_DATA_DIR/.ssh/id_rsa.pub` to `/root/.ssh/authorized_keys` of the VM, so the control codeg can log in. Then it sets the hostname of a `pet` VM to the VM name; a `cattle` VM keeps its hostname. Then the playbook puts NFS mounts into `/etc/fstab` of the VM: the work directory of the VM at the template `workdir`, `CLAUDE_DIR` at `/root/.claude`, and each entry of the organization `mounts`, with `ro` for a `readonly` entry. systemd mounts them on first access, so a workstation that is down at boot delays the mount and does not block the boot. One quirk: a VM with `/usr/lib/systemd/system/middlewared.service` gets no fstab lines. The TrueNAS middleware regenerates `/etc/fstab` when it starts, so the playbook writes systemd mount units into `/etc/systemd/system` instead. The middleware also reads the work directory before it brings up the network, and a mount on first access blocks that read until the network is up, which never happens. So on such a VM every mount is a plain mount that starts after `middlewared.service`, and before that the directories are empty. Then the playbook sets the timezone of the VM to `TZ` with `timedatectl`. The TrueNAS middleware rewrites `/etc/localtime` at every boot, so on a VM with `middlewared.service` the playbook stores the zone in the middleware settings instead. Chats that already run keep the old zone; new chats use the new one. After a change of `TZ`, a VM gets the new zone with "Provision again". Then the playbook unpacks `contrib/codeg/codeg.tar` and `contrib/claude-agent-acp/claude-agent-acp.tar` at `/` on the VM. It writes `/etc/claude-code/managed-settings.json` with `permissions.defaultMode` set to `bypassPermissions`, so a new codeg chat starts in "Bypass permissions". The same file gets the `claude_env` of the organization as its `env`. Your browser remembers the mode you last picked on a VM, and that pick wins for later chats on that VM. Then it installs `codeg-server.service`, which runs `/opt/codeg/codeg-server` with `CODEG_BEARER` as its token, starts at boot and restarts after a crash. codeg puts the dev servers of its built-in browser on ports 3082 to 3091 of the VM. Then the playbook copies `contrib/caddy/caddy` to `/usr/local/bin/caddy` and installs `codeg-caddy.service`. Caddy listens on port 3081 of the VM and forwards each request to codeg on port 3080. It replaces the `Authorization` header with `CODEG_BEARER`, so the VM tab opens the workspace without a token prompt. It answers 403 when `Host` is not `localhost` or an IPv4 address, so a DNS name that points to the VM does not get in. It also answers 403 when `Origin` is present and is not `http://<Host>`, so a page on another site cannot use codeg. Any device that reaches port 3081 of a VM uses codeg without the token. The backend and the playbook still call port 3080 with the token. Caddy starts at boot and restarts after a crash. Finally the playbook sets up the codeg workspace through the codeg API on the VM: it waits until `/api/health` answers, opens the work directory as a codeg folder, sets the environment of the `claude_code` agent (`CLAUDE_CODE_ATTRIBUTION_HEADER=0`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, `CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS=1`, `IS_SANDBOX=1`) and lets codeg detect the installed claude-agent-acp version. Each of these steps runs only when codeg does not hold the value yet. While the run is active, the right-click menu of the VM shows a spinner with "Provisioning". Afterwards it shows a green checkmark with "Provisioned" or a red cross with "Provision failed". Click the item to see the output of the run in a dialog. The dialog has a "Close" button and a "Provision again" button that runs the playbook once more. vm-herd stores the state and the output of the last run in the database. A VM that was never provisioned has no item, and a stopped VM has no item either. A later start of a provisioned VM does not run the playbook again. When codeg on a VM answers again after it was down, for example after a boot or after the first provision, the page reloads the codeg frame of that VM.

## Run

Put these settings in `.env`:

```
CODEG_BEARER=secret
MCP_BEARER=other-secret
GH_TOKEN=ghp_...
DATA_DIR=/home/themylogin/Dev/.vm-herd
VM_HERD_FS_URL=http://192.168.0.10:8742
VM_HERD_VM_URL=http://host.docker.internal:8743
UID=1000
GID=1000
SSH_KEY=/home/themylogin/.ssh/id_rsa
SSH_PUB_KEY=/home/themylogin/.ssh/id_rsa.pub
HOST_IP=192.168.0.3
CLAUDE_DIR=/home/themylogin/Dev/.claude
TZ=Europe/Berlin
CONTROL_CODEG_PORT=3082
CONTROL_CODEG_DATA_DIR=/home/themylogin/Dev/.vm-herd/control-codeg
CONTROL_CODEG_URL=http://192.168.0.3:3082
```

Use your own user and group ids for `UID` and `GID`. The backend, the migration and the seed run as root, so the delete of a VM removes the files that the VM's `root` wrote into its work directory. A new work directory, `workdir/<organization>` and `workdir` get the owner `UID`/`GID`. The database belongs to root. Every vm-herd-fs mount shows its files as this user and group. `SSH_KEY` and `SSH_PUB_KEY` are the key pair that opens `root` on the VMs. Compose mounts both files read-only into the backend. `HOST_IP` is the address of this machine as the VMs see it. `CLAUDE_DIR` is an absolute path on this machine; the VMs mount it at `/root/.claude`. `TZ` is the timezone of the VMs, as a name such as `Europe/Berlin`. `timedatectl show -p Timezone --value` prints the zone of this machine. The backend log times use `TZ` too. `MCP_BEARER` is the token of the MCP server. `GH_TOKEN` is a GitHub token; `gh` in the backend uses it for the `run_command` tool. `push_branch` pushes with `SSH_KEY`, so register that key with your git hosts. Export `DATA_DIR` and `CLAUDE_DIR` over NFS to the VM network yourself; vm-herd does not do that.

`contrib/` holds the software that provisioning installs on a VM: `codeg/codeg.tar` with `/opt/codeg`, and `claude-agent-acp/claude-agent-acp.tar` with `/opt/claude-agent-acp` and `/usr/local/bin/claude-agent-acp`. Both archives hold their members under `opt/` and `usr/`, so they unpack at `/`. git ignores them. Compose mounts `contrib` read-only into the backend. Each run copies both archives, about 620 MB, to the VM before it compares them with the installed files. To rebuild an archive, run its playbook from its directory against a VM that has the software installed; the playbook fetches the archive back into the current directory:

```
cd contrib/codeg && ansible-playbook -i 192.168.0.42, -u root playbook.yml
cd contrib/claude-agent-acp && ansible-playbook -i 192.168.0.42, -u root playbook.yml
```

`contrib/caddy/caddy` is the single Caddy binary that runs in front of codeg on each VM. git ignores it too. A run copies it to the VM only when it differs from the installed file. To get it, run from the repository directory:

```
curl -fsSL https://github.com/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_amd64.tar.gz | tar -xz -C contrib/caddy caddy
```

`DATA_DIR` is an absolute path. It must be the same path on this machine and on the host of vm-herd-fs, because the backend sends `DATA_DIR/workdir/<organization>/<name>` to the daemon as the directory to mount. `DATA_DIR` must not contain a symlink, because vm-herd-fs lists binds with resolved paths, and a delete finds the binds of a VM by its path. The backend does not start with a relative `DATA_DIR`. The data directory holds the database `vm-herd.db`, `config.yaml` and the directory `workdir`. git ignores `./data`. Write `config.yaml` before the first start:

```yaml
organizations:
  truenas:
    title: TrueNAS
    type: cattle
    template: "TrueNAS-*"
    dst: /home/themylogin/Dev/truenas
    mounts:
      - src: /home/themylogin/Dev/.vm-herd/truenas/git
        dst: /root/.config/git
        readonly: true
    overlay:
      individual:
        src: /home/themylogin/Dev/.vm-herd/truenas/overlay
        directories: [".idea"]
      shared:
        src: /home/themylogin/Dev/truenas-skills
      fallback:
        src: /home/themylogin/Dev/.vm-herd/truenas-fallback
    claude_env:
      ANTHROPIC_MODEL: claude-opus-5-5
      MAX_THINKING_TOKENS: "8000"
  personal:
    title: Personal
    type: pet
    template: Ubuntu-CLI
    dst: /home/themylogin/Dev/%s
```

Each organization needs `title`, `type` (`cattle` or `pet`), `template` and `dst`. `template` is a glob over the vm-herd-vm template names: `*` matches any text, `?` one character. `dst` is an absolute path, and the `dst` of a `pet` contains `%s`. The backend checks the file on start and does not start when it is invalid. On each start, it adds new organizations to the database and updates their title, type, template, dst and overlay. The database keeps the order of the tabs: a new organization goes after the last one, in file order, and a move in the file does not move a known organization. Drag the tabs to change the order. An organization that you remove from the file stays in the database.

A `cattle` organization can have an `overlay`; the [vm-herd-fs README](../vm-herd-fs/README.md) describes the calls. `individual` keeps IDE directories such as `.idea` for each project, so they stay when you mount another VM. Its `src` and `directories` are required. vm-herd sends `individual` as the `overlay` of every mount of that organization. `shared` holds entries that every VM gets, such as skills. vm-herd binds its `src` into the work directory of each new VM, so the VM and the mounted view show its entries. A VM that exists before you add an entry to `shared` does not show that entry. `fallback` holds entries such as `.git` for projects that lack them. vm-herd sends it as the `fallback` of every mount of that organization. Each entry of its `src` then shows read-only in every project of the mounted view that has no entry of that name. This keeps the Git roots of the IDE. It needs a vm-herd-fs that accepts the `fallback` param of `mount`. Each member is optional. Every `src` is an absolute path on the host of vm-herd-fs and must exist before the first mount or VM creation; vm-herd does not create it. A `pet` organization can have only `shared`; vm-herd binds it into the work directory of each new pet VM, before vm-herd-vm creates the machine.

Any organization can have `mounts`. Each entry mounts the directory `src` of this machine over NFS at `dst` on every VM of the organization. `src` and `dst` are absolute paths, and two entries cannot have the same `dst`. `readonly: true` mounts the directory read-only; the default is `false`. The example gives every TrueNAS VM the git config of `.vm-herd/truenas/git` at `/root/.config/git`. Export each `src` over NFS to the VM network yourself, as you do for `CLAUDE_DIR`. A provision run adds the mounts, so a changed list reaches a provisioned VM only after "Provision again". A run does not remove an entry that you delete from the file. After a change of `readonly`, reboot the VM.

Any organization can have `claude_env`. It adds environment variables to Claude Code on every VM of the organization. The playbook writes them as the `env` of `/etc/claude-code/managed-settings.json` on the VM, not into the shared `CLAUDE_DIR`. Managed settings beat every other Claude Code setting, so a key in `claude_env` beats the same key in the `env` of the shared `~/.claude/settings.json`. Each key is a variable name, and each value is a string, so quote a number. A key with the name of a fixed variable, such as `IS_SANDBOX`, replaces the fixed value. A key also beats the codeg model picker: with `ANTHROPIC_MODEL` in `claude_env`, the model that you pick in a chat has no effect. codeg itself does not see these variables, so its settings page does not show them. Each provision run reads `claude_env` from the file when it starts, so a change needs no restart. It reaches a provisioned VM after "Provision again". A key that you delete from the file disappears from the managed settings file at that run. A new chat sees the change. When the file is invalid at the start of a run, the run fails and its output names the error. A running chat keeps its old environment. The control codeg gets the fixed variables only. The managed settings file holds the values in plain text, and every user of the VM can read it, so do not put secrets there.

`allowed_commands` is an optional top-level list of command masks for the MCP tool `run_command`:

```yaml
allowed_commands:
  - gh pr list --repo truenas/*
  - gh pr view * --repo truenas/* --comments
  - gh pr ready * --repo truenas/*
```

Each mask splits into tokens like a shell line, so quote a token that holds a space. A command matches a mask when it has as many arguments as the mask has tokens, and each argument matches its token. A token without `*` matches only the same text. A `*` matches any text, but never an argument that starts with `-`. So `gh pr view --web --repo truenas/middleware --comments` does not match the second mask. The backend does not start when a mask is empty or has an unbalanced quote. Without the key, `run_command` allows nothing. Before each run, the backend reads the file again when its size or modification time changed, so a new mask needs no restart. An invalid file then gives a tool error, and the last valid list stays. The organizations still change only on a restart.

`allowed_repos` is an optional top-level list of remote URL masks for the MCP tool `push_branch`:

```yaml
allowed_repos:
  - git@github.com:truenas/*
  - git@github.com:iXsystems/*
```

A URL matches a mask when it equals it, with each `*` standing for one path segment: any text without `/` that does not start with `-`. So `git@github.com:truenas/*` matches `git@github.com:truenas/middleware.git` and not `git@github.com:truenas/../evil/x.git`. Any host works, not only GitHub. The backend rereads the file before each push, like `allowed_commands`. Without the key, `push_branch` allows nothing.

The daemon mounts only directories that exist. A VM from the seed has no work directory. Create it by hand before you mount that VM, for example `DATA_DIR/workdir/truenas/192.168.0.254`. A pet `dst` must exist too until vm-herd-fs creates it.

Start the stack. The page is on http://localhost:3081/.

```
docker compose up -d --build
```

Add the dev VMs: `192.168.0.254` to `truenas` and `192.168.0.198` to `personal`. Run this once, because each run adds the rows again. These VMs show as stopped until vm-herd-vm knows machines named `truenas-192.168.0.254` and `personal-192.168.0.198`.

```
docker compose --profile dev run --rm seed
```

## Build the Ubuntu template

One command builds the vm-herd-vm template `Ubuntu-CLI` from the Ubuntu 26.04 server ISO:

```
docker compose run --rm backend python -m vm_herd.contrib.create_ubuntu_template Ubuntu-CLI
```

The command stops at once when vm-herd-vm already lists a template with that name. To rebuild a template, remove its directory under the `vm.templates` directory of vm-herd-vm, for example `Templates/Ubuntu-CLI`, and run the command again.

The command downloads `ubuntu-26.04.1-live-server-amd64.iso` into `DATA_DIR/cache` when it is not there and checks its SHA-256. Next to it, it writes `ubuntu-26.04.1-live-server-amd64-remaster-v1.iso` once: the Ubuntu ISO with an autoinstall file and `autoinstall` on the kernel line. The autoinstall installs the minimal server on one disk, sets the hostname `ubuntu`, gives `root` the key `SSH_PUB_KEY` as its only login, and powers the machine off at the end. The remaster holds that key, so delete the remaster file after you change `SSH_PUB_KEY`. A new version of the remaster recipe gets a new suffix, and the old file stays until you remove it.

Then the command creates the machine `template-build-Ubuntu-CLI` from the `vm` block of `contrib/ubuntu/template.yaml` with the remaster as its DVD, starts it and waits until the installer powers it off. It ejects the DVD, starts the machine again, waits for its IP and for SSH, and runs `contrib/ubuntu/playbook.yml` against it as `root`; the output of the run goes to your terminal. Then it empties `/etc/machine-id` on the machine, so every clone gets its own machine id and its own DHCP lease, and powers it off. Finally vm-herd-vm saves the disk as the template `Ubuntu-CLI` with the content of `contrib/ubuntu/template.yaml`, and the command destroys the build machine. A failed step ends the command with a message and leaves the machine for inspection; the next run destroys it first.

## MCP server

The backend serves an MCP server over streamable HTTP at `http://localhost:3081/mcp`. Agents on the VMs reach it at `http://HOST_IP:3081/mcp`. Every request must carry `Authorization: Bearer <MCP_BEARER>`. A request without this header gets `401`.

The server offers these tools:

- `list_organizations()`: the organizations, with `id`, `name`, `title`, `type` and `template`.
- `list_templates(organization_id)`: the templates of an organization, with their default sizes.
- `list_vms(organization_id?)`: the VMs with their current running state, read from vm-herd-vm on each call, of one organization when you give `organization_id`.
- `create_vm(organization_id, name, template, cpus, memory, disks, disk_size)`: does what the `+` button does. `memory` is in MB, `disk_size` in GB.
- `list_sessions(vm_id)`: the codeg conversations in the open tabs of a VM, in tab order.
- `create_session(vm_id, prompt, model?, effort?)`: starts a `claude_code` agent in the work directory of the VM, sends it the prompt and opens an inactive codeg tab for it after the other tabs. It returns the session id at once.
- `get_session_status(vm_id, session_id)`: tells whether the agent works, waits for a permission, or is idle.
- `wait_for_session(vm_id, session_id, timeout_seconds?)`: waits until the session is idle or waits for a permission. The default timeout is 120 seconds, the maximum is 300. Call it again while `timed_out` is `true`.
- `read_message(vm_id, session_id, index)`: one message of the session. `index` starts at 0. `message_count` tells how many messages exist.
- `send_message(vm_id, session_id, text)`: sends a further prompt to the session.
- `set_session_options(vm_id, session_id, model?, effort?)`: changes the model or the effort of the session.
- `run_command(organization, vm_name, command, cwd?)`: runs `command`, a list of arguments, and returns `returncode`, `stdout` and `stderr`. The command must match a mask of `allowed_commands`; otherwise the error lists the masks. `cwd` is a path inside the VM, at or below the template `workdir`; omitted means the `workdir`. The command runs in the backend container, in `DATA_DIR/workdir/<organization>/<vm_name>` plus the rest of `cwd`, so the VM does not need to run. A `cwd` outside the `workdir` is an error that names the `workdir`. A command that runs longer than 120 seconds is killed and gives an error.
- `push_branch(organization, vm_name, path, branch, remote?, remote_branch?, force?)`: pushes `branch` of the git repository at `path` inside the VM to the URL of `remote` (default `origin`), as `remote_branch` (default `branch`). `force` adds `--force`. It returns `commit` and `output`. The backend reads the URL from `.git/config` of the repository and checks it against `allowed_repos`; otherwise the error lists the masks. The push never runs git inside the repository: the backend fetches the branch into a scratch repository of its own and pushes from there. Hooks, `core.fsmonitor`, credential helpers and `insteadOf` rules of the repository have no effect. The push uses `SSH_KEY`. SSH trusts a new host on first use and stores its key in `DATA_DIR/known_hosts`; a changed key later fails. A push that runs longer than 300 seconds is killed and gives an error.

`model` is one of `opus`, `fable`, `sonnet` and `haiku`. `effort` is one of `low`, `medium`, `high`, `xhigh` and `max`. Each session runs in "Bypass permissions".

A session is idle when its turn ended and no tool call of the agent runs. A background task of the agent can wake the agent again later, and then the session is no longer idle. vm-herd cannot see such a task while it runs. Tell a session agent to wait for its background tasks before it reports that it is done.

## Control codeg

The control codeg runs codeg on this machine, so one agent can control the VMs. Its workspace is on `http://localhost:CONTROL_CODEG_PORT/`, and it asks for no token there. Its token is `CODEG_BEARER`. The image holds the same `contrib/` archives as the VMs. Rebuild it with `docker compose up -d --build` after you replace an archive.

Two services make up the control codeg. `control-codeg-backend` runs codeg and publishes no port. `control-codeg` is an nginx with two ports. Compose publishes `CONTROL_CODEG_PORT` on its port 3081. There nginx forwards every request, WebSockets included, to codeg and replaces the `Authorization` header with `CODEG_BEARER`. It answers 403 when `Host` is not `localhost` or an IPv4 address, or when `Origin` is present and is not `http://<Host>`, as Caddy on a VM does. So `CONTROL_CODEG_URL` must use an IP address or `localhost`. Any device that reaches `CONTROL_CODEG_PORT` uses codeg without the token. nginx also listens on port 3080 in the Compose network and forwards each request there unchanged, so codeg checks the token of the backend and of `control-codeg-setup`. The image build puts `CODEG_BEARER` into a quoted line of the nginx configuration, so the token must not contain `"`, `\` or `$`. After a change of `CODEG_BEARER`, run `docker compose up -d --build`. codeg, the nginx and the backend share the internal Docker network `control-codeg`, so the MCP server and the polling of the backend work on it. codeg reaches everything else through one more network, `control-codeg-outside`. In `compose.yaml` it is a plain bridge network, so the traffic leaves through this machine.

The "Control" tab opens the control codeg in vm-herd. It is the first of the organization tabs. While it is selected, the page shows no VM tabs and shows `CONTROL_CODEG_URL/workspace` in a frame. `CONTROL_CODEG_URL` is the address of the control codeg as your browser sees it. A switch to an organization and back does not reload the frame. The tab shows the same spinner and green checkmark as a VM tab. The backend gets this state from `http://control-codeg:3080` in the Compose network, not from `CONTROL_CODEG_URL`. The Control tab has no right-click menu, and you cannot drag it or move an organization tab before it. vm-herd does not store a click on it, so a reload opens the last organization you clicked.

Compose mounts `CONTROL_CODEG_DATA_DIR` at `/root` in the container. The codeg database, `/root/.claude.json` and every other file of `root` stay there after a rebuild. Compose mounts `CLAUDE_DIR` at `/root/.claude`, as the VMs do, so the control codeg shares the login and the history of the VM agents. Docker creates an empty root-owned `.claude` directory in `CONTROL_CODEG_DATA_DIR` for this mount.

Put the SSH key pair of the control codeg into `CONTROL_CODEG_DATA_DIR/.ssh`: `id_rsa` with mode `0600` and `id_rsa.pub`. Compose mounts this directory read-only into the backend, and each provision run authorizes `id_rsa.pub` for `root` on the VM. A provision run fails while `id_rsa.pub` is missing. A VM that was provisioned before you added the key gets it only after "Provision again". Then the agent can run `ssh root@<VM IP>`. The agent does not know the host keys of the VMs; tell it to pass `-o StrictHostKeyChecking=accept-new`.

On each start, the container registers the MCP server of vm-herd for Claude Code under the name `vm-herd`, with `MCP_BEARER` as its token. A chat in the control codeg has the tools of the [MCP server](#mcp-server). New chats start in "Bypass permissions". After each `docker compose up`, the one-shot service `control-codeg-setup` sets the `claude_code` environment and the installed version in the control codeg, as the playbook does on a VM.

Do not add MCP servers in the codeg settings page. codeg then also writes `enabledPlugins` into `CLAUDE_DIR/settings.json`, and every VM sees it. This also applies to the codeg of each VM.

### Isolate the control codeg from your LAN

By default, the agents of the control codeg reach every network that this machine reaches. To isolate them from your LAN, redefine `control-codeg-outside` in `compose.override.yaml`. This example puts codeg into VLAN 30 of the interface `enp3s0`, so the router of the VLAN decides what the agents reach. The two extra services give the agents a way back to a few hosts:

```yaml
services:
  control-codeg-backend:
    networks:
      control-codeg-outside:
        ipv4_address: 192.168.30.20

  control-codeg-host:
    image: alpine/socat:latest
    command: ["tcp-listen:8742,fork,reuseaddr", "tcp-connect:host.docker.internal:8742"]
    extra_hosts:
      - "host.docker.internal:host-gateway"
    networks:
      control-codeg:
        aliases: [host.docker.internal]
      default: {}
    restart: unless-stopped

  control-codeg-proxy:
    image: ubuntu/squid:latest
    user: proxy
    entrypoint:
      - sh
      - -c
      - |
        cat > /tmp/squid.conf <<'EOF'
        http_port 3128
        acl lan dstdomain jenkins.example.com
        http_access allow lan
        http_access deny all
        cache deny all
        access_log stdio:/dev/stdout
        cache_log stdio:/dev/stderr
        pid_filename none
        EOF
        exec squid -N -f /tmp/squid.conf
    networks: [control-codeg, default]
    restart: unless-stopped

networks:
  control-codeg-outside:
    driver: ipvlan
    driver_opts:
      parent: enp3s0.30
      ipvlan_mode: l2
    ipam:
      config:
        - subnet: 192.168.30.0/24
          gateway: 192.168.30.1
```

`control-codeg-outside` becomes an ipvlan network, and the default route of codeg goes through the gateway of the VLAN. Docker gives an ipvlan container no DHCP lease, so pick an address that the DHCP server of the VLAN does not hand out. Use ipvlan, not macvlan, when VMs of this machine are bridged onto the same parent: a macvlan container has its own MAC address, and the frames of these VMs never reach it. The VMs must be reachable from the VLAN for `ssh`.

An ipvlan container cannot reach this machine through the parent interface. `control-codeg-host` forwards one port of this machine, here 8742 of vm-herd-fs, to codeg. It answers to the name `host.docker.internal` on the internal network, so codeg uses `host.docker.internal:8742`. Every other port of this machine stays closed to codeg. Add a service like this for each port that codeg needs.

`control-codeg-proxy` lets codeg reach some hosts through your main LAN, such as a Jenkins server behind the VPN of this machine. It allows only the hosts in the `dstdomain` line and refuses every other request with status 403. Add more names to that line, separated by spaces. codeg does not use the proxy by itself. Set the proxy in the client, for example `curl -x http://control-codeg-proxy:3128 https://jenkins.example.com/`. `docker compose logs control-codeg-proxy` shows each request, with `TCP_DENIED` for a refused one.

Docker does not change the driver of an existing network, so run `docker compose down` before the first `docker compose up` with the new override. Docker Compose for Docker 24 does not accept `content` in `configs`, so the Squid config sits in the entrypoint.

## Check

Run ruff, mypy and the unit tests:

```
docker compose --profile check run --rm --build check
```

Run the browser tests against three fake codeg VMs, a fake vm-herd-fs daemon and a fake vm-herd-vm daemon in the organizations of `tests/e2e/config.yaml`. Then remove the e2e stack, because the next run seeds its database again.

```
docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e
docker compose -f compose.yaml -f compose.e2e.yaml down -v
```

## New codeg version

`vm_herd/codeg.py`, `ansible/codeg-agent.yml` and the folder tasks at the end of `ansible/playbook.yml` are the only code that calls codeg. Both target codeg 0.42.0. For a new version:

1. Record the responses of `list_opened_tabs` and `list_all_conversations` into a new `tests/codeg_<version>/` directory.
2. Point `tests/test_codeg.py` to it and adapt `vm_herd/codeg.py`.
3. Run the check command.
4. On a VM with the new codeg, call `health`, `list_open_folder_details` and `acp_list_agents` with `curl` and adapt the playbook tasks to the fields they return.
5. On that VM, open a new `claude_code` chat in a private browser window and check that the mode picker shows "Bypass permissions".
6. Check that the `claude` path in `control-codeg/start.sh` exists in the new `claude-agent-acp.tar`, and run `docker compose up -d --build`. `docker compose logs control-codeg-backend` must show "Added HTTP MCP server vm-herd".
