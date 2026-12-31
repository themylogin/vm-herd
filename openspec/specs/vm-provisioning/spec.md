# vm-provisioning Specification

## Purpose

Defines how vm-herd configures a booted VM over SSH with Ansible: the host settings it needs, when a run starts, what the playbook does on the VM, and how the state and the output of a run are kept.

## Requirements

### Requirement: Host settings for provisioning
`.env` SHALL require `HOST_IP`, `CLAUDE_DIR`, `SSH_KEY`, `SSH_PUB_KEY` and `TZ`. `HOST_IP` is the address of the workstation as the VMs see it. `CLAUDE_DIR` is an absolute path on the workstation. `SSH_KEY` and `SSH_PUB_KEY` are the paths of the private and the public key on the workstation. `TZ` is the IANA name of the timezone for the VMs, for example `Europe/Berlin`. Compose SHALL pass `TZ` to the backend container. Compose SHALL mount both key files read-only into the backend container. Compose SHALL also mount the directory `CONTROL_CODEG_DATA_DIR/.ssh` read-only at `/ssh/control-codeg`.

#### Scenario: HOST_IP missing
- **WHEN** `.env` has no `HOST_IP` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `HOST_IP`

#### Scenario: CLAUDE_DIR missing
- **WHEN** `.env` has no `CLAUDE_DIR` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `CLAUDE_DIR`

#### Scenario: TZ missing
- **WHEN** `.env` has no `TZ` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `TZ`

#### Scenario: Key mounted
- **GIVEN** `.env` has `SSH_KEY=/home/themylogin/.ssh/id_rsa` and `SSH_PUB_KEY=/home/themylogin/.ssh/id_rsa.pub`
- **WHEN** the backend container runs
- **THEN** it reads the private key at `/ssh/id_rsa` and the public key at `/ssh/id_rsa.pub`, and cannot write them

#### Scenario: Control codeg key mounted
- **GIVEN** `.env` has `CONTROL_CODEG_DATA_DIR=/home/themylogin/Dev/.vm-herd/control-codeg`
- **AND** `/home/themylogin/Dev/.vm-herd/control-codeg/.ssh/id_rsa.pub` exists
- **WHEN** the backend container runs
- **THEN** it reads that key at `/ssh/control-codeg/id_rsa.pub` and cannot write it

### Requirement: Backend user
`.env` SHALL require `UID` and `GID`. The backend, the migration and the seed processes SHALL run as root in their containers. Each directory that the creation of a VM adds under `DATA_DIR` SHALL belong to `UID` and `GID`. The work directory of the new VM SHALL belong to them too. The database file SHALL have no fixed owner.

#### Scenario: UID missing
- **WHEN** `.env` has no `UID` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `UID`

#### Scenario: Work directory owner
- **GIVEN** `.env` has `UID=1000` and `GID=1000`
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** `DATA_DIR/workdir/truenas/suspicious-cartwright` belongs to user 1000 and group 1000 on the workstation

#### Scenario: First VM of the data directory
- **GIVEN** `.env` has `UID=1000` and `GID=1000`, and `DATA_DIR/workdir` does not exist
- **WHEN** the user creates the VM `suspicious-cartwright` in `truenas`
- **THEN** `DATA_DIR/workdir` and `DATA_DIR/workdir/truenas` belong to user 1000 and group 1000 on the workstation

#### Scenario: Processes run as root
- **WHEN** the backend, the migration or the seed container runs
- **THEN** its process has user id 0

### Requirement: Playbook in the image
The repository SHALL hold an `ansible` directory with the playbook `playbook.yml`. The backend image SHALL hold a copy of this directory and the `ansible-playbook` program.

#### Scenario: Image content
- **WHEN** the backend image is built
- **THEN** `ansible-playbook --version` succeeds in the container
- **AND** `/app/ansible/playbook.yml` exists in the container

### Requirement: Run after the first IP
When the IP resolution of a VM stores an address and the VM has no provision state, the backend SHALL start a provision run for that VM. A VM with a provision state SHALL get no run from the IP resolution.

#### Scenario: New VM gets its IP
- **GIVEN** the VM `box` of `truenas` was never provisioned and the user started it
- **WHEN** the daemon answers `vm_ip` for `truenas-box` with `192.168.0.42`
- **THEN** the backend starts a provision run for `box` against `192.168.0.42`

#### Scenario: Provisioned VM starts again
- **GIVEN** the VM `box` has the provision state `done` and the user starts it
- **WHEN** the daemon answers `vm_ip` with `192.168.0.42`
- **THEN** the backend starts no provision run

#### Scenario: Failed VM starts again
- **GIVEN** the VM `box` has the provision state `failed` and the user starts it
- **WHEN** the daemon answers `vm_ip` with `192.168.0.42`
- **THEN** the backend starts no provision run

### Requirement: Run on request
On request, the backend SHALL start a provision run for a VM that has an `ip` and no active run. A request for a VM without `ip` or with an active run SHALL fail with a message that names the cause.

