# organizations Specification

## Purpose

Defines where vm-herd keeps its data, how the organizations are configured and validated, and how each VM belongs to one organization.

## Requirements

### Requirement: Data directory
`DATA_DIR` in `.env` SHALL be required and SHALL be an absolute path. The directory SHALL hold the database file `vm-herd.db`, the file `config.yaml` and the directory `workdir`. The backend SHALL know the value of `DATA_DIR`, and SHALL use it in every path it sends to vm-herd-fs.

#### Scenario: DATA_DIR missing
- **WHEN** `.env` has no `DATA_DIR` and the user runs `docker compose up`
- **THEN** Compose stops with an error that names `DATA_DIR`

#### Scenario: Relative DATA_DIR
- **WHEN** `.env` has `DATA_DIR=./data`
- **THEN** the backend does not start, and the error names `DATA_DIR`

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

### Requirement: Config validation
The backend SHALL validate `config.yaml` on start and SHALL not start when the file is invalid. The error SHALL name the problem. A file is invalid when it has no organization, an unknown key, a duplicate organization name, or an unknown `type`. It is also invalid when `dst` is not an absolute path, contains a NUL byte, or is a `pet` `dst` without `%s`. The backend SHALL not check that `dst` or an overlay `src` exists.

#### Scenario: No organization
- **WHEN** `config.yaml` has `organizations: {}`
- **THEN** the backend does not start

#### Scenario: Pet without placeholder
- **WHEN** an organization has `type: pet` and `dst: /home/themylogin/Dev`
- **THEN** the backend does not start, and the error names `%s`

#### Scenario: Relative dst
- **WHEN** an organization has `dst: Dev/truenas`
- **THEN** the backend does not start

#### Scenario: Duplicate name
- **WHEN** `config.yaml` has the key `truenas` two times under `organizations`
- **THEN** the backend does not start

#### Scenario: Missing dst directory
- **WHEN** `dst` is `/nonexistent/%s` for a `pet` organization
- **THEN** the backend starts

#### Scenario: Pet with a shared overlay
- **WHEN** `personal` has `type: pet` and `overlay: {shared: {src: /home/themylogin/Dev/personal-skills}}`
- **THEN** the backend starts

#### Scenario: Pet with overlay
- **WHEN** `personal` has `type: pet` and `overlay: {individual: {src: /home/themylogin/Dev/.vm-herd/personal/overlay, directories: [".idea"]}}`
- **THEN** the backend does not start, and the error names `overlay.individual`

#### Scenario: Relative overlay src
- **WHEN** `truenas` has `overlay: {individual: {src: overlay, directories: [".idea"]}}`
- **THEN** the backend does not start

#### Scenario: Unknown overlay key
- **WHEN** `truenas` has `overlay: {squash: {uid: 1000}}`
- **THEN** the backend does not start

### Requirement: Organization table sync
On each start, the backend SHALL store every organization of `config.yaml` in the `organization` table with `name`, `title`, `order`, `type`, `template`, `dst`, `mounts` and `overlay`. `overlay` SHALL be the overlay of the file as JSON, or `NULL` when the file has none. A known name SHALL keep its `id`. Its `title`, `type`, `template`, `dst`, `mounts` and `overlay` SHALL follow the file. A row whose name is no longer in the file SHALL stay unchanged.

#### Scenario: New organization
- **GIVEN** the table has `truenas` with id 1 and order 0
- **WHEN** the backend starts with `personal` added to the file
- **THEN** the table has `truenas` with id 1 and `personal` with a new id, order 1, `type` `pet`, `template` `Ubuntu-CLI`, `dst` `/home/themylogin/Dev/%s`, `mounts` `[]` and `overlay` `NULL`

#### Scenario: First start
- **GIVEN** the table is empty
- **WHEN** the backend starts with the example file
- **THEN** `truenas` has order 0 and `personal` has order 1

#### Scenario: Title and order change
- **GIVEN** `truenas` has order 0 and `personal` has order 1
- **WHEN** the file renames `truenas` to `title: iX` and moves it to the second position
- **THEN** after the next start, `truenas` has title `iX` and order 0, and `personal` has order 1

#### Scenario: New organization after a reorder
- **GIVEN** the user moved `personal` before `truenas`, so `personal` has order 0 and `truenas` has order 1
- **WHEN** the backend starts with `lab` added to the top of the file
- **THEN** `personal` has order 0, `truenas` has order 1 and `lab` has order 2

