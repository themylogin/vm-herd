# ubuntu-bootstrap Specification

## Purpose

Defines what the bootstrap playbook in `contrib/ubuntu` guarantees on a freshly installed Ubuntu image that serves as the VM template.

## Requirements

### Requirement: Netplan without a MAC match
The bootstrap playbook SHALL write `/etc/netplan/00-installer-config.yaml` with one ethernet entry named after the interface that holds the default route, with `dhcp4: true` and `dhcp6: true`, and without `match` or `set-name`. The file SHALL have mode `0600`. The playbook SHALL run `netplan generate` when the file changed. On a clone with another MAC address, netplan SHALL enable `systemd-networkd-wait-online`, so `network-online.target` waits for a DHCP lease.

#### Scenario: Fresh image
- **GIVEN** a fresh Ubuntu 26.04 install whose `/etc/netplan/00-installer-config.yaml` holds `match: macaddress: 08:00:27:c4:7f:4e` and `set-name: enp0s3`
- **WHEN** the bootstrap playbook ends with success
- **THEN** the file holds `enp0s3:` with `dhcp4: true` and `dhcp6: true` and no `match` or `set-name` line
- **AND** `stat -c %a /etc/netplan/00-installer-config.yaml` prints `600`
- **AND** `/run/systemd/generator/network-online.target.wants/systemd-networkd-wait-online.service` exists

#### Scenario: Clone with another MAC address
- **GIVEN** a VM cloned from the bootstrapped image, with MAC address `08:00:27:c9:2a:c7` and NFS mounts with `_netdev`
- **WHEN** the VM boots
- **THEN** `systemctl show -p ActiveState systemd-networkd-wait-online` prints `active`
- **AND** the journal shows the DHCPv4 lease of `enp0s3` before `Mounting root-work.mount`
- **AND** `codeg-server` is active after the boot

#### Scenario: Second run changes nothing
- **GIVEN** the bootstrap playbook ended with success
- **WHEN** the same playbook runs again
- **THEN** the netplan task reports no change and `netplan generate` does not run