#### Scenario: Provision again
- **GIVEN** the VM `box` has `ip` `192.168.0.42` and the provision state `failed`
- **WHEN** the user requests a run
- **THEN** the backend starts a provision run against `192.168.0.42`

#### Scenario: No IP
- **GIVEN** the VM `box` has `ip` `null`
- **WHEN** the user requests a run
- **THEN** the request fails with a message that says the VM has no IP

#### Scenario: Run active
- **GIVEN** the VM `box` has the provision state `running`
- **WHEN** the user requests a run
- **THEN** the request fails with a message that says a run is active

### Requirement: Playbook command
A run SHALL execute the image playbook against the `ip` of the VM as user `root` with the private key at `/ssh/id_rsa`. The run SHALL pass `host_ip` from `HOST_IP`, `workdir_src` as `<DATA_DIR>/workdir/<organization name>/<VM name>`, `workdir` from the VM row, `claude_dir` from `CLAUDE_DIR`, `ssh_pub_key` as `/ssh/id_rsa.pub`, `mounts` as the stored mounts of the VM's organization, `claude_extra_env` as the `claude_env` of the VM's organization in `config.yaml` at the start of the run, `hostname` as the VM name for a `pet` organization and `null` for a `cattle` one, and `timezone` from `TZ`. The run SHALL not check the host key of the VM and SHALL not warn about the discovered Python interpreter.

#### Scenario: Command for a VM
- **GIVEN** `DATA_DIR` is `/home/themylogin/Dev/.vm-herd/vm-herd`, `HOST_IP` is `192.168.0.3`, `CLAUDE_DIR` is `/home/themylogin/Dev/.claude`, `TZ` is `Europe/Berlin`
- **AND** the VM `box` of `truenas` has `ip` `192.168.0.42` and `workdir` `/root/work`
- **AND** `truenas` has `mounts: [{src: /home/themylogin/Dev/.vm-herd/truenas/git, dst: /root/.config/git, readonly: true}]`
- **AND** `truenas` has `claude_env: {ANTHROPIC_MODEL: claude-opus-5-5}`
- **WHEN** a run starts for `box`
- **THEN** `ansible-playbook` runs with inventory `192.168.0.42,`, user `root`, private key `/ssh/id_rsa`, and the variables `host_ip=192.168.0.3`, `workdir_src=/home/themylogin/Dev/.vm-herd/vm-herd/workdir/truenas/box`, `workdir=/root/work`, `claude_dir=/home/themylogin/Dev/.claude`, `ssh_pub_key=/ssh/id_rsa.pub`, `control_codeg_ssh_pub_key=/ssh/control-codeg/id_rsa.pub`, `mounts=[{"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": true}]`, `claude_extra_env={"ANTHROPIC_MODEL": "claude-opus-5-5"}`, `hostname=null`, `timezone=Europe/Berlin`

#### Scenario: Organization without mounts
- **GIVEN** `personal` has no `mounts`
- **WHEN** a run starts for a VM of `personal`
- **THEN** `ansible-playbook` gets `mounts=[]`

#### Scenario: Organization without claude_env
- **GIVEN** `personal` has no `claude_env`
- **WHEN** a run starts for a VM of `personal`
- **THEN** `ansible-playbook` gets `claude_extra_env={}`

#### Scenario: Pet VM
- **GIVEN** the VM `developer` of the `pet` organization `personal` has `ip` `192.168.0.198`
- **WHEN** a run starts for `developer`
- **THEN** `ansible-playbook` gets `hostname=developer`

#### Scenario: New host key
- **GIVEN** a VM at `192.168.0.42` was replaced and has a new host key
- **WHEN** a run starts against `192.168.0.42`
- **THEN** the run connects without a host key error

### Requirement: Wait for SSH
Before its first task on the VM, the playbook SHALL wait until an SSH connection to the VM succeeds. It SHALL try again every 2 seconds for at most 300 seconds, then fail the run. A refused, reset or timed-out connection during the wait SHALL not fail the run. The wait SHALL report no change.

#### Scenario: VM still booting
- **GIVEN** the backend starts a run for `box` at `192.168.0.42` right after the IP resolution
- **AND** `sshd` on the VM refuses connections for the first 40 seconds
- **WHEN** the run executes
- **THEN** the run connects once `sshd` accepts and ends with success
- **AND** the output holds no `UNREACHABLE` line

#### Scenario: SSH never answers
- **GIVEN** the VM at `192.168.0.42` does not accept SSH connections
- **WHEN** 300 seconds pass in the wait
- **THEN** the run fails and its output says the wait timed out

#### Scenario: VM already up
- **GIVEN** the VM `box` accepts SSH connections
- **WHEN** the user clicks "Provision again"
- **THEN** the wait ends at the first attempt and reports no change

