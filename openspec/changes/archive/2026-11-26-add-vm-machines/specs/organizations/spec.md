# Spec Delta

## MODIFIED Requirements

### Requirement: Config file format
`config.yaml` SHALL have one key `organizations`. It maps each organization name to `title`, `type`, `template` and `dst`. `type` SHALL be `cattle` or `pet`. `template` SHALL be a glob over daemon template names, in the style of `fnmatch`: `*` matches any text, `?` one character. All four fields SHALL be required, non-empty strings.

#### Scenario: Example file
- **GIVEN** `config.yaml` is
  ```yaml
  organizations:
    truenas:
      title: TrueNAS
      type: cattle
      template: "TrueNAS-*"
      dst: /home/themylogin/Dev/truenas
    personal:
      title: Personal
      type: pet
      template: Ubuntu-CLI
      dst: /home/themylogin/Dev/%s
  ```
- **WHEN** the backend starts
- **THEN** the backend accepts the file

#### Scenario: Exact template name
- **GIVEN** `personal` has `template: Ubuntu-CLI`
- **WHEN** the daemon lists `Ubuntu-CLI` and `Ubuntu-CLI-old`
- **THEN** only `Ubuntu-CLI` is a template of `personal`

### Requirement: Organization table sync
On each start, the backend SHALL store every organization of `config.yaml` in the `organization` table with `name`, `title`, `order`, `type`, `template` and `dst`. `order` is the position in the file, from 0. A known name SHALL keep its `id`. Its `title`, `order`, `type`, `template` and `dst` SHALL follow the file. A row whose name is no longer in the file SHALL stay unchanged.

#### Scenario: New organization
- **GIVEN** the table has `truenas` with id 1
- **WHEN** the backend starts with `personal` added to the file
- **THEN** the table has `truenas` with id 1 and `personal` with a new id, `type` `pet`, `template` `Ubuntu-CLI` and `dst` `/home/themylogin/Dev/%s`

#### Scenario: Title and order change
- **WHEN** the file renames `truenas` to `title: iX` and moves it to the second position
- **THEN** after the next start, `truenas` has title `iX` and order 1

#### Scenario: dst change
- **WHEN** the file changes the `dst` of `truenas` to `/home/themylogin/Dev/ix`
- **THEN** after the next start, `truenas` has `dst` `/home/themylogin/Dev/ix`

#### Scenario: template change
- **WHEN** the file changes the `template` of `truenas` to `TrueNAS-25.*`
- **THEN** after the next start, `truenas` has `template` `TrueNAS-25.*`

#### Scenario: Organization removed from the file
- **GIVEN** the table has `personal`
- **WHEN** the backend starts with a file without `personal`
- **THEN** the `personal` row is unchanged
