# Proposal

## Why

A provisioned VM has its mounts but no codeg. The user has to install codeg and claude-agent-acp by hand before the VM tab shows a workspace. vm-herd-bak shipped both as tar archives and installed them with a `codeg-server` systemd unit during provisioning. vm-herd needs the same result from its Ansible playbook.

## What Changes

- New top-level directory `contrib` with `codeg/` and `claude-agent-acp/`, copied from `vm-herd-bak/ansible`. Each holds the playbook that builds its archive and the archive itself (`codeg.tar`, `claude-agent-acp.tar`). git ignores the archives.
- Compose mounts `./contrib` read-only into the backend container at `/app/contrib`, next to the `ansible` directory of the image.
- The provisioning playbook unpacks both archives at `/` on the VM after the mounts.
- The playbook installs `/etc/systemd/system/codeg-server.service` the way vm-herd-bak did: it runs `/opt/codeg/codeg-server` with `CODEG_TOKEN` and `CODEG_STATIC_DIR=/opt/codeg/web`, restarts always, starts at boot, and orders itself after the two mounts. The playbook enables and starts the unit and restarts it when the unit file or an archive changed.
- The token comes from `CODEG_BEARER`, which the backend already has.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: new requirements for the contrib directory, the archive installation and the codeg server unit. Existing requirements stay as they are.

## Impact

- New `contrib/` directory (two playbooks, two ignored archives, about 620 MB on disk).
- `.gitignore`: ignore `contrib/*/*.tar`.
- `compose.yaml`: one more backend volume.
- `ansible/playbook.yml`: two `unarchive` tasks, one unit file task, one `systemd_service` task, one restart handler. New `ansible/codeg-server.service.j2`.
- `README.md`: contrib paragraph (what the archives are, how to rebuild them) and the codeg step in the provisioning paragraph.
- No Python, database or frontend change. Unit and e2e tests keep their own test playbook and are not affected.
