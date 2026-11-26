# Spec Delta

## ADDED Requirements

### Requirement: Run ends with the VM
When the user deletes a VM whose provision state is `running`, the backend SHALL end the playbook process before it destroys the machine. No provision notification for that VM SHALL follow.

#### Scenario: Delete during a run
- **GIVEN** a run for `box` is active
- **WHEN** the user deletes `box`
- **THEN** the `ansible-playbook` process of the run is gone before the backend sends `destroy_vm`
- **AND** no client receives `provision_output` or `vm_updated` for `box` afterwards
