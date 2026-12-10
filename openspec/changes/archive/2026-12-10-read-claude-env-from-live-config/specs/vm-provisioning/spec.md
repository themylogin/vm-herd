## MODIFIED Requirements

### Requirement: Playbook command
A run SHALL execute the image playbook against the `ip` of the VM as user `root` with the private key at `/ssh/id_rsa`. The run SHALL pass `host_ip` from `HOST_IP`, `workdir_src` as `<DATA_DIR>/workdir/<organization name>/<VM name>`, `workdir` from the VM row, `claude_dir` from `CLAUDE_DIR`, `ssh_pub_key` as `/ssh/id_rsa.pub`, `mounts` as the stored mounts of the VM's organization, `claude_extra_env` as the `claude_env` of the VM's organization in `config.yaml` at the start of the run, and `hostname` as the VM name for a `pet` organization and `null` for a `cattle` one. The run SHALL not check the host key of the VM and SHALL not warn about the discovered Python interpreter.

#### Scenario: Command for a VM
- **GIVEN** `DATA_DIR` is `/home/themylogin/Dev/.vm-herd/vm-herd`, `HOST_IP` is `192.168.0.3`, `CLAUDE_DIR` is `/home/themylogin/Dev/.claude`
- **AND** the VM `box` of `truenas` has `ip` `192.168.0.42` and `workdir` `/root/work`
- **AND** `truenas` has `mounts: [{src: /home/themylogin/Dev/.vm-herd/truenas/git, dst: /root/.config/git, readonly: true}]`
- **AND** `truenas` has `claude_env: {ANTHROPIC_MODEL: claude-opus-5-5}`
- **WHEN** a run starts for `box`
- **THEN** `ansible-playbook` runs with inventory `192.168.0.42,`, user `root`, private key `/ssh/id_rsa`, and the variables `host_ip=192.168.0.3`, `workdir_src=/home/themylogin/Dev/.vm-herd/vm-herd/workdir/truenas/box`, `workdir=/root/work`, `claude_dir=/home/themylogin/Dev/.claude`, `ssh_pub_key=/ssh/id_rsa.pub`, `control_codeg_ssh_pub_key=/ssh/control-codeg/id_rsa.pub`, `mounts=[{"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": true}]`, `claude_extra_env={"ANTHROPIC_MODEL": "claude-opus-5-5"}`, `hostname=null`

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
