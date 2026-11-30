# Spec Delta

## ADDED Requirements

### Requirement: Codeg reachable notification
The backend SHALL send the notification `codeg_reachable` to every connected client when a polling request to the codeg of a VM succeeds after the VM was unreachable. Its params SHALL be `{"id": <VM id>}`.

#### Scenario: Two clients see the return
- **GIVEN** two clients are connected, and VM 1 is running and unreachable
- **WHEN** a polling request to the codeg of VM 1 succeeds
- **THEN** both clients receive `{"jsonrpc": "2.0", "method": "codeg_reachable", "params": {"id": 1}}`
