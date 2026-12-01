# Design

## Context

See proposal.md - Why. The constraint: middlewared brings up DHCP on the VM itself and must not wait for any mount. No network exists before it runs. middlewared starts fine from an empty work directory; the user confirmed this after removing the fstab lines by hand. The middleware also regenerates `/etc/fstab` when it starts, so fstab lines on a TrueNAS VM do not survive a boot. This is a quirk of the TrueNAS middleware. The fstab automount stays the normal practice, and only a VM with `/usr/lib/systemd/system/middlewared.service` gets the exception.

## Goals / Non-Goals

**Goals:**
- On a TrueNAS VM, no process ever blocks on the work directory before the network is up.
- Every other VM keeps the current behavior, byte for byte.

**Non-Goals:**
- An early network on the VM. middlewared owns DHCP.
- Any change to `/root/.claude`, the organization mounts, or the work directory of a VM without middlewared.

## Decisions

**Detection by file, not by template name.** The playbook runs `ansible.builtin.stat` on `/usr/lib/systemd/system/middlewared.service` and registers the result. The fact `use_mount_units` holds the result, and every later difference keys on it. A template glob or an organization flag would need config and would drift from what the VM runs.

**A comment at the detection task.** The playbook says in a comment that the TrueNAS middleware brings up the network on boot, reads the work directory before that, and deadlocks with an automount. Without it, the two mount variants look like an oversight, and someone removes one.

**systemd units instead of fstab on a TrueNAS VM.** Anything in `/etc/fstab` is gone after middlewared starts. Unit files in `/etc/systemd/system` are the one place systemd reads mounts from that middlewared leaves alone. The playbook names each unit with `systemd-escape -p` on the VM (`/root/.claude` → `root-.claude`), writes `<name>.mount` from `nfs.mount.j2`, and enables and starts it with `daemon_reload`. systemd creates a missing mount point itself. `WantedBy=remote-fs.target` is the unit form of `nofail`: a failed mount does not hold the boot. systemd adds the network ordering for `Type=nfs` on its own, so no `_netdev` equivalent is needed. The playbook does not remove old fstab lines on a TrueNAS VM; middlewared removes them at the next boot, and until then a unit file in `/etc/systemd/system` wins over the generated one.

**Plain mounts on a TrueNAS VM, automounts everywhere else.** An automount is an autofs trap: the first reader waits until the mount unit ran. The work directory has a reader before the network, so it cannot be a trap. A plain mount unit with `After=middlewared.service` starts once middlewared is up; before that the mount point is an empty local directory, and reads return at once. `network-online.target` is no use as an order point on TrueNAS, since nothing there holds it back until DHCP is done, and a mount unit gives up after 90 seconds. middlewared is the process that brings the address, so its unit is the order point. `mount.nfs` retries the connection for 2 minutes by default, which covers a DHCP lease that arrives a little after middlewared reports active. The other two kinds of mounts get the same plain unit: an automount would only buy a retry when the NFS server does not answer at boot, and the workstation is the VM host, so that case has no VM to boot. Every other VM keeps its fstab lines untouched. The playbook builds the list of mounts once and feeds it either to one `ansible.posix.mount` loop or to the unit tasks.

Alternatives rejected: `soft` with a short timeout does not help, since the trap blocks before any NFS request exists. Ordering middlewared after the mount is a cycle, because the mount needs the network that middlewared creates.

**`After=` instead of `RequiresMountsFor=` for the work directory of a TrueNAS VM.** `RequiresMountsFor` adds `Requires=`; a failed mount then cancels codeg-server at boot. `After=` keeps the order and drops the requirement, so codeg-server runs and the user sees the empty folder. The mount unit name is what `systemd-escape -p --suffix=mount <workdir>` prints on the VM, for example `root-work.mount`. The playbook runs that command once, only on a TrueNAS VM, with `changed_when: false`, and the template picks the `After=`/`RequiresMountsFor=` lines with a Jinja condition on the stat result. `RequiresMountsFor=/root/.claude` stays. Other VMs keep `RequiresMountsFor={{ workdir }} /root/.claude`.

**No cleanup of old fstab lines on a TrueNAS VM.** middlewared removes them at the next boot. Until then the fstab-generated automount stays active, and a unit file in `/etc/systemd/system` with the same name takes precedence after `daemon-reload`.

## Risks / Trade-offs

- [Work directory of a TrueNAS VM missing after a boot with the workstation down] → The user runs "Provision again" after the workstation returns. The run ends with the mount in place.
- [The work directory mount fails at boot because the DHCP lease arrives more than 2 minutes after middlewared is active] → "Provision again" or `systemctl start root-work.mount`. If it shows up in practice, add `retry=` to the options.
- [A TrueNAS VM provisioned before this change still has the fstab automount active until its next reboot] → The unit files take precedence after `daemon-reload`; the reboot that follows the migration clears the rest.
- [Work directory shows up after codeg-server starts] → Not possible: `After=<mount unit>` holds codeg-server until the mount unit finished, with success or with failure.

## Migration Plan

Rebuild the backend image, then "Provision again" on every provisioned TrueNAS VM, then reboot each of them. Other VMs report no change. Rollback: restore the previous playbook and template and run "Provision again".