#### Scenario: dst change
- **WHEN** the file changes the `dst` of `truenas` to `/home/themylogin/Dev/ix`
- **THEN** after the next start, `truenas` has `dst` `/home/themylogin/Dev/ix`

#### Scenario: template change
- **WHEN** the file changes the `template` of `truenas` to `TrueNAS-25.*`
- **THEN** after the next start, `truenas` has `template` `TrueNAS-25.*`

#### Scenario: Overlay added and removed
- **GIVEN** `truenas` has `overlay` `NULL`
- **WHEN** the file gives `truenas` the overlay of the example file and the backend starts
- **THEN** `truenas` has an `overlay` whose `individual.directories` is `[".idea"]`
- **WHEN** the file drops the `overlay` and the backend starts again
- **THEN** `truenas` has `overlay` `NULL`

#### Scenario: Organization removed from the file
- **GIVEN** the table has `personal`
- **WHEN** the backend starts with a file without `personal`
- **THEN** the `personal` row is unchanged

### Requirement: VM membership
Each VM SHALL belong to exactly one organization through `vm.organization_id`. Each VM SHALL have a `name` that is unique within its organization.

#### Scenario: Dev seed
- **WHEN** the user runs the dev seed with `truenas=192.168.0.254 personal=192.168.0.198`
- **THEN** VM `192.168.0.254` belongs to `truenas` and VM `192.168.0.198` belongs to `personal`
- **AND** each VM has `name` equal to its `ip`

#### Scenario: Unknown organization in the seed
- **WHEN** the dev seed gets `nope=192.168.0.1`
- **THEN** the seed fails and adds no VM

#### Scenario: Same name in two organizations
- **GIVEN** `truenas` has the VM `box`
- **WHEN** the user creates the VM `box` in `personal`
- **THEN** both VMs exist

### Requirement: VM order
Each VM SHALL have an `order` within its organization. A new VM SHALL get an `order` after the highest `order` of its organization, or 0 when the organization has no VM. The dev seed SHALL give its VMs positions in the same way.

#### Scenario: New VM at the end
- **GIVEN** `truenas` has VMs with order 0 and 1
- **WHEN** the user creates the VM `box` in `truenas`
- **THEN** `box` has order 2

#### Scenario: First VM of an organization
- **GIVEN** `personal` has no VM
- **WHEN** the user creates the VM `box` in `personal`
- **THEN** `box` has order 0

#### Scenario: Existing VMs after the upgrade
- **GIVEN** a database without `vm.order` where `truenas` has VMs 1 and 3, and `personal` has VM 2
- **WHEN** the migrations run
- **THEN** VM 1 has order 0, VM 3 has order 1, and VM 2 has order 0

### Requirement: Template glob
`template` SHALL be a glob over daemon template names, in the style of `fnmatch`: `*` matches any text, `?` one character.

#### Scenario: One-character wildcard
- **GIVEN** `truenas` has `template: "TrueNAS-25.?"`
- **WHEN** the daemon lists `TrueNAS-25.1` and `TrueNAS-25.10`
- **THEN** only `TrueNAS-25.1` is a template of `truenas`

### Requirement: Overlay validation
The backend SHALL not start when a `pet` organization has `overlay.individual` or `overlay.fallback`. A `pet` organization SHALL accept `overlay.shared`. The backend SHALL also not start when an overlay `src` is not an absolute path, when `directories` is empty or holds a name with `/`, or when `fallback` has a key other than `src`. The error SHALL name the problem.

#### Scenario: Pet with a fallback
- **WHEN** `personal` has `type: pet` and `overlay: {fallback: {src: /home/themylogin/Dev/.vm-herd/personal-fallback}}`
- **THEN** the backend does not start, and the error names `overlay.fallback`

#### Scenario: Pet with shared and individual
- **WHEN** `personal` has `type: pet` and an `overlay` with `shared` and `individual`
- **THEN** the backend does not start, and the error names `overlay.individual`

#### Scenario: Empty directories
- **WHEN** `truenas` has `overlay: {individual: {src: /home/themylogin/Dev/.vm-herd/truenas/overlay, directories: []}}`
- **THEN** the backend does not start, and the error names `directories`

#### Scenario: Directory name with a slash
- **WHEN** `truenas` has `overlay: {individual: {src: /home/themylogin/Dev/.vm-herd/truenas/overlay, directories: [".idea/x"]}}`
- **THEN** the backend does not start

#### Scenario: Relative fallback src
- **WHEN** `truenas` has `overlay: {fallback: {src: truenas-fallback}}`
- **THEN** the backend does not start, and the error names `absolute path`

