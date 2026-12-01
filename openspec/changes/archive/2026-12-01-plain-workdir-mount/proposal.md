# Proposal

## Why

A provisioned TrueNAS VM hangs at boot. middlewared starts before the network and reads the work directory. The work directory is a systemd automount, so the read waits for an NFS mount that needs the network. The network comes from middlewared, which is the process that waits. Nothing resolves the wait.

## What Changes

- On a VM that has `/usr/lib/systemd/system/middlewared.service`, the playbook writes no `/etc/fstab` lines. The middleware regenerates `/etc/fstab` when it starts, so lines there do not survive a boot. The three kinds of mounts become systemd mount units in `/etc/systemd/system`.
- On such a VM, every mount is a plain mount unit ordered after `middlewared.service`, not an automount. Before middlewared has brought up the network, a process that reads a mount point sees an empty directory and continues.
- On every other VM, all mounts keep the current `/etc/fstab` automount lines.
- On a TrueNAS VM, `codeg-server.service` orders itself after the work directory mount unit with `After=`, not `RequiresMountsFor=`. A failed work directory mount no longer cancels codeg-server. `RequiresMountsFor=/root/.claude` stays. Other VMs keep `RequiresMountsFor=` on both.
- The playbook marks this as a quirk for the TrueNAS middleware, which brings up the network on boot, deadlocks with an automount, and regenerates `/etc/fstab`. It is not a general practice.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: "Playbook content" describes the mounts of a TrueNAS VM as plain systemd mount units that never block a process before the network; "codeg server unit" orders after that mount without requiring it on a TrueNAS VM.

## Impact

- `ansible/playbook.yml`: a check for `/usr/lib/systemd/system/middlewared.service`; the fstab tasks run without it; with it, tasks that name, write, enable and start mount units; a comment that explains the quirk.
- `ansible/nfs.mount.j2`: new unit template.
- `ansible/codeg-server.service.j2`: on a TrueNAS VM `After=` with the work directory mount unit and `RequiresMountsFor=/root/.claude`; unchanged otherwise.
- `README.md`: the provisioning paragraph describes the quirk.
- No Python, database, Compose or frontend change.
