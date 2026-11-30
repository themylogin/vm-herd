# Spec Delta

## MODIFIED Requirements

### Requirement: Playbook command
A run SHALL execute the image playbook against the `ip` of the VM as user `root` with the private key at `/ssh/id_rsa`. The run SHALL pass `host_ip` from `HOST_IP`, `workdir_src` as `<DATA_DIR>/workdir/<organization name>/<VM name>`, `workdir` from the VM row, `claude_dir` from `CLAUDE_DIR`, `ssh_pub_key` as `/ssh/id_rsa.pub` and `mounts` as the stored mounts of the VM's organization. The run SHALL not check the host key of the VM and SHALL not warn about the discovered Python interpreter.

#### Scenario: Command for a VM
- **GIVEN** `DATA_DIR` is `/home/themylogin/Dev/.vm-herd/vm-herd`, `HOST_IP` is `192.168.0.3`, `CLAUDE_DIR` is `/home/themylogin/Dev/.claude`
- **AND** the VM `box` of `truenas` has `ip` `192.168.0.42` and `workdir` `/root/work`
- **AND** `truenas` has `mounts: [{src: /home/themylogin/Dev/.vm-herd/truenas/git, dst: /root/.config/git, readonly: true}]`
- **WHEN** a run starts for `box`
- **THEN** `ansible-playbook` runs with inventory `192.168.0.42,`, user `root`, private key `/ssh/id_rsa`, and the variables `host_ip=192.168.0.3`, `workdir_src=/home/themylogin/Dev/.vm-herd/vm-herd/workdir/truenas/box`, `workdir=/root/work`, `claude_dir=/home/themylogin/Dev/.claude`, `ssh_pub_key=/ssh/id_rsa.pub`, `control_codeg_ssh_pub_key=/ssh/control-codeg/id_rsa.pub`, `mounts=[{"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": true}]`

#### Scenario: Organization without mounts
- **GIVEN** `personal` has no `mounts`
- **WHEN** a run starts for a VM of `personal`
- **THEN** `ansible-playbook` gets `mounts=[]`

#### Scenario: New host key
- **GIVEN** a VM at `192.168.0.42` was replaced and has a new host key
- **WHEN** a run starts against `192.168.0.42`
- **THEN** the run connects without a host key error

### Requirement: Playbook content
The playbook SHALL put NFS mounts into `/etc/fstab` and mount them: `<host_ip>:<workdir_src>` on `<workdir>`, `<host_ip>:<claude_dir>` on `/root/.claude`, and `<host_ip>:<src>` on `<dst>` for each entry of `mounts`. All SHALL use NFS version 3 with `local_lock=all`, SHALL not block the boot, and SHALL be systemd automounts, so the VM mounts them on first access and tries again on later access when the workstation does not answer. A `mounts` entry with `readonly` `true` SHALL also get `ro`.

#### Scenario: Mounts after a run
- **GIVEN** a run with `host_ip=192.168.0.3`, `workdir_src=/srv/vm-herd/workdir/truenas/box`, `workdir=/root/work` and `claude_dir=/home/themylogin/Dev/.claude`
- **WHEN** the run ends with success
- **THEN** `/root/work` on the VM shows the content of `/srv/vm-herd/workdir/truenas/box` on the workstation
- **AND** `/root/.claude` on the VM shows the content of `/home/themylogin/Dev/.claude`
- **AND** `/etc/fstab` holds one line per mount with `nfs`, `vers=3`, `local_lock=all`, `_netdev`, `nofail` and `x-systemd.automount`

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

#### Scenario: Workstation down at boot
- **GIVEN** a provisioned VM boots while the workstation does not answer
- **WHEN** the workstation answers and a process reads `/root/work`
- **THEN** the VM mounts the work directory and the process sees its content

#### Scenario: Second run changes nothing
- **GIVEN** a run ended with success
- **WHEN** the same run executes again
- **THEN** it ends with success and reports no changed task