#### Scenario: Unknown fallback key
- **WHEN** `truenas` has `overlay: {fallback: {src: /home/themylogin/Dev/.vm-herd/truenas-fallback, directories: [".git"]}}`
- **THEN** the backend does not start, and the error names `directories`

### Requirement: Organization order on sync
On each start, a known organization SHALL keep its `order`. A new organization SHALL get an `order` after the highest `order` in the table. Several new organizations SHALL get their orders in file order.

#### Scenario: Two new organizations
- **GIVEN** the table has `truenas` with `order` 0
- **AND** `config.yaml` lists `truenas`, `personal` and `lab` in this order
- **WHEN** the backend starts
- **THEN** `personal` has `order` 1 and `lab` has `order` 2

### Requirement: Stored fallback
The `overlay` JSON of an organization row SHALL hold `fallback` as `{"src": <src>}` when the file has `overlay.fallback`, and as `null` when the file has an `overlay` without `fallback`.

#### Scenario: Fallback stored
- **GIVEN** `truenas` has the overlay of the example file
- **WHEN** the backend starts
- **THEN** the `overlay` of `truenas` holds `"fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}`

#### Scenario: Overlay without a fallback
- **GIVEN** `truenas` has `overlay: {shared: {src: /home/themylogin/Dev/truenas-skills}}`
- **WHEN** the backend starts
- **THEN** the `overlay` of `truenas` holds `"fallback": null`

### Requirement: Mounts validation
Each `mounts` entry SHALL have `src` and `dst`. Its optional `readonly` SHALL be a boolean and SHALL be `false` when absent. The backend SHALL not start when `src` or `dst` is not an absolute path or contains a NUL byte, when an entry has another key, or when two entries of one organization have the same `dst`. The error SHALL name the problem. The backend SHALL not check that `src` exists.

#### Scenario: readonly absent
- **WHEN** `truenas` has `mounts: [{src: /home/themylogin/Dev/.vm-herd/truenas/git, dst: /root/.config/git}]`
- **THEN** the backend starts, and the entry has `readonly` `false`

#### Scenario: Pet with mounts
- **WHEN** `personal` has `type: pet` and `mounts: [{src: /home/themylogin/Dev/.vm-herd/personal/git, dst: /root/.config/git}]`
- **THEN** the backend starts

#### Scenario: Relative dst
- **WHEN** `truenas` has `mounts: [{src: /home/themylogin/Dev/.vm-herd/truenas/git, dst: .config/git}]`
- **THEN** the backend does not start, and the error names `absolute path`

#### Scenario: Relative src
- **WHEN** `truenas` has `mounts: [{src: git, dst: /root/.config/git}]`
- **THEN** the backend does not start, and the error names `absolute path`

#### Scenario: Unknown key
- **WHEN** `truenas` has `mounts: [{src: /home/themylogin/Dev/.vm-herd/truenas/git, dst: /root/.config/git, owner: root}]`
- **THEN** the backend does not start, and the error names `owner`

#### Scenario: Duplicate dst
- **WHEN** `truenas` has two `mounts` entries with `dst: /root/.config/git`
- **THEN** the backend does not start, and the error names `/root/.config/git`

### Requirement: Stored mounts
The `mounts` column of an organization row SHALL hold the mounts of the file as a JSON list of `src`, `dst` and `readonly`, or `[]` when the file has none.

#### Scenario: Mounts added and removed
- **GIVEN** `truenas` has `mounts` `[]`
- **WHEN** the file gives `truenas` the mounts of the example file and the backend starts
- **THEN** `truenas` has `mounts` `[{"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": true}]`
- **WHEN** the file drops `mounts` and the backend starts again
- **THEN** `truenas` has `mounts` `[]`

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

### Requirement: Allowed repos list
`allowed_repos` SHALL be a list of non-empty strings. The backend SHALL not start when an entry is empty or not a string. A file without `allowed_repos` SHALL allow no push.

#### Scenario: File without the key
- **WHEN** `config.yaml` has only `organizations`
- **THEN** the backend starts, and `push_branch` allows no repository

#### Scenario: Empty entry
- **WHEN** `allowed_repos` holds `""`
- **THEN** the backend does not start, and the error names `allowed_repos`

#### Scenario: Two masks
- **WHEN** `allowed_repos` holds `git@github.com:truenas/*` and `https://gitlab.example.com/ix/*`
- **THEN** the backend starts with both masks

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
