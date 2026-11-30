# Spec Delta

## MODIFIED Requirements

### Requirement: Config file format
`config.yaml` SHALL have one key `organizations`. It maps each organization name to `title`, `type`, `template`, `dst`, and the optional `mounts` and `overlay`. `type` SHALL be `cattle` or `pet`. `title`, `type`, `template` and `dst` SHALL be required, non-empty strings. `overlay` SHALL have the optional members `individual` (`src`, `directories`), `shared` (`src`) and `fallback` (`src`). vm-herd sends `individual` and `fallback` with each cattle mount and `shared` with the bind of each new VM.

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

## ADDED Requirements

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
