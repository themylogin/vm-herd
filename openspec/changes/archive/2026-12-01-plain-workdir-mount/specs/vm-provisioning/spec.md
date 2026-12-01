# Spec Delta

## MODIFIED Requirements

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

### Requirement: codeg server unit
The playbook SHALL write `/etc/systemd/system/codeg-server.service` after the archives. The unit SHALL run `/opt/codeg/codeg-server` with `CODEG_TOKEN` set to `CODEG_BEARER` and `CODEG_STATIC_DIR` set to `/opt/codeg/web`. It SHALL start with `multi-user.target`, order itself after the two mounts, restart always after 5 seconds, and set `StartLimitIntervalSec=0`. On a VM with `/usr/lib/systemd/system/middlewared.service`, the unit SHALL order itself after the work directory mount unit without requiring it, and SHALL require the `/root/.claude` mount. The playbook SHALL enable and start the unit, and SHALL restart it when the unit file or an archive changed.

#### Scenario: Unit after a run
- **GIVEN** `CODEG_BEARER` is `secret` and `workdir` is `/root/work` on a VM without `middlewared.service`
- **WHEN** a run ends with success
- **THEN** `systemctl is-active codeg-server` prints `active` on the VM
- **AND** `systemctl is-enabled codeg-server` prints `enabled`
- **AND** the unit holds `ExecStart=/opt/codeg/codeg-server`, `CODEG_TOKEN=secret`, `CODEG_STATIC_DIR=/opt/codeg/web` and `RequiresMountsFor=/root/work /root/.claude`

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