### Requirement: Playbook content
The playbook SHALL put NFS mounts into `/etc/fstab` and mount them: `<host_ip>:<workdir_src>` on `<workdir>`, `<host_ip>:<claude_dir>` on `/root/.claude`, and `<host_ip>:<src>` on `<dst>` for each entry of `mounts`. All SHALL use NFS version 3 with `local_lock=all`, SHALL not block the boot, and SHALL be systemd automounts, so the VM mounts them on first access and tries again on later access when the workstation does not answer. Exception: on a VM with `/usr/lib/systemd/system/middlewared.service`, the playbook SHALL write no `/etc/fstab` line and SHALL install the mounts as systemd units in `/etc/systemd/system`, enabled and started. There every mount SHALL be a plain mount unit that starts after `middlewared.service`; a read of a mount point before that SHALL see an empty directory and SHALL not wait. A `mounts` entry with `readonly` `true` SHALL also get `ro`.

#### Scenario: Mounts after a run
- **GIVEN** a run with `host_ip=192.168.0.3`, `workdir_src=/srv/vm-herd/workdir/personal/box`, `workdir=/root/work` and `claude_dir=/home/themylogin/Dev/.claude` against a VM without `/usr/lib/systemd/system/middlewared.service`
- **WHEN** the run ends with success
- **THEN** `/root/work` on the VM shows the content of `/srv/vm-herd/workdir/personal/box` on the workstation
- **AND** `/root/.claude` on the VM shows the content of `/home/themylogin/Dev/.claude`
- **AND** `/etc/fstab` holds one line per mount with `nfs`, `vers=3`, `local_lock=all`, `_netdev`, `nofail` and `x-systemd.automount`

#### Scenario: Mounts after a run on a TrueNAS VM
- **GIVEN** a run with `workdir_src=/srv/vm-herd/workdir/truenas/box` and `workdir=/root/work` against a VM with `/usr/lib/systemd/system/middlewared.service`
- **WHEN** the run ends with success
- **THEN** `/root/work` on the VM shows the content of `/srv/vm-herd/workdir/truenas/box` on the workstation
- **AND** `/etc/fstab` has no line with `192.168.0.3:`
- **AND** `/etc/systemd/system/root-work.mount` has `What=192.168.0.3:/srv/vm-herd/workdir/truenas/box`, `Type=nfs`, `Options=vers=3,local_lock=all`, `After=middlewared.service` and `WantedBy=remote-fs.target`, and `systemctl is-enabled root-work.mount` prints `enabled`
- **AND** `/etc/systemd/system/root-.claude.mount` has `What=192.168.0.3:/home/themylogin/Dev/.claude` and `Where=/root/.claude`, and `systemctl is-enabled root-.claude.mount` prints `enabled`
- **AND** a `mounts` entry with `dst` `/root/.config/git` and `readonly` `true` gets `root-.config-git.mount` with `Options=vers=3,local_lock=all,ro`

#### Scenario: Read-only organization mount
- **GIVEN** a run with `host_ip=192.168.0.3` and `mounts=[{"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": true}]`
- **WHEN** the run ends with success
- **THEN** `/root/.config/git` on the VM shows the content of `/home/themylogin/Dev/.vm-herd/truenas/git` on the workstation
- **AND** its `/etc/fstab` line has the options of the other mounts plus `ro`
- **AND** a write to `/root/.config/git` on the VM fails

#### Scenario: Writable organization mount
- **GIVEN** a run with `mounts=[{"src": "/home/themylogin/Dev/.vm-herd/personal/notes", "dst": "/root/notes", "readonly": false}]`
- **WHEN** the run ends with success
- **THEN** a file that the VM writes to `/root/notes` appears in `/home/themylogin/Dev/.vm-herd/personal/notes` on the workstation
- **AND** its `/etc/fstab` line has no `ro`

#### Scenario: Process reads the work directory before the network
- **GIVEN** a provisioned TrueNAS VM whose middlewared reads `/root/work` before it brings up the network
- **WHEN** the VM boots
- **THEN** middlewared sees an empty `/root/work`, continues, and brings up the network
- **AND** after `middlewared.service` is active, the VM mounts `/root/work` and a later read sees its content
- **AND** `/root/work` stays mounted after middlewared rewrote `/etc/fstab`
- **AND** the boot completes

#### Scenario: Workstation down at boot
- **GIVEN** a provisioned VM without `middlewared.service` boots while the workstation does not answer
- **WHEN** the workstation answers and a process reads `/root/work`
- **THEN** the VM mounts the work directory and the process sees its content

#### Scenario: Second run changes nothing
- **GIVEN** a run ended with success
- **WHEN** the same run executes again
- **THEN** it ends with success and reports no changed task

### Requirement: Provision state
A VM SHALL have a provision state of `null`, `running`, `failed` or `done`. The state SHALL be `null` until the first run starts. A run SHALL set it to `running` at start, to `done` when the playbook exits with 0, and to `failed` when the playbook exits with another code or cannot start. The state SHALL live in the database and survive a backend restart.

#### Scenario: Success
- **GIVEN** a run for `box` is `running`
- **WHEN** the playbook exits with 0
- **THEN** the provision state of `box` is `done`

#### Scenario: Failure
- **GIVEN** a run for `box` is `running`
- **WHEN** the playbook exits with 2
- **THEN** the provision state of `box` is `failed`

