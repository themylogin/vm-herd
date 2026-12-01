# Spec Delta

## MODIFIED Requirements

### Requirement: Playbook command
A run SHALL execute the image playbook against the `ip` of the VM as user `root` with the private key at `/ssh/id_rsa`. The run SHALL pass `host_ip` from `HOST_IP`, `workdir_src` as `<DATA_DIR>/workdir/<organization name>/<VM name>`, `workdir` from the VM row, `claude_dir` from `CLAUDE_DIR`, `ssh_pub_key` as `/ssh/id_rsa.pub`, `mounts` as the stored mounts of the VM's organization, and `hostname` as the VM name for a `pet` organization and `null` for a `cattle` one. The run SHALL not check the host key of the VM and SHALL not warn about the discovered Python interpreter.

#### Scenario: Command for a VM
- **GIVEN** `DATA_DIR` is `/home/themylogin/Dev/.vm-herd/vm-herd`, `HOST_IP` is `192.168.0.3`, `CLAUDE_DIR` is `/home/themylogin/Dev/.claude`
- **AND** the VM `box` of `truenas` has `ip` `192.168.0.42` and `workdir` `/root/work`
- **AND** `truenas` has `mounts: [{src: /home/themylogin/Dev/.vm-herd/truenas/git, dst: /root/.config/git, readonly: true}]`
- **WHEN** a run starts for `box`
- **THEN** `ansible-playbook` runs with inventory `192.168.0.42,`, user `root`, private key `/ssh/id_rsa`, and the variables `host_ip=192.168.0.3`, `workdir_src=/home/themylogin/Dev/.vm-herd/vm-herd/workdir/truenas/box`, `workdir=/root/work`, `claude_dir=/home/themylogin/Dev/.claude`, `ssh_pub_key=/ssh/id_rsa.pub`, `control_codeg_ssh_pub_key=/ssh/control-codeg/id_rsa.pub`, `mounts=[{"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": true}]`, `hostname=null`

#### Scenario: Organization without mounts
- **GIVEN** `personal` has no `mounts`
- **WHEN** a run starts for a VM of `personal`
- **THEN** `ansible-playbook` gets `mounts=[]`

#### Scenario: Pet VM
- **GIVEN** the VM `developer` of the `pet` organization `personal` has `ip` `192.168.0.198`
- **WHEN** a run starts for `developer`
- **THEN** `ansible-playbook` gets `hostname=developer`

#### Scenario: New host key
- **GIVEN** a VM at `192.168.0.42` was replaced and has a new host key
- **WHEN** a run starts against `192.168.0.42`
- **THEN** the run connects without a host key error

## ADDED Requirements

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
