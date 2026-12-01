# Tasks

## 1. Netplan in the bootstrap playbook

- [x] 1.1 Add a task to `contrib/ubuntu/playbook.yml` after "Install base packages" that writes `/etc/netplan/00-installer-config.yaml` with `ansible.builtin.copy`, mode `0600`, content `network: {version: 2, ethernets: {<ansible_facts['default_ipv4']['interface']>: {dhcp4: true, dhcp6: true}}}` in block YAML, registered as `netplan_config`, tag `netplan`. Verify with `ansible-playbook --syntax-check` in the check image.
- [x] 1.2 Add a task `netplan generate` with `ansible.builtin.command`, `when: netplan_config.changed`, tag `netplan`. Verify with `ansible-playbook --syntax-check`.
- [x] 1.3 Run the playbook against the template VM with `--tags netplan`. Verify the file holds `enp0s3:`, `dhcp4: true`, `dhcp6: true` and no `match` or `set-name`; `stat -c %a` prints `600`; `/run/systemd/generator/network-online.target.wants/systemd-networkd-wait-online.service` exists. Run it again and verify both tasks report `ok`.
- [x] 1.4 Clone the template, boot the clone and verify `systemctl show -p ActiveState systemd-networkd-wait-online` prints `active`, the journal shows the DHCPv4 lease before `Mounting root-work.mount`, and `systemctl is-active codeg-server` prints `active`.
- [x] 1.5 Add one sentence as a comment above the netplan task in `contrib/ubuntu/playbook.yml` that says why the netplan file has no MAC match. Verify the sentence reads as a "why".