#### Scenario: Restart keeps the state
- **GIVEN** the provision state of `box` is `done`
- **WHEN** the backend restarts
- **THEN** the provision state of `box` is `done`

### Requirement: Interrupted run
On start, the backend SHALL set every VM with the provision state `running` to `failed` and SHALL add the line `vm-herd stopped during this run` to its output.

#### Scenario: Backend restarts during a run
- **GIVEN** the provision state of `box` is `running` and the backend stops
- **WHEN** the backend starts
- **THEN** the provision state of `box` is `failed`
- **AND** the output of `box` ends with `vm-herd stopped during this run`

### Requirement: Provision output
The backend SHALL keep the combined standard output and standard error of the last run of a VM in the database. A new run SHALL empty the stored output before the playbook starts. The backend SHALL append output as it arrives, so a reader sees it while the run is active.

#### Scenario: Output grows during the run
- **GIVEN** a run for `box` is active and the playbook has printed `PLAY [all]`
- **WHEN** a client reads the output of `box`
- **THEN** the output contains `PLAY [all]`

#### Scenario: New run empties the output
- **GIVEN** the stored output of `box` holds the text of a failed run
- **WHEN** a new run starts for `box`
- **THEN** the stored output of `box` is empty before the first line of the new run arrives

#### Scenario: Output survives a restart
- **GIVEN** a run for `box` ended and its output holds `PLAY RECAP`
- **WHEN** the backend restarts
- **THEN** the output of `box` holds `PLAY RECAP`

### Requirement: Contrib directory
The repository SHALL hold a `contrib` directory with `codeg/codeg.tar` and `claude-agent-acp/claude-agent-acp.tar`, next to the playbook that builds each archive, and the Caddy binary `caddy/caddy`. git SHALL ignore the archives and the binary. Compose SHALL mount `contrib` read-only into the backend container at `/app/contrib`, so the playbook at `/app/ansible/playbook.yml` finds them at `../contrib` in the image as in the repository.

#### Scenario: Archives in the container
- **GIVEN** `contrib/codeg/codeg.tar` exists on the workstation
- **WHEN** the backend container runs
- **THEN** it reads `/app/contrib/codeg/codeg.tar` and cannot write it

#### Scenario: Archives stay out of git
- **GIVEN** `contrib/codeg/codeg.tar`, `contrib/claude-agent-acp/claude-agent-acp.tar` and `contrib/caddy/caddy` exist
- **WHEN** the user runs `git status`
- **THEN** none of the three files is listed

#### Scenario: Archive missing
- **GIVEN** `contrib/claude-agent-acp/claude-agent-acp.tar` does not exist
- **WHEN** a run starts
- **THEN** the run fails and its output names `claude-agent-acp.tar`

#### Scenario: Caddy binary missing
- **GIVEN** `contrib/caddy/caddy` does not exist
- **WHEN** a run starts
- **THEN** the run fails and its output names `contrib/caddy/caddy`

### Requirement: Provisioning archives
After the mounts, the playbook SHALL unpack `codeg.tar` and `claude-agent-acp.tar` from `contrib` at `/` on the VM. Each archive holds its members under `opt/` and `usr/`, so they land at `/opt/codeg`, `/opt/claude-agent-acp` and `/usr/local/bin/claude-agent-acp`. An archive whose content the VM already holds SHALL report no change.

#### Scenario: Archives unpacked
- **WHEN** a run ends with success
- **THEN** `/opt/codeg/codeg-server`, `/opt/codeg/web` and `/usr/local/bin/claude-agent-acp` exist on the VM

#### Scenario: Second run
- **GIVEN** a run unpacked both archives
- **WHEN** the same run executes again with unchanged archives
- **THEN** the archive tasks report no change

#### Scenario: New archive
- **GIVEN** the user replaced `contrib/codeg/codeg.tar` with a newer build
- **WHEN** the user clicks "Provision again"
- **THEN** the VM gets the new `/opt/codeg` content without a new VM

### Requirement: codeg server unit
The playbook SHALL write `/etc/systemd/system/codeg-server.service` after the archives. The unit SHALL run `/opt/codeg/codeg-server` with `CODEG_TOKEN` set to `CODEG_BEARER`, `CODEG_STATIC_DIR` set to `/opt/codeg/web` and `CODEG_BRIDGE_PORTS` set to `3082-3091`. It SHALL start with `multi-user.target`, restart always after 5 seconds, and set `StartLimitIntervalSec=0`. On a VM without `middlewared.service`, the unit SHALL want and order itself after `network-online.target` and order itself after `remote-fs.target`. It SHALL not require the mount units, because `RequiresMountsFor` starts a mount unit directly at boot and bypasses the automount; when the network is not up yet, the mount fails and the server never starts. The first access from the server triggers the automount. On a VM with `/usr/lib/systemd/system/middlewared.service`, the unit SHALL order itself after the work directory mount unit without requiring it, and SHALL require the `/root/.claude` mount. The playbook SHALL enable and start the unit, and SHALL restart it when the unit file or an archive changed.

