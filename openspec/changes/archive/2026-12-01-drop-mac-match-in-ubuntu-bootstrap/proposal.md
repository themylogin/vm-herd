# Proposal

## Why

A VM cloned from the Ubuntu template boots with `network-online.target` reached before DHCP. The subiquity netplan file matches the template's MAC address. A clone has another MAC, so netplan sees no interface and disables `systemd-networkd-wait-online`. The NFS mounts then run with no address, `mount.nfs` exits at once, and `codeg-server` never starts.

## What Changes

- `contrib/ubuntu/playbook.yml` replaces the subiquity netplan file with one that names the interface and has no `match` or `set-name`.
- The playbook runs `netplan generate` after the file changes, so the image enables `systemd-networkd-wait-online` on the next boot.
- A VM cloned from an image bootstrapped this way waits for a DHCP lease before it mounts NFS and starts `codeg-server`.

Out of scope: VMs cloned before this change. They keep the old file until the user re-clones them or edits `/etc/netplan` by hand.

## Capabilities

### New Capabilities
- `ubuntu-bootstrap`: what `contrib/ubuntu/playbook.yml` guarantees on a freshly installed Ubuntu image that serves as the VM template.

### Modified Capabilities

## Impact

- `contrib/ubuntu/playbook.yml`: two tasks.
- No change to `ansible/playbook.yml`, the backend, or the frontend.
- A template re-bootstrapped with the new playbook fixes every later clone.
