# Spec Delta

## MODIFIED Requirements

### Requirement: Config file format
`config.yaml` SHALL have one key `organizations`. It maps each organization name to `title`, `type`, `template`, `dst` and an optional `overlay`. `type` SHALL be `cattle` or `pet`. `template` SHALL be a glob over daemon template names, in the style of `fnmatch`: `*` matches any text, `?` one character. `title`, `type`, `template` and `dst` SHALL be required, non-empty strings. `overlay` SHALL have the shape of the vm-herd-fs `mount` param: an optional `individual` with `src` and `directories`, and an optional `shared` with `src`.

#### Scenario: Example file
- **GIVEN** `config.yaml` is
  ```yaml
  organizations:
    truenas:
      title: TrueNAS
      type: cattle
      template: "TrueNAS-*"
      dst: /home/themylogin/Dev/truenas
      overlay:
        individual:
          src: /home/themylogin/Dev/.vm-herd/overlay/truenas
          directories: [".idea"]
        shared:
          src: /home/themylogin/Dev/.vm-herd/shared/truenas
    personal:
      title: Personal
      type: pet
      template: Ubuntu-CLI
      dst: /home/themylogin/Dev/%s
  ```
- **WHEN** the backend starts
- **THEN** the backend accepts the file

#### Scenario: Overlay with one member
- **GIVEN** `truenas` has `overlay: {shared: {src: /home/themylogin/Dev/.vm-herd/shared/truenas}}`
- **WHEN** the backend starts
- **THEN** the backend accepts the file

#### Scenario: Exact template name
- **GIVEN** `personal` has `template: Ubuntu-CLI`
- **WHEN** the daemon lists `Ubuntu-CLI` and `Ubuntu-CLI-old`
- **THEN** only `Ubuntu-CLI` is a template of `personal`

### Requirement: Config validation
The backend SHALL validate `config.yaml` on start and SHALL not start when the file is invalid. The error SHALL name the problem. A file is invalid when it has no organization, an unknown key, a duplicate organization name, or an unknown `type`. It is also invalid when `dst` is not an absolute path, contains a NUL byte, or is a `pet` `dst` without `%s`. It is also invalid when a `pet` has an `overlay`, when an overlay `src` is not an absolute path, or when `directories` is empty or holds a name with `/`. The backend SHALL not check that `dst` or an overlay `src` exists.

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

#### Scenario: Pet with overlay
- **WHEN** `personal` has `type: pet` and an `overlay`
- **THEN** the backend does not start, and the error names `overlay`

#### Scenario: Relative overlay src
- **WHEN** `truenas` has `overlay: {individual: {src: overlay, directories: [".idea"]}}`
- **THEN** the backend does not start

#### Scenario: Unknown overlay key
- **WHEN** `truenas` has `overlay: {squash: {uid: 1000}}`
- **THEN** the backend does not start

### Requirement: Organization table sync
On each start, the backend SHALL store every organization of `config.yaml` in the `organization` table with `name`, `title`, `order`, `type`, `template`, `dst` and `overlay`. `order` is the position in the file, from 0. `overlay` SHALL be the overlay of the file as JSON, or `NULL` when the file has none. A known name SHALL keep its `id`. Its `title`, `order`, `type`, `template`, `dst` and `overlay` SHALL follow the file. A row whose name is no longer in the file SHALL stay unchanged.

#### Scenario: New organization
- **GIVEN** the table has `truenas` with id 1
- **WHEN** the backend starts with `personal` added to the file
- **THEN** the table has `truenas` with id 1 and `personal` with a new id, `type` `pet`, `template` `Ubuntu-CLI`, `dst` `/home/themylogin/Dev/%s` and `overlay` `NULL`

#### Scenario: Title and order change
- **WHEN** the file renames `truenas` to `title: iX` and moves it to the second position
- **THEN** after the next start, `truenas` has title `iX` and order 1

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