#### Scenario: Unit after a run
- **GIVEN** `CODEG_BEARER` is `secret` and `workdir` is `/root/work` on a VM without `middlewared.service`
- **WHEN** a run ends with success
- **THEN** `systemctl is-active codeg-server` prints `active` on the VM
- **AND** `systemctl is-enabled codeg-server` prints `enabled`
- **AND** the unit holds `ExecStart=/opt/codeg/codeg-server`, `CODEG_TOKEN=secret`, `CODEG_STATIC_DIR=/opt/codeg/web`, `CODEG_BRIDGE_PORTS=3082-3091`, `Wants=network-online.target` and `After=network-online.target remote-fs.target`
- **AND** the unit holds no `RequiresMountsFor`

#### Scenario: Unit after a run on a TrueNAS VM
- **GIVEN** `workdir` is `/root/work` on a VM with `/usr/lib/systemd/system/middlewared.service`
- **WHEN** a run ends with success
- **THEN** the unit holds `After=network.target root-work.mount` and `RequiresMountsFor=/root/.claude`

#### Scenario: Server comes back after a crash
- **WHEN** the codeg server exits with an error on a running VM
- **THEN** systemd starts it again after 5 seconds, however often it crashes

#### Scenario: Server starts at boot
- **WHEN** the VM reboots
- **THEN** the codeg server runs with no action by the user
- **AND** the VM tab shows the codeg workspace once the backend knows the IP

#### Scenario: New archive restarts the server
- **GIVEN** the codeg server runs on the VM
- **WHEN** a run unpacks a changed `codeg.tar`
- **THEN** the run restarts `codeg-server.service`

#### Scenario: Token with special characters
- **GIVEN** `CODEG_BEARER` contains `"`, `\` or `%`
- **WHEN** a run ends with success
- **THEN** `systemctl show -p Environment codeg-server` shows the exact token

#### Scenario: Dev server bridge stays off the Caddy port
- **GIVEN** Caddy listens on port 3081 of the VM
- **WHEN** an agent starts a dev server on port 3000 and the user opens it in the codeg browser
- **THEN** codeg serves it on a port from 3082 to 3091
- **AND** codeg binds nothing on port 3081

### Requirement: codeg Caddy unit
After the codeg server unit, the playbook SHALL copy `contrib/caddy/caddy` to `/usr/local/bin/caddy` and write `/etc/systemd/system/codeg-caddy.service`. The unit SHALL run Caddy on port 3081 of every VM address, start with `multi-user.target`, restart always after 5 seconds, and set `StartLimitIntervalSec=0`. The playbook SHALL enable and start the unit. It SHALL restart the unit when the binary, the Caddy configuration or the unit file changed.

#### Scenario: Caddy after a run
- **WHEN** a run ends with success
- **THEN** `systemctl is-active codeg-caddy` prints `active` on the VM
- **AND** `systemctl is-enabled codeg-caddy` prints `enabled`
- **AND** Caddy listens on `0.0.0.0:3081`

#### Scenario: Second run
- **GIVEN** a run installed Caddy
- **WHEN** the same run executes again with an unchanged `contrib/caddy/caddy`
- **THEN** the Caddy tasks report no change

#### Scenario: New binary restarts Caddy
- **GIVEN** the user replaced `contrib/caddy/caddy` with another release
- **WHEN** the user clicks "Provision again"
- **THEN** the run restarts `codeg-caddy.service` with the new binary

#### Scenario: Caddy comes back after a crash
- **WHEN** Caddy exits with an error on a running VM
- **THEN** systemd starts it again after 5 seconds, however often it crashes

### Requirement: codeg Caddy requests
Caddy SHALL forward each request it admits to codeg on `127.0.0.1:3080`, WebSocket upgrades included. It SHALL set the `Authorization` header to `Bearer <CODEG_BEARER>`, whatever the request carried. It SHALL answer 403 and forward nothing when `Host` is not `localhost` or an IPv4 address, each with an optional port. It SHALL also answer 403 when `Origin` is present and is not `http://<Host>`.

#### Scenario: Workspace without a token
- **GIVEN** the browser holds no codeg token for `http://192.168.3.2:3081`
- **WHEN** the user opens `http://192.168.3.2:3081/workspace`
- **THEN** the page shows the codeg workspace and asks for no token

#### Scenario: Request without a token
- **WHEN** a client sends `POST http://192.168.3.2:3081/api/health` without `Authorization`
- **THEN** codeg answers with status 200

#### Scenario: Wrong token replaced
- **GIVEN** `CODEG_BEARER` is `secret`
- **WHEN** a client sends `POST http://192.168.3.2:3081/api/health` with `Authorization: Bearer other`
- **THEN** codeg answers with status 200

#### Scenario: Token with special characters
- **GIVEN** `CODEG_BEARER` contains `"`, `\` or `%`
- **WHEN** a client sends `POST http://192.168.3.2:3081/api/health` without `Authorization`
- **THEN** codeg answers with status 200

#### Scenario: Page on another site
- **GIVEN** the user opened a page on `http://evil.example.test`
- **WHEN** that page sends `POST http://192.168.3.2:3081/api/health` or opens a WebSocket to `ws://192.168.3.2:3081/ws/events`
- **THEN** Caddy answers with status 403 and codeg gets no request

