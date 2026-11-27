## MODIFIED Requirements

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
