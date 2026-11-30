# Spec Delta

## MODIFIED Requirements

### Requirement: Config file format
`config.yaml` SHALL have one key `organizations` and an optional key `allowed_commands`. `organizations` maps each organization name to `title`, `type`, `template`, `dst`, and the optional `mounts` and `overlay`. `type` SHALL be `cattle` or `pet`. `title`, `type`, `template` and `dst` SHALL be required, non-empty strings. `overlay` SHALL have the optional members `individual` (`src`, `directories`), `shared` (`src`) and `fallback` (`src`). vm-herd sends `individual` and `fallback` with each cattle mount and `shared` with the bind of each new VM. `allowed_commands` is a list of command masks for the MCP tool `run_command`.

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

### Requirement: Allowed commands list
`allowed_commands` SHALL be a list of strings. Each entry SHALL split into one or more tokens with shell quoting. The backend SHALL not start when an entry is empty, is not a string, or has unbalanced quotes. A file without `allowed_commands` SHALL allow no command.

#### Scenario: File without the key
- **WHEN** `config.yaml` has only `organizations`
- **THEN** the backend starts, and `run_command` allows no command

#### Scenario: Empty entry
- **WHEN** `allowed_commands` holds `""`
- **THEN** the backend does not start, and the error names `allowed_commands`

#### Scenario: Unbalanced quote
- **WHEN** `allowed_commands` holds `gh pr view "1`
- **THEN** the backend does not start, and the error names `allowed_commands`

#### Scenario: Quoted token
- **WHEN** `allowed_commands` holds `git log --format "%h %s"`
- **THEN** the entry has the four tokens `git`, `log`, `--format` and `%h %s`
