## MODIFIED Requirements

### Requirement: Playbook command
A run SHALL execute the image playbook against the `ip` of the VM as user `root` with the private key at `/ssh/id_rsa`. The run SHALL pass `host_ip` from `HOST_IP`, `workdir_src` as `<DATA_DIR>/workdir/<organization name>/<VM name>`, `workdir` from the VM row, `claude_dir` from `CLAUDE_DIR`, `ssh_pub_key` as `/ssh/id_rsa.pub`, `mounts` as the stored mounts of the VM's organization, `claude_extra_env` as the stored `claude_env` of the VM's organization, and `hostname` as the VM name for a `pet` organization and `null` for a `cattle` one. The run SHALL not check the host key of the VM and SHALL not warn about the discovered Python interpreter.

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

### Requirement: claude_code agent settings
The playbook SHALL set the environment of the codeg agent `claude_code` to `CLAUDE_CODE_ATTRIBUTION_HEADER=0`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, `CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS=1`, `IS_SANDBOX=1`, merged with `claude_extra_env`, and keep the agent enabled. A `claude_extra_env` key SHALL override a fixed variable with the same name. The playbook SHALL write only when the agent list of codeg shows a different environment. When the agent has no installed version, the playbook SHALL ask codeg to detect the installed claude-agent-acp version. The control codeg SHALL get the four fixed variables only.

#### Scenario: Fresh VM
- **GIVEN** codeg on the VM lists `claude_code` with no environment and no installed version
- **AND** the run has `claude_extra_env={}`
- **WHEN** the run ends with success
- **THEN** codeg lists `claude_code` as enabled with the four environment variables
- **AND** codeg lists the installed version of `claude_code`, `0.100.0` for the current archive

#### Scenario: Extra variables
- **GIVEN** the run has `claude_extra_env={"ANTHROPIC_MODEL": "claude-opus-5-5"}`
- **WHEN** the run ends with success
- **THEN** codeg lists `claude_code` with the four environment variables and `ANTHROPIC_MODEL=claude-opus-5-5`

#### Scenario: Extra variable overrides a fixed one
- **GIVEN** the run has `claude_extra_env={"IS_SANDBOX": "0"}`
- **WHEN** the run ends with success
- **THEN** codeg lists `claude_code` with `IS_SANDBOX=0` and the other three fixed variables

#### Scenario: Variable removed from the config
- **GIVEN** codeg lists `claude_code` with the four environment variables and `ANTHROPIC_MODEL=claude-opus-5-5`
- **AND** the user removed `ANTHROPIC_MODEL` from `claude_env` of the organization
- **WHEN** the user clicks "Provision again"
- **THEN** codeg lists `claude_code` with the four environment variables only
- **AND** the run reports the environment task as changed

#### Scenario: Settings already set
- **GIVEN** codeg lists `claude_code` with the four environment variables, the variables of `claude_extra_env` and an installed version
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

#### Scenario: Control codeg
- **GIVEN** `truenas` has `claude_env: {ANTHROPIC_MODEL: claude-opus-5-5}`
- **WHEN** `control-codeg-setup` runs
- **THEN** the control codeg lists `claude_code` with the four environment variables only
