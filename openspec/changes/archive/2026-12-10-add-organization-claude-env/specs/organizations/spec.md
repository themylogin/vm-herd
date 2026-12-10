## MODIFIED Requirements

### Requirement: Config file format
`config.yaml` SHALL have one key `organizations` and the optional keys `allowed_commands` and `allowed_repos`. `organizations` maps each organization name to `title`, `type`, `template`, `dst`, and the optional `mounts`, `overlay` and `claude_env`. `type` SHALL be `cattle` or `pet`. `title`, `type`, `template` and `dst` SHALL be required, non-empty strings. `overlay` SHALL have the optional members `individual` (`src`, `directories`), `shared` (`src`) and `fallback` (`src`). vm-herd sends `individual` and `fallback` with each cattle mount and `shared` with the bind of each new VM. `claude_env` maps environment variable names to string values for the `claude_code` agent of each VM of the organization. `allowed_commands` is a list of command masks for the MCP tool `run_command`. `allowed_repos` is a list of remote URL masks for the MCP tool `push_branch`.

#### Scenario: Example file
- **GIVEN** `config.yaml` is
  ```yaml
  organizations:
    truenas:
      title: TrueNAS
      type: cattle
      template: "TrueNAS-*"
      dst: /home/themylogin/Dev/truenas
      mounts:
        - src: /home/themylogin/Dev/.vm-herd/truenas/git
          dst: /root/.config/git
          readonly: true
      overlay:
        individual:
          src: /home/themylogin/Dev/.vm-herd/truenas/overlay
          directories: [".idea"]
        shared:
          src: /home/themylogin/Dev/truenas-skills
        fallback:
          src: /home/themylogin/Dev/.vm-herd/truenas-fallback
      claude_env:
        ANTHROPIC_MODEL: claude-opus-5-5
        MAX_THINKING_TOKENS: "8000"
    personal:
      title: Personal
      type: pet
      template: Ubuntu-CLI
      dst: /home/themylogin/Dev/%s
  allowed_commands:
    - gh pr list --repo truenas/*
    - gh pr view * --repo truenas/* --comments
    - gh pr ready * --repo truenas/*
    - gh pr list --repo iXsystems/*
    - gh pr view * --repo iXsystems/* --comments
    - gh pr ready * --repo iXsystems/*
  allowed_repos:
    - avery.jackson@gmail.com:truenas/*
    - avery.jackson@gmail.com:iXsystems/*
  ```
- **WHEN** the backend starts
- **THEN** the backend accepts the file

#### Scenario: Overlay with one member
- **GIVEN** `truenas` has `overlay: {shared: {src: /home/themylogin/Dev/truenas-skills}}`
- **WHEN** the backend starts
- **THEN** the backend accepts the file

#### Scenario: Overlay with only a fallback
- **GIVEN** `truenas` has `overlay: {fallback: {src: /home/themylogin/Dev/.vm-herd/truenas-fallback}}`
- **WHEN** the backend starts
- **THEN** the backend accepts the file

#### Scenario: Exact template name
- **GIVEN** `personal` has `template: Ubuntu-CLI`
- **WHEN** the daemon lists `Ubuntu-CLI` and `Ubuntu-CLI-old`
- **THEN** only `Ubuntu-CLI` is a template of `personal`

## ADDED Requirements

### Requirement: Claude environment validation
Each `claude_env` key SHALL be an environment variable name: a letter or `_`, then letters, digits or `_`. Each value SHALL be a string. The backend SHALL not start when a key or a value breaks this rule. The error SHALL name the key.

#### Scenario: Valid environment
- **WHEN** `truenas` has `claude_env: {ANTHROPIC_MODEL: claude-opus-5-5, MAX_THINKING_TOKENS: "8000"}`
- **THEN** the backend starts

#### Scenario: Number value
- **WHEN** `truenas` has `claude_env: {MAX_THINKING_TOKENS: 8000}`
- **THEN** the backend does not start, and the error names `MAX_THINKING_TOKENS`

#### Scenario: Invalid name
- **WHEN** `truenas` has `claude_env: {"1FOO": "x"}`
- **THEN** the backend does not start, and the error names `1FOO`

#### Scenario: Name with a dash
- **WHEN** `truenas` has `claude_env: {"MY-VAR": "x"}`
- **THEN** the backend does not start, and the error names `MY-VAR`

### Requirement: Stored claude environment
On each start, the backend SHALL store the `claude_env` of each organization in the `claude_env` column of its row as a JSON object, or `{}` when the file has none.

#### Scenario: Environment added and removed
- **GIVEN** `truenas` has `claude_env` `{}`
- **WHEN** the file gives `truenas` the `claude_env` of the example file and the backend starts
- **THEN** `truenas` has `claude_env` `{"ANTHROPIC_MODEL": "claude-opus-5-5", "MAX_THINKING_TOKENS": "8000"}`
- **WHEN** the file drops `claude_env` and the backend starts again
- **THEN** `truenas` has `claude_env` `{}`

#### Scenario: Row from before the change
- **GIVEN** the database has the `truenas` row from before this change
- **WHEN** the migration runs
- **THEN** `truenas` has `claude_env` `{}`
