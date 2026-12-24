# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
