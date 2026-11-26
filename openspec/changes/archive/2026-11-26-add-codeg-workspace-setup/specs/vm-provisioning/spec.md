# Spec Delta

## ADDED Requirements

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
