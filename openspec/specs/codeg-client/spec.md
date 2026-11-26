# codeg-client Specification

## Purpose

Gives the backend one Python interface to the codeg HTTP API of a VM. When codeg changes its API, only this interface changes.

## Requirements

### Requirement: Bearer authentication
The client SHALL send the secret from `CODEG_BEARER` as a bearer token on every codeg request.

#### Scenario: Token on request
- **WHEN** the client calls the codeg API of a VM
- **THEN** the request carries the header `Authorization: Bearer <CODEG_BEARER>`

### Requirement: Statuses of open codeg tabs
The client SHALL return the conversation status of each open codeg tab of a VM. A status is one of `in_progress`, `pending_review`, `completed`, `cancelled`. The client SHALL skip open tabs that have no conversation.

#### Scenario: Two open tabs
- **GIVEN** codeg has open tabs for conversations 9 and 10
- **AND** conversation 9 has status `in_progress` and conversation 10 has status `pending_review`
- **WHEN** the backend asks for the open tab statuses
- **THEN** the client returns `in_progress` and `pending_review`

#### Scenario: Conversation not in an open tab
- **GIVEN** conversation 11 has status `in_progress` and has no open tab
- **WHEN** the backend asks for the open tab statuses
- **THEN** the result does not contain the status of conversation 11

#### Scenario: Draft tab
- **GIVEN** an open tab has no conversation
- **WHEN** the backend asks for the open tab statuses
- **THEN** the result has no entry for that tab

### Requirement: Failed requests raise
The client SHALL raise an error when the VM does not answer within 2 seconds or answers with a non-success HTTP status.

#### Scenario: Wrong secret
- **WHEN** codeg answers 401
- **THEN** the client raises an error

#### Scenario: VM down
- **WHEN** the VM does not accept the connection
- **THEN** the client raises an error

### Requirement: Supported codeg version
The client SHALL work with codeg 0.42.0, the version that `/api/health` reports on the current VMs.

#### Scenario: Recorded responses
- **WHEN** the tests replay codeg 0.42.0 responses to the client
- **THEN** the client returns the expected statuses