#### Scenario: Host name in the request
- **WHEN** a request to `192.168.3.2:3081` carries `Host: evil.example.test:3081`
- **THEN** Caddy answers with status 403 and codeg gets no request

#### Scenario: Silent chat stays open
- **GIVEN** the user opened a chat through Caddy
- **WHEN** a tool call of the agent sends nothing for 10 minutes
- **THEN** the chat WebSocket stays open and shows the answer after the tool call

#### Scenario: codeg port keeps the token
- **WHEN** a client sends `POST http://192.168.3.2:3080/api/health` with `Authorization: Bearer other`
- **THEN** codeg rejects the request

### Requirement: Wait for the codeg server
After the playbook starts the codeg server unit, it SHALL wait until `http://127.0.0.1:3080/api/health` on the VM answers with status 200. It SHALL try again every 2 seconds for at most 60 seconds, then fail the run. Every later codeg request of the playbook SHALL carry `CODEG_BEARER` as a bearer token.

#### Scenario: Server answers late
- **GIVEN** the codeg server needs 10 seconds to migrate its database and listen
- **WHEN** the playbook reaches the wait after it started the unit
- **THEN** the wait ends with success once `/api/health` answers 200
- **AND** the playbook sends no other codeg request before that

#### Scenario: Server never answers
- **GIVEN** the codeg server exits at start
- **WHEN** 60 seconds pass without an answer from `/api/health`
- **THEN** the run fails and its output names the health URL

### Requirement: Work directory as codeg folder
The playbook SHALL make the work directory of the VM a codeg folder: when the codeg folder list does not hold a folder with the path `<workdir>`, the playbook SHALL call `open_folder` with that path. When the list holds it, the playbook SHALL report no change and SHALL not call `open_folder`.

#### Scenario: Fresh VM
- **GIVEN** a run with `workdir=/root/work` against a VM whose codeg has no folders
- **WHEN** the run ends with success
- **THEN** the codeg folder list holds a folder with path `/root/work` and name `work`
- **AND** the VM tab in vm-herd shows the `work` folder in the codeg workspace

#### Scenario: Folder already open
- **GIVEN** codeg on the VM lists a folder with path `/root/work`
- **WHEN** the same run executes again
- **THEN** the folder task reports no change
- **AND** codeg still lists one folder with path `/root/work`

### Requirement: claude_code agent settings
The playbook SHALL set the environment of the codeg agent `claude_code` to `CLAUDE_CODE_ATTRIBUTION_HEADER=0`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, `CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS=1`, `IS_SANDBOX=1` and keep the agent enabled. It SHALL write only when the agent list of codeg shows a different environment. When the agent has no installed version, the playbook SHALL ask codeg to detect the installed claude-agent-acp version.

#### Scenario: Fresh VM
- **GIVEN** codeg on the VM lists `claude_code` with no environment and no installed version
- **WHEN** the run ends with success
- **THEN** codeg lists `claude_code` as enabled with the four environment variables
- **AND** codeg lists the installed version of `claude_code`, `0.100.0` for the current archive

#### Scenario: Extra variables
- **GIVEN** the run has `claude_extra_env={"ANTHROPIC_MODEL": "claude-opus-5-5"}`
- **WHEN** the run ends with success
- **THEN** codeg lists `claude_code` with the four environment variables only

#### Scenario: Extra variable overrides a fixed one
- **GIVEN** the run has `claude_extra_env={"IS_SANDBOX": "0"}`
- **WHEN** the run ends with success
- **THEN** codeg lists `claude_code` with `IS_SANDBOX=1` and the other three fixed variables

#### Scenario: Variable removed from the config
- **GIVEN** codeg lists `claude_code` with the four environment variables and `ANTHROPIC_MODEL=claude-opus-5-5` from a run before this change
- **WHEN** the user clicks "Provision again"
- **THEN** codeg lists `claude_code` with the four environment variables only
- **AND** the run reports the environment task as changed

#### Scenario: Control codeg
- **GIVEN** `truenas` has `claude_env: {ANTHROPIC_MODEL: claude-opus-5-5}`
- **WHEN** `control-codeg-setup` runs
- **THEN** the control codeg lists `claude_code` with the four environment variables only

#### Scenario: Settings already set
- **GIVEN** codeg lists `claude_code` with the four environment variables and an installed version
- **WHEN** the same run executes again
- **THEN** the environment task and the version task report no change

#### Scenario: User changed the environment in codeg
- **GIVEN** the user removed `IS_SANDBOX` from the `claude_code` environment in the codeg settings
- **WHEN** the user clicks "Provision again"
- **THEN** the run sets the four variables again and reports the environment task as changed

#### Scenario: Agent missing
- **GIVEN** codeg lists no agent `claude_code`
- **WHEN** the run reaches the agent settings
- **THEN** the run fails and its output names `claude_code`

### Requirement: Run ends with the VM
When the user deletes a VM whose provision state is `running`, the backend SHALL end the playbook process before it destroys the machine. No provision notification for that VM SHALL follow.

