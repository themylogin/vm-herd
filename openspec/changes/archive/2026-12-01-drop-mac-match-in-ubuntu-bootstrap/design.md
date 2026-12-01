# Design

## Context

See proposal.md - Why. Facts measured on the VM `developer` (Ubuntu 26.04.1, systemd 259, netplan 1.2, nfs-common 2.8.5):

- Subiquity writes `/etc/netplan/00-installer-config.yaml` with `match: macaddress: <template MAC>` and `set-name: enp0s3`. The clone has another MAC, so the generated `10-netplan-enp0s3.network` matches nothing. DHCP comes from dracut's catch-all `zzzz-dracut-default.network`.
- Netplan's generator enables `systemd-networkd-wait-online` only for a non-optional interface it can match at boot (`_netplan_networkd_generate_wait_online` in `src/gen-networkd.c`). With no match it writes only `ConditionPathIsSymbolicLink=/run/systemd/generator/network-online.target.wants/systemd-networkd-wait-online.service`, and the unit is skipped.
- `netplan generate --root-dir /tmp/x` with the same YAML minus `match` and `set-name` creates that symlink and a drop-in with `ExecStart=/lib/systemd/systemd-networkd-wait-online --any --dns -o routable -i enp0s3`.
- `mount.nfs` exits in 0.012 s on `Network is unreachable`; `retry=` does not cover this error. `codeg-server.service` has `RequiresMountsFor=/root/work /root/.claude`, so a failed mount cancels its start job.

## Goals / Non-Goals

**Goals:**
- `network-online.target` on a clone waits for the DHCP lease of the primary interface.

**Non-Goals:**
- Retries inside the mount units or `codeg-server.service`. With a real `network-online.target` the boot order is correct.
- Repair of clones that already exist. The bootstrap playbook runs against the template only.
- Any change to `ansible/playbook.yml`.

## Decisions

**Overwrite the subiquity file, not a new file next to it.** Netplan merges YAML files, so a second file cannot remove `match` from the netdef `enp0s3`. The playbook writes the full content of `/etc/netplan/00-installer-config.yaml` with `ansible.builtin.copy`. A fresh subiquity install always uses this file name, so no lookup of other files is needed.

**Interface name from facts.** The play gathers facts. The entry uses `ansible_facts['default_ipv4']['interface']` as its key. This holds `enp0s3` on a VirtualBox VM and still works on an image with another name. The name is stable across clones; only the MAC changes.

**Mode 0600.** Netplan warns about a world-readable config and newer versions refuse it. The subiquity file already has `0600`.

**`netplan generate` only after a change.** The task runs `netplan generate` with `when: <copy result>.changed`. It writes the generator output and reloads systemd but does not touch the running network, so the SSH session of the run survives. The next boot runs the generator again on its own. Alternative `netplan apply`: rejected, it restarts networkd and can drop the connection mid-run.

## Risks / Trade-offs

- [DHCP never answers on a clone] → `systemd-networkd-wait-online` gives up after 120 s and the boot continues; the mounts then fail as today.
- [An image with a different netplan file name] → the playbook adds a second file and netplan merges both; the old `match` stays. Not a case for the subiquity image this playbook targets.
- [A clone made before this change] → not fixed; the user replaces `/etc/netplan/00-installer-config.yaml` by hand or re-clones.

## Migration Plan

Run the bootstrap playbook against the template VM once more, shut it down, and clone from it. Rollback: restore the previous file with `netplan generate`.
