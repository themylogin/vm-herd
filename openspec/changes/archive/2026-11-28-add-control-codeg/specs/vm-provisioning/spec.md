# Spec Delta

## MODIFIED Requirements

### Requirement: Host settings for provisioning
`.env` SHALL require `HOST_IP`, `CLAUDE_DIR`, `SSH_KEY` and `SSH_PUB_KEY`. `HOST_IP` is the address of the workstation as the VMs see it. `CLAUDE_DIR` is an absolute path on the workstation. `SSH_KEY` and `SSH_PUB_KEY` are the paths of the private and the public key on the workstation. Compose SHALL mount both key files read-only into the backend container. Compose SHALL also mount the directory `CONTROL_CODEG_DATA_DIR/.ssh` read-only at `/ssh/control-codeg`.

#### Scenario: HOST_IP missing
- **WHEN** `.env` has no `HOST_IP` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `HOST_IP`

#### Scenario: CLAUDE_DIR missing
- **WHEN** `.env` has no `CLAUDE_DIR` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `CLAUDE_DIR`

#### Scenario: Key mounted
- **GIVEN** `.env` has `SSH_KEY=/home/themylogin/.ssh/id_rsa` and `SSH_PUB_KEY=/home/themylogin/.ssh/id_rsa.pub`
- **WHEN** the backend container runs
- **THEN** it reads the private key at `/ssh/id_rsa` and the public key at `/ssh/id_rsa.pub`, and cannot write them

#### Scenario: Control codeg key mounted
- **GIVEN** `.env` has `CONTROL_CODEG_DATA_DIR=/home/themylogin/Dev/.vm-herd/control-codeg`
- **AND** `/home/themylogin/Dev/.vm-herd/control-codeg/.ssh/id_rsa.pub` exists
- **WHEN** the backend container runs
- **THEN** it reads that key at `/ssh/control-codeg/id_rsa.pub` and cannot write it

### Requirement: Playbook command
A run SHALL execute the image playbook against the `ip` of the VM as user `root` with the private key at `/ssh/id_rsa`. The run SHALL pass `host_ip` from `HOST_IP`, `workdir_src` as `<DATA_DIR>/workdir/<organization name>/<VM name>`, `workdir` from the VM row, `claude_dir` from `CLAUDE_DIR` and `ssh_pub_key` as `/ssh/id_rsa.pub`. The run SHALL not check the host key of the VM and SHALL not warn about the discovered Python interpreter.

#### Scenario: Command for a VM
- **GIVEN** `DATA_DIR` is `/home/themylogin/Dev/.vm-herd/vm-herd`, `HOST_IP` is `192.168.0.3`, `CLAUDE_DIR` is `/home/themylogin/Dev/.claude`
- **AND** the VM `box` of `truenas` has `ip` `192.168.0.42` and `workdir` `/root/work`
- **WHEN** a run starts for `box`
- **THEN** `ansible-playbook` runs with inventory `192.168.0.42,`, user `root`, private key `/ssh/id_rsa`, and the variables `host_ip=192.168.0.3`, `workdir_src=/home/themylogin/Dev/.vm-herd/vm-herd/workdir/truenas/box`, `workdir=/root/work`, `claude_dir=/home/themylogin/Dev/.claude`, `ssh_pub_key=/ssh/id_rsa.pub`, `control_codeg_ssh_pub_key=/ssh/control-codeg/id_rsa.pub`

#### Scenario: New host key
- **GIVEN** a VM at `192.168.0.42` was replaced and has a new host key
- **WHEN** a run starts against `192.168.0.42`
- **THEN** the run connects without a host key error

## ADDED Requirements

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
