# Spec Delta

## ADDED Requirements

### Requirement: List conversations
The client SHALL return the top-level conversations of a VM, each with `id`, `folder_id`, `title`, `status`, `agent_type`, `external_id`, `created_at` and `updated_at`.

#### Scenario: Two conversations
- **GIVEN** codeg has conversations 9 and 10 in folder 2
- **WHEN** the backend asks for the conversations
- **THEN** the client returns both, with the `external_id` of conversation 9 equal to `64a20093-b088-4925-b6f4-38ab665e2330`

### Requirement: Connect an agent
The client SHALL open an ACP connection for an agent type in a working directory with a permission mode and config values, and SHALL return the connection id. With a session id, the connection SHALL resume that agent session.

#### Scenario: New connection
- **WHEN** the backend connects `claude_code` in `/root/work` with mode `bypassPermissions` and no config values
- **THEN** codeg receives `acp_connect` with `agentType` `claude_code`, `workingDir` `/root/work`, `preferredModeId` `bypassPermissions`, `preferredConfigValues` `{}` and `sessionId` `null`
- **AND** the client returns the connection id from the answer

#### Scenario: Config values
- **WHEN** the backend connects with the config values `{"model": "sonnet", "effort": "high"}`
- **THEN** codeg receives `acp_connect` with `preferredConfigValues` `{"model": "sonnet", "effort": "high"}`

#### Scenario: Resume a session
- **WHEN** the backend connects `claude_code` in `/root/work` with session id `64a20093-b088-4925-b6f4-38ab665e2330`
- **THEN** codeg receives `acp_connect` with `sessionId` `64a20093-b088-4925-b6f4-38ab665e2330`

### Requirement: Prompt a connection
The client SHALL send one text block to a connection with the folder id, and with the conversation id when the conversation exists, and return when codeg has accepted it.

#### Scenario: First prompt
- **WHEN** the backend prompts connection `ec456e7f` in folder 1 with `Run the tests`
- **THEN** codeg receives `acp_prompt` with `connectionId` `ec456e7f`, `blocks` `[{"type": "text", "text": "Run the tests"}]`, `folderId` 1 and no `conversationId`

#### Scenario: Prompt in an existing conversation
- **WHEN** the backend prompts connection `ec456e7f` in folder 1 and conversation 7 with `Continue`
- **THEN** codeg receives `acp_prompt` with `folderId` 1 and `conversationId` 7

### Requirement: Folder of a path
The client SHALL return the id of the open codeg folder whose path is a given directory, or `None` when no open folder has that path.

#### Scenario: Work directory open
- **GIVEN** codeg lists the open folder 1 with path `/root/work`
- **WHEN** the backend asks for the folder of `/root/work`
- **THEN** codeg receives `list_open_folder_details` and the client returns 1

#### Scenario: Directory not open
- **WHEN** the backend asks for the folder of `/srv/work`
- **THEN** the client returns `None`

### Requirement: Session snapshot of a connection
The client SHALL return the conversation id of a connection, or `None` while the connection has no conversation yet.

#### Scenario: Prompted connection
- **GIVEN** connection `3e49debf` was prompted and codeg created conversation 7
- **WHEN** the backend asks for the snapshot of connection `3e49debf`
- **THEN** codeg receives `acp_get_session_snapshot` with `connectionId` `3e49debf` and the client returns conversation id 7

### Requirement: Session snapshot of a conversation
The client SHALL return the session snapshot of a conversation: `connection_id`, `status`, the number of tool calls whose status is not `completed`, and whether a permission is pending. For a conversation without a live connection it SHALL return `None`.

#### Scenario: Live connection
- **GIVEN** conversation 3 has connection `ec456e7f` with status `connected`
- **WHEN** the backend asks for the snapshot of conversation 3
- **THEN** codeg receives `acp_get_session_snapshot_by_conversation` with `conversationId` 3
- **AND** the client returns `connection_id` `ec456e7f`, `status` `connected` and no pending permission

#### Scenario: No connection
- **GIVEN** conversation 1 has no live connection
- **WHEN** the backend asks for the snapshot of conversation 1
- **THEN** the client returns `None`

### Requirement: Read a turn
The client SHALL return the turn with a given zero-based index of a conversation and the total number of turns. It SHALL request the page that ends at that index and return the last turn of the page.

#### Scenario: Turn 20 of 35
- **GIVEN** conversation 9 in folder 2 has 35 turns
- **WHEN** the backend asks for turn 20
- **THEN** codeg receives `get_folder_conversation_turns` with `conversationId` 9, `folderId` 2, `beforeIndex` 21 and `limit` 1
- **AND** the client returns the turn with id `turn-20` and the total 35

#### Scenario: Index past the end
- **GIVEN** conversation 9 has 35 turns
- **WHEN** the backend asks for turn 35
- **THEN** the client returns no turn and the total 35

### Requirement: Set a config option
The client SHALL set one config option of a connection to a value.

#### Scenario: Set the model
- **WHEN** the backend sets option `model` to `opus` on connection `ec456e7f`
- **THEN** codeg receives `acp_set_config_option` with `connectionId` `ec456e7f`, `configId` `model` and `valueId` `opus`

