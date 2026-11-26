# Spec Delta

## ADDED Requirements

### Requirement: Wait for SSH
Before its first task on the VM, the playbook SHALL wait until an SSH connection to the VM succeeds. It SHALL try again every 2 seconds for at most 300 seconds, then fail the run. A refused, reset or timed-out connection during the wait SHALL not fail the run. The wait SHALL report no change.

#### Scenario: VM still booting
- **GIVEN** the backend starts a run for `box` at `192.168.0.42` right after the IP resolution
- **AND** `sshd` on the VM refuses connections for the first 40 seconds
- **WHEN** the run executes
- **THEN** the run connects once `sshd` accepts and ends with success
- **AND** the output holds no `UNREACHABLE` line

#### Scenario: SSH never answers
- **GIVEN** the VM at `192.168.0.42` does not accept SSH connections
- **WHEN** 300 seconds pass in the wait
- **THEN** the run fails and its output says the wait timed out

#### Scenario: VM already up
- **GIVEN** the VM `box` accepts SSH connections
- **WHEN** the user clicks "Provision again"
- **THEN** the wait ends at the first attempt and reports no change