#### Scenario: Delete during a run
- **GIVEN** a run for `box` is active
- **WHEN** the user deletes `box`
- **THEN** the `ansible-playbook` process of the run is gone before the backend sends `destroy_vm`
- **AND** no client receives `provision_output` or `vm_updated` for `box` afterwards

### Requirement: Bypass permissions for new chats
The playbook SHALL write `/etc/claude-code/managed-settings.json` on the VM with `permissions.defaultMode` set to `bypassPermissions`, `env` set to `claude_extra_env`, and no other setting. The file SHALL belong to `root` with mode `0644`. The playbook SHALL not change `CLAUDE_DIR`. A run that finds the same file SHALL report no change.

#### Scenario: New chat after a run
- **GIVEN** a run ended with success on the VM `box`
- **WHEN** the user opens a new `claude_code` chat in the codeg workspace of `box`
- **THEN** the mode picker of the chat shows "Bypass permissions"
- **AND** the agent runs tools without a permission request

#### Scenario: User picks another mode
- **GIVEN** a new chat on `box` starts in "Bypass permissions"
- **WHEN** the user picks "Manual" in the mode picker
- **THEN** the agent asks before each change in that chat
- **AND** a later new chat on `box` in the same browser starts in "Manual"

#### Scenario: Chat from before the run
- **GIVEN** the user started a chat in "Manual" before the run
- **WHEN** the user continues that chat after the run
- **THEN** the chat stays in "Manual"

#### Scenario: Shared directory unchanged
- **GIVEN** `/root/.claude/settings.json` has no `permissions` key
- **WHEN** a run ends with success
- **THEN** `/root/.claude/settings.json` on the workstation has no `permissions` key

#### Scenario: Second run
- **GIVEN** a run wrote the managed settings file
- **WHEN** the same run executes again
- **THEN** the managed settings task reports no change

#### Scenario: User changed the file on the VM
- **GIVEN** the user set `permissions.defaultMode` to `default` in `/etc/claude-code/managed-settings.json` on the VM
- **WHEN** the user clicks "Provision again"
- **THEN** the run writes `bypassPermissions` again and reports the task as changed

#### Scenario: File without organization variables
- **GIVEN** a run with `claude_extra_env={}`
- **WHEN** the run ends with success
- **THEN** `/etc/claude-code/managed-settings.json` holds `{"permissions": {"defaultMode": "bypassPermissions"}, "env": {}}`

### Requirement: Control codeg key on the VM
A run SHALL pass `control_codeg_ssh_pub_key` as `/ssh/control-codeg/id_rsa.pub`. After the wait for SSH, the playbook SHALL add the key from that file to `/root/.ssh/authorized_keys` on the VM. It SHALL keep every other key in that file. A run that finds the key there SHALL report no change for this task.

#### Scenario: Key after a run
- **GIVEN** `/ssh/control-codeg/id_rsa.pub` holds `ssh-rsa AAAA… control-codeg`
- **WHEN** a run ends with success on the VM `box`
- **THEN** `/root/.ssh/authorized_keys` on `box` holds that line
- **AND** it still holds the key from `SSH_PUB_KEY`

#### Scenario: Second run
- **GIVEN** a run added the key to `box`
- **WHEN** the user clicks "Provision again"
- **THEN** the key task reports no change
- **AND** `/root/.ssh/authorized_keys` holds the key once

#### Scenario: VM from before the change
- **GIVEN** `box` was provisioned before vm-herd had this task
- **WHEN** the user clicks "Provision again"
- **THEN** the control codeg can log in to `box` as `root` after the run

#### Scenario: Key missing
- **GIVEN** `CONTROL_CODEG_DATA_DIR/.ssh/id_rsa.pub` does not exist
- **WHEN** a run starts for `box`
- **THEN** the run fails and its output names `/ssh/control-codeg/id_rsa.pub`

### Requirement: Hostname of a pet VM
The playbook SHALL set the hostname of the VM to `hostname` when it is not `null`, before the mounts. With `hostname` `null`, the playbook SHALL leave the hostname as it is.

#### Scenario: Pet VM after a run
- **GIVEN** a run with `hostname=developer` against a VM whose hostname is `ubuntu`
- **WHEN** the run ends with success
- **THEN** `hostname` on the VM prints `developer`, also after a reboot

#### Scenario: Cattle VM after a run
- **GIVEN** a run with `hostname=null` against a VM whose hostname is `truenas`
- **WHEN** the run ends with success
- **THEN** `hostname` on the VM prints `truenas`

#### Scenario: Run again
- **GIVEN** a VM whose hostname is already `developer`
- **WHEN** a run with `hostname=developer` ends
- **THEN** the hostname task reports `ok`, not `changed`

### Requirement: Claude environment from the live config
A run SHALL read `config.yaml` at its start and SHALL not need a backend restart to see a changed `claude_env`. A run for a VM whose organization is not in the file SHALL get `claude_extra_env={}`. When the file is unreadable or invalid at the start of a run, the run SHALL fail before the playbook starts, and its output SHALL name the file and the error.

