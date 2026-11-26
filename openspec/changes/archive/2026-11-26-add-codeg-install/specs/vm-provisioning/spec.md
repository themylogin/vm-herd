# Spec Delta

## ADDED Requirements

### Requirement: Contrib directory
The repository SHALL hold a `contrib` directory with `codeg/codeg.tar` and `claude-agent-acp/claude-agent-acp.tar`, next to the playbook that builds each archive. git SHALL ignore the archives. Compose SHALL mount `contrib` read-only into the backend container at `/app/contrib`, so the playbook at `/app/ansible/playbook.yml` finds the archives at `../contrib` in the image as in the repository.

#### Scenario: Archives in the container
- **GIVEN** `contrib/codeg/codeg.tar` exists on the workstation
- **WHEN** the backend container runs
- **THEN** it reads `/app/contrib/codeg/codeg.tar` and cannot write it

#### Scenario: Archives stay out of git
- **GIVEN** `contrib/codeg/codeg.tar` and `contrib/claude-agent-acp/claude-agent-acp.tar` exist
- **WHEN** the user runs `git status`
- **THEN** neither archive is listed

#### Scenario: Archive missing
- **GIVEN** `contrib/claude-agent-acp/claude-agent-acp.tar` does not exist
- **WHEN** a run starts
- **THEN** the run fails and its output names `claude-agent-acp.tar`

### Requirement: Provisioning archives
After the mounts, the playbook SHALL unpack `codeg.tar` and `claude-agent-acp.tar` from `contrib` at `/` on the VM. Each archive holds its members under `opt/` and `usr/`, so they land at `/opt/codeg`, `/opt/claude-agent-acp` and `/usr/local/bin/claude-agent-acp`. An archive whose content the VM already holds SHALL report no change.

#### Scenario: Archives unpacked
- **WHEN** a run ends with success
- **THEN** `/opt/codeg/codeg-server`, `/opt/codeg/web` and `/usr/local/bin/claude-agent-acp` exist on the VM

#### Scenario: Second run
- **GIVEN** a run unpacked both archives
- **WHEN** the same run executes again with unchanged archives
- **THEN** the archive tasks report no change

#### Scenario: New archive
- **GIVEN** the user replaced `contrib/codeg/codeg.tar` with a newer build
- **WHEN** the user clicks "Provision again"
- **THEN** the VM gets the new `/opt/codeg` content without a new VM

### Requirement: codeg server unit
The playbook SHALL write `/etc/systemd/system/codeg-server.service` after the archives. The unit SHALL run `/opt/codeg/codeg-server` with `CODEG_TOKEN` set to `CODEG_BEARER` and `CODEG_STATIC_DIR` set to `/opt/codeg/web`. It SHALL start with `multi-user.target`, order itself after the two mounts, restart always after 5 seconds, and set `StartLimitIntervalSec=0`. The playbook SHALL enable and start the unit, and SHALL restart it when the unit file or an archive changed.

#### Scenario: Unit after a run
- **GIVEN** `CODEG_BEARER` is `secret`
- **WHEN** a run ends with success
- **THEN** `systemctl is-active codeg-server` prints `active` on the VM
- **AND** `systemctl is-enabled codeg-server` prints `enabled`
- **AND** the unit holds `ExecStart=/opt/codeg/codeg-server`, `CODEG_TOKEN=secret` and `CODEG_STATIC_DIR=/opt/codeg/web`

#### Scenario: Server comes back after a crash
- **WHEN** the codeg server exits with an error on a running VM
- **THEN** systemd starts it again after 5 seconds, however often it crashes

#### Scenario: Server starts at boot
- **WHEN** the VM reboots
- **THEN** the codeg server runs with no action by the user
- **AND** the VM tab shows the codeg workspace once the backend knows the IP

#### Scenario: New archive restarts the server
- **GIVEN** the codeg server runs on the VM
- **WHEN** a run unpacks a changed `codeg.tar`
- **THEN** the run restarts `codeg-server.service`

#### Scenario: Token with special characters
- **GIVEN** `CODEG_BEARER` contains `"`, `\` or `%`
- **WHEN** a run ends with success
- **THEN** `systemctl show -p Environment codeg-server` shows the exact token
