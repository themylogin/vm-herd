# Proposal

## Why

The backend starts the first provision run as soon as the VM reports an IP. At that point the VM is still booting, and `sshd` refuses the connection. The first task of the playbook then fails with `UNREACHABLE`, and the VM stays `failed` until the user clicks "Provision again".

## What Changes

- The playbook waits for an SSH connection before its first real task. It tries again every 2 seconds and gives up after 300 seconds.
- A refused, reset or timed-out connection during the wait does not fail the run.
- The run fails only when no connection succeeds in 300 seconds. The output then names the timeout.
- No change to the backend, the run trigger or the provision states.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: new requirement "Wait for SSH" that the playbook waits for the VM to accept SSH before the mounts.

## Impact

- `ansible/playbook.yml`: one `ansible.builtin.wait_for_connection` task at the top of the task list.
- `README.md`: the provisioning paragraph names the wait.
- No Python, database, Compose or frontend change. The unit and e2e tests use their own test playbook and stay as they are.