#### Scenario: Changed environment without a restart
- **GIVEN** the backend runs and `truenas` has no `claude_env`
- **WHEN** the user adds `claude_env: {ANTHROPIC_MODEL: claude-opus-5-5}` to `truenas` and clicks "Provision again" on `box`
- **THEN** `ansible-playbook` gets `claude_extra_env={"ANTHROPIC_MODEL": "claude-opus-5-5"}`

#### Scenario: Organization removed from the file
- **GIVEN** the database has the organization `lab` with the VM `box`, and `config.yaml` has no `lab`
- **WHEN** a run starts for `box`
- **THEN** `ansible-playbook` gets `claude_extra_env={}`

#### Scenario: Invalid file at the start of a run
- **GIVEN** the user changed `truenas` to `claude_env: {MAX_THINKING_TOKENS: 8000}` while the backend runs
- **WHEN** the user clicks "Provision again" on `box`
- **THEN** the provision state of `box` is `failed`
- **AND** the output names `config.yaml` and `MAX_THINKING_TOKENS`
- **AND** `ansible-playbook` does not start

### Requirement: Organization variables in managed settings
The `env` of the managed settings file SHALL hold exactly `claude_extra_env`. A new `claude_code` chat on the VM SHALL see these variables, also when the shared `/root/.claude/settings.json` sets the same key. A `claude_extra_env` key SHALL beat a fixed variable of the codeg agent env with the same name.

#### Scenario: Variable in a new chat
- **GIVEN** a run with `claude_extra_env={"ANTHROPIC_MODEL": "claude-opus-5-5"}` ended with success on `box`
- **WHEN** the user opens a new `claude_code` chat on `box` and asks it to print `ANTHROPIC_MODEL`
- **THEN** the chat prints `claude-opus-5-5`

#### Scenario: Shared settings set the same key
- **GIVEN** `/root/.claude/settings.json` has `env: {ANTHROPIC_MODEL: claude-sonnet-5-5}`
- **AND** a run with `claude_extra_env={"ANTHROPIC_MODEL": "claude-opus-5-5"}` ended with success on `box`
- **WHEN** the user opens a new `claude_code` chat on `box`
- **THEN** the chat sees `ANTHROPIC_MODEL=claude-opus-5-5`
- **AND** a VM of an organization without `claude_env` sees `claude-sonnet-5-5`

#### Scenario: Override of a fixed variable
- **GIVEN** a run with `claude_extra_env={"IS_SANDBOX": "0"}` ended with success on `box`
- **WHEN** the user opens a new `claude_code` chat on `box`
- **THEN** the chat sees `IS_SANDBOX=0`

#### Scenario: Variable removed from the config
- **GIVEN** the managed settings file on `box` has `env` `{"ANTHROPIC_MODEL": "claude-opus-5-5"}`
- **AND** the user removed `ANTHROPIC_MODEL` from `claude_env` of the organization
- **WHEN** the user clicks "Provision again"
- **THEN** the managed settings file has `env` `{}`
- **AND** the run reports the managed settings task as changed

### Requirement: Timezone of a VM
The playbook SHALL set the timezone of the VM to `timezone` before it starts the codeg server. On a VM with `/usr/lib/systemd/system/middlewared.service`, the playbook SHALL store the zone in the middleware configuration, so the zone stays after a reboot. A zone name that the VM does not know SHALL fail the run.

#### Scenario: Ubuntu VM after a run
- **GIVEN** a run with `timezone=Europe/Berlin` against a VM without `middlewared.service` whose zone is `Etc/UTC`
- **WHEN** the run ends with success
- **THEN** `timedatectl show -p Timezone --value` on the VM prints `Europe/Berlin`, also after a reboot

#### Scenario: TrueNAS VM after a run
- **GIVEN** a run with `timezone=Europe/Berlin` against a VM with `middlewared.service` whose middleware zone is `America/Los_Angeles`
- **WHEN** the run ends with success
- **THEN** `midclt call system.general.config` on the VM shows `"timezone": "Europe/Berlin"`
- **AND** `timedatectl show -p Timezone --value` prints `Europe/Berlin`, also after a reboot

#### Scenario: Run again
- **GIVEN** a VM whose zone is already `Europe/Berlin`
- **WHEN** a run with `timezone=Europe/Berlin` ends
- **THEN** each timezone task reports `ok`, not `changed`

#### Scenario: Unknown zone
- **GIVEN** `.env` has `TZ=Europe/Nowhere`
- **WHEN** a run starts for a VM
- **THEN** the run fails and its output names `Europe/Nowhere`
- **AND** the zone of the VM stays as it was

#### Scenario: Zone changed in .env
- **GIVEN** a VM provisioned with `timezone=Europe/Berlin`
- **AND** the user sets `TZ=Asia/Tbilisi` in `.env` and runs `docker compose up -d`
- **WHEN** the user clicks "Provision again" for the VM
- **THEN** `timedatectl show -p Timezone --value` on the VM prints `Asia/Tbilisi`
