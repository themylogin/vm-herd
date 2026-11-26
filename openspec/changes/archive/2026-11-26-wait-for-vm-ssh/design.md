# Design

## Context

See proposal.md - Why. `vm_herd/ips.py` starts a run when the first IP of a VM arrives. The VM reports its IP during boot, before `sshd` listens. `ansible/playbook.yml` has `gather_facts: false`, so the task "Mount the work directory" opens the first SSH connection. `ansible/ansible.cfg` sets no SSH retries, so one refused connection marks the host `UNREACHABLE` and ends the run.

Observed in ansible-core 2.22.0, the version in `uv.lock`: the action `ansible.builtin.wait_for_connection` runs the `ping` module over the normal connection in a loop. It catches every exception, resets the connection, sleeps `sleep` seconds and tries again until `timeout` seconds pass. Then it fails with `timed out waiting for ping module test: <last error>`. It reports `changed: false`.

## Goals / Non-Goals

**Goals:**
- The first run of a booting VM succeeds without "Provision again".
- A VM that never accepts SSH still ends in `failed` within a fixed time.

**Non-Goals:**
- A wait in the backend before it starts `ansible-playbook`.
- Retries for tasks after the wait. A connection that drops later fails the run as before.

## Decisions

### `wait_for_connection` as the first task

Add this task before "Mount the work directory":

```yaml
- name: Wait for SSH
  ansible.builtin.wait_for_connection:
    sleep: 2
    timeout: 300
```

The wait uses the same user, key, SSH arguments and interpreter as the later tasks. A success means the next task can connect and run Python, not only that port 22 is open.

Alternatives:
- `retries` under `[ssh_connection]` in `ansible.cfg`. Rejected: the SSH plugin backs off up to 30 seconds per attempt, so 6 retries cover only about 1.5 minutes. It also retries every later task, which hides real network faults.
- A Python wait in `vm_herd/provision.py` that probes port 22 first. Rejected: it duplicates what Ansible does, and an open port does not mean `sshd` accepts the key yet.
- `ansible.builtin.wait_for` with `delegate_to: localhost` on port 22. Rejected for the same reason as the port probe.

### 300 seconds, every 2 seconds

The codeg health wait uses 2 seconds, so the run output has the same rhythm. 300 seconds covers a slow first boot with cloud-init. It is also short enough that a broken VM shows `failed` within 5 minutes. The default of 600 seconds is longer than any boot observed here.

## Risks / Trade-offs

- [A VM with a wrong key waits 300 seconds before it fails] → The failure message holds the last SSH error, `Permission denied`. The user sees the cause in the output.
- [The wait prints no line until it ends] → The run output shows `TASK [Wait for SSH]` while it waits. The state stays `running` with the spinner.
