# Tasks

## 1. Playbook

- [x] 1.1 In `ansible/playbook.yml`, add a `stat` task on `/usr/lib/systemd/system/middlewared.service` before "Mount the work directory", with a comment that the TrueNAS middleware brings up the network on boot, reads the work directory before that, deadlocks with an automount, and regenerates `/etc/fstab`; set the fact `use_mount_units` from the stat; build the list `nfs_mounts` (work directory, `/root/.claude`, organization `mounts`) once and replace the three `ansible.posix.mount` tasks with one loop over it, gated by `when: not use_mount_units`, with the same options; verify `ansible-playbook --syntax-check ansible/playbook.yml` passes in the `check` image
- [x] 1.2 Add `ansible/nfs.mount.j2` (`After=middlewared.service`, `What`, `Where`, `Type=nfs`, `Options=vers=3,local_lock=all` plus `,ro` for a readonly entry, `WantedBy=remote-fs.target`); add tasks, gated by `use_mount_units`, that run `systemd-escape -p` on each `dst` of `nfs_mounts` with `changed_when: false`, write the unit files, and enable and start `<name>.mount` with `daemon_reload: true`; verify in the `check` image that the template renders `root-work.mount`, `root-.claude.mount` and `root-.config-git.mount` with `ro` as the spec scenario lists
- [x] 1.3 In `ansible/codeg-server.service.j2`, render `After=network.target <workdir unit>.mount` and `RequiresMountsFor=/root/.claude` when the file exists, and the current `After=network.target` and `RequiresMountsFor={{ workdir }} /root/.claude` otherwise; verify both renderings in the `check` image
- [x] 1.4 README: in the provisioning paragraph, add that on a VM with `/usr/lib/systemd/system/middlewared.service` the mounts are systemd units because the middleware regenerates `/etc/fstab`, and that every mount there is a plain mount after middlewared, empty before that; verify the paragraph still describes the fstab automount as the default
- [x] 1.5 `docker compose up -d --build`, then "Provision again" on an already provisioned TrueNAS VM; verify the run ends with `Provisioned`, `/etc/systemd/system` on the VM has the unit files, `systemctl is-enabled root-work.mount root-.claude.mount` prints `enabled` twice, and `systemctl show -p After codeg-server` lists `root-work.mount`
- [x] 1.6 "Provision again" on a provisioned Ubuntu pet VM; verify `PLAY RECAP` shows `changed=0` and `/etc/fstab` still has `x-systemd.automount` on the work directory line

## 2. Integration

- [x] 2.1 Reboot a provisioned TrueNAS VM; verify the boot completes, `systemctl is-active middlewared` and `systemctl is-active codeg-server` print `active`, `ls /root/work` shows the work directory content, and `/etc/fstab` has no `192.168.0.3:` line
- [x] 2.2 Create a new VM in the UI; verify the first run ends with `Provisioned` and `PLAY RECAP` of a second run shows `changed=0`
