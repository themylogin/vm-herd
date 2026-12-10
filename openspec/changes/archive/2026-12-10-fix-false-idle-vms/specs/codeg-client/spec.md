## MODIFIED Requirements

### Requirement: Statuses of open codeg tabs
The client SHALL return the activity of each open codeg tab of a VM: the conversation status and the number of running background tasks of its live session. A status is one of `in_progress`, `pending_review`, `completed`, `cancelled`. A tab without a live session SHALL have 0 running background tasks. The client SHALL skip open tabs that have no conversation.

#### Scenario: Two open tabs
- **GIVEN** codeg has open tabs for conversations 9 and 10
- **AND** conversation 9 has status `in_progress` and conversation 10 has status `pending_review`
- **AND** neither conversation has a live session
- **WHEN** the backend asks for the open tab activity
- **THEN** the client returns `in_progress` with 0 running background tasks and `pending_review` with 0 running background tasks

#### Scenario: Running background task
- **GIVEN** codeg has an open tab for conversation 9 with status `pending_review`
- **AND** the live session of conversation 9 has background tasks with states `running` and `completed`
- **WHEN** the backend asks for the open tab activity
- **THEN** codeg receives `acp_get_session_snapshot_by_conversation` with `conversationId` 9
- **AND** the client returns `pending_review` with 1 running background task

#### Scenario: Conversation not in an open tab
- **GIVEN** conversation 11 has status `in_progress` and has no open tab
- **WHEN** the backend asks for the open tab activity
- **THEN** the result does not contain the status of conversation 11

#### Scenario: Draft tab
- **GIVEN** an open tab has no conversation
- **WHEN** the backend asks for the open tab activity
- **THEN** the result has no entry for that tab

### Requirement: Session snapshot of a conversation
The client SHALL return the session snapshot of a conversation: `connection_id`, `status`, the number of tool calls whose status is not `completed`, whether a permission is pending, and the number of background tasks with state `running`. A snapshot without the `async_tasks` field SHALL have 0 running background tasks. For a conversation without a live connection it SHALL return `None`.

#### Scenario: Live connection
- **GIVEN** conversation 3 has connection `ec456e7f` with status `connected`
- **WHEN** the backend asks for the snapshot of conversation 3
- **THEN** codeg receives `acp_get_session_snapshot_by_conversation` with `conversationId` 3
- **AND** the client returns `connection_id` `ec456e7f`, `status` `connected`, no pending permission and 0 running background tasks

#### Scenario: Background tasks
- **GIVEN** the session of conversation 3 has background tasks with states `running`, `running` and `completed`
- **WHEN** the backend asks for the snapshot of conversation 3
- **THEN** the client returns 2 running background tasks

#### Scenario: No connection
- **GIVEN** conversation 1 has no live connection
- **WHEN** the backend asks for the snapshot of conversation 1
- **THEN** the client returns `None`
