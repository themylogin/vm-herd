## MODIFIED Requirements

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

## ADDED Requirements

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
