# Spec Delta

## ADDED Requirements

### Requirement: Bypass permissions for new chats
The playbook SHALL write `/etc/claude-code/managed-settings.json` on the VM with `permissions.defaultMode` set to `bypassPermissions` and no other setting. The file SHALL belong to `root` with mode `0644`. The playbook SHALL not change `CLAUDE_DIR`. A run that finds the same file SHALL report no change.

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
