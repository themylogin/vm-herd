# Spec Delta

## MODIFIED Requirements

### Requirement: Config file format
`config.yaml` SHALL have one key `organizations`. It maps each organization name to `title`, `type`, `template`, `dst` and an optional `overlay`. `type` SHALL be `cattle` or `pet`. `title`, `type`, `template` and `dst` SHALL be required, non-empty strings. `overlay` SHALL have the optional members `individual` (`src`, `directories`), `shared` (`src`) and `fallback` (`src`). vm-herd sends `individual` and `fallback` with each cattle mount and `shared` with the bind of each new VM.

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

### Requirement: Overlay validation
The backend SHALL not start when a `pet` organization has an `overlay`. It SHALL also not start when an overlay `src` is not an absolute path, when `directories` is empty or holds a name with `/`, or when `fallback` has a key other than `src`. The error SHALL name the problem.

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

## ADDED Requirements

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
