## MODIFIED Requirements

### Requirement: Config file format
`config.yaml` SHALL have one key `organizations`. It maps each organization name to `title`, `type`, `template`, `dst` and an optional `overlay`. `type` SHALL be `cattle` or `pet`. `template` SHALL be a glob over daemon template names, in the style of `fnmatch`: `*` matches any text, `?` one character. `title`, `type`, `template` and `dst` SHALL be required, non-empty strings. `overlay` SHALL have an optional `individual` with `src` and `directories`, and an optional `shared` with `src`. vm-herd sends `individual` with each mount and `shared` with the bind of each new VM.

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

#### Scenario: Exact template name
- **GIVEN** `personal` has `template: Ubuntu-CLI`
- **WHEN** the daemon lists `Ubuntu-CLI` and `Ubuntu-CLI-old`
- **THEN** only `Ubuntu-CLI` is a template of `personal`
