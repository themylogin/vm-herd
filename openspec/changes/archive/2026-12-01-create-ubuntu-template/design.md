# Design

## Context

See proposal.md - Why. Facts that shape the approach:

- vm-herd-vm runs on the workstation. `create_vm` takes an `iso` path on the workstation, so the ISO must live under `DATA_DIR`, which Compose mounts at `/data` in the backend. The container writes `/data/cache/...` and sends `DATA_DIR/cache/...` to the daemon.
- The daemon has one DVD drive per machine and no console access. The only way to pass an autoinstall config is inside the one ISO.
- `list_vms` reports the VirtualBox state. A reboot keeps `running`; a power-off shows `poweroff`.
- `create_template` fails when the template exists. No daemon method removes a template, and the command does not need one: it refuses an existing name.
- `contrib/ubuntu/playbook.yml` reads `ssh_public_key_file` from `HOME` by default and runs as `root`. The backend has the key pair at `/ssh/id_rsa` and `/ssh/id_rsa.pub`.
- The daemon uses the MAC of a machine to find its lease. A clone gets a new MAC, but it keeps the `/etc/machine-id` of the template, and systemd-networkd derives its DHCP client identifier from it.
- `releases.ubuntu.com/26.04/` holds `ubuntu-26.04-live-server-amd64.iso` and `ubuntu-26.04.1-live-server-amd64.iso` (digest `cc8a95cd...`). The plain 26.04 file goes away with a later point release.

## Goals / Non-Goals

**Goals:**
- One rerunnable command that leaves a fresh `Ubuntu-CLI` template, with no manual step.
- Every daemon call is one that exists today. vm-herd-vm does not change.

**Non-Goals:**
- A UI for the build. It is a shell command.
- Other distributions or other Ubuntu versions. The ISO name and digest are literals in the module.
- A hostname for `cattle` VMs. Their Docker-style names stay in vm-herd only.
- Changes to `ansible/playbook.yml` or to the VM create flow of the UI.

## Decisions

**Remaster the Ubuntu ISO with xorriso, here in vm-herd.** Alternative: a daemon method that remasters on the workstation; rejected, the daemon keeps its one-ISO API and vm-herd already owns the Ubuntu ISO under `DATA_DIR`.

**The remaster details.** Alternatives: a second `cidata` ISO (needs a second DVD drive in the daemon API), a kernel command line typed through the VirtualBox console (no API), `VBoxManage unattended install` (not in the API, and it writes its own user setup). `xorriso -indev <ubuntu.iso> -outdev <remaster> -boot_image any replay -map autoinstall.yaml /autoinstall.yaml -map grub.cfg /boot/grub/grub.cfg`. `-boot_image any replay` keeps the El Torito entries and the hybrid MBR, so the result boots on BIOS and EFI like the original. The command extracts the original `grub.cfg` with `-osirrox on -extract`, inserts ` autoinstall` before ` ---` on each `linux` line and sets `set timeout=1`. Subiquity reads `/autoinstall.yaml` from the root of the medium; `autoinstall` on the kernel line skips its confirmation prompt.

**Cache the remaster as `ubuntu-26.04.1-live-server-amd64-remaster-v1.iso`.** The command writes it only when it is missing, so a rerun skips a 3 GB copy. `v1` is a literal next to the Ubuntu file name; a change to `autoinstall_yaml` or `grub_cfg` bumps it, and the old file stays until the user removes it. The file is shared, so the autoinstall holds nothing per template: hostname `ubuntu`, and the public key of the workstation. xorriso writes to `<remaster>.tmp`; the command renames after a zero exit and removes the `.tmp` on a failure, so an interrupted write never shows as a cached file. A changed `SSH_PUB_KEY` needs a manual delete of the file; the README says so. Alternative: a hash of the key in the file name; rejected, the user asked for the version suffix and the key changes rarely.

**`shutdown: poweroff` marks the end of the install.** The installer powers the machine off instead of a reboot. The command polls `list_vms` every 5 s until the state is `poweroff`, then `eject_iso` and `start_vm`. Alternative: a reboot with a late command that signals over the network; rejected, the daemon already shows the state.

**Login through `user-data`, not `identity`.** `identity` needs a password hash and creates a user nobody uses. `user-data` with `users: [{name: root, ssh_authorized_keys: [...]}]` and `disable_root: false` gives `root` the key without a prefix command. Ubuntu's sshd default `PermitRootLogin prohibit-password` allows the key login. The playbook adds the same key again and reports `ok`.

**One separate client method `create_vm_from_iso`.** It sends `template: null` and `iso`. Changing `create_vm` would add `iso` to the params that the vm-machines spec and the UI tests pin. The method takes the `VmBlock` fields and the ISO path.

**Build machine `template-build-<name>`.** vm-herd machines are `<organization>-<vm>`; this prefix avoids the organizations in use. The command sends `destroy_vm` for it first, so a failed run does not block the next one. `destroy_vm` does nothing for an unknown machine.

**Wait for SSH, not only for the IP.** The lease comes before sshd is up. The command connects to port 22 every 2 s for up to 300 s, like the wait in `ansible/playbook.yml`. The playbook has no wait of its own.

**Hostname through the provision run, pet only.** Every clone boots as `ubuntu`. `vm_herd/provision.py` passes `hostname`: the VM name when the organization type is `pet`, `null` otherwise. The playbook task `ansible.builtin.hostname` runs `when: hostname is not none`, before the mounts. The module writes `/etc/hostname` and sets the live name, so the name survives a reboot and a rerun reports `ok`. A cattle VM keeps its name: TrueNAS VMs own their hostname through the middleware, and the user asked for pet only. Alternative: a hostname in the template or in the autoinstall; rejected, the remaster is shared.

**Reset `/etc/machine-id` before the power-off.** Without this, two clones share a DHCP client identifier and dhcpd hands them one address. An empty `/etc/machine-id` makes systemd write a new one on the first boot. The command runs `truncate -s 0 /etc/machine-id && systemctl poweroff` over SSH with `StrictHostKeyChecking=no` and `UserKnownHostsFile=/dev/null`, then waits for `poweroff` in `list_vms`. The exit code of that `ssh` does not matter; the state wait is the check.

**Refuse an existing template, first thing.** The command calls `list_templates` before the ISO check and exits with `Template 'Ubuntu-CLI' exists` when the name is there. The user removes `<vm.templates>/Ubuntu-CLI` by hand for a rebuild. This keeps vm-herd-vm unchanged and makes the early exit cheap: no download, no remaster, no machine. Alternatives: a `destroy_template` daemon method, or a `replace` flag on `create_template`; rejected, a template delete is rare and manual. `create_template` at the end still fails when a template appeared in the meantime; the build machine then stays for inspection.

**Hardcode `ubuntu-26.04.1-live-server-amd64.iso` and its digest.** The digest check makes a broken or wrong cached file fail with a clear message. The download goes to `<file>.part`, the digest check runs on it, and the rename makes the cached file. The check runs on every run; 3 GB take a few seconds.

**Plain script with the async client.** The module has `main()` under `asyncio.run`, uses `VmHerdVm` with an `httpx2.AsyncClient`, runs `ansible-playbook` with inherited stdout, and takes `sleep` as a parameter so tests record the waits. Timeouts: 60 min for the install, 10 min for the IP, 300 s for SSH.

**Paths from the environment.** `CACHE_PATH` and `CONTRIB_PATH` join the other `*_PATH` variables in the Dockerfile. `DATA_DIR`, `VM_HERD_VM_URL`, `SSH_KEY_PATH` and `SSH_PUB_KEY_PATH` are already in the backend environment.

## Risks / Trade-offs

- [The 26.04 `grub.cfg` layout differs from the ` ---` pattern] → task 2.3 checks the pattern against the real ISO before the code lands; the test pins the exact rewrite.
- [Subiquity ignores `/autoinstall.yaml` on the medium] → the install waits at the language screen and the 60 min wait fails the command. Fallback: `ds=nocloud;s=/cdrom/nocloud/` on the kernel line with `nocloud/user-data`; the design stays, one map changes.
- [The playbook fails] → the machine stays running for inspection; the next run destroys it.
- [Download of 3 GB on each cache miss] → once per workstation.
- [Stale key inside the cached remaster] → the install ends but SSH refuses the new key; the wait for SSH fails after 300 s. The README names the delete of the remaster file as the fix.
- [`ansible.builtin.hostname` on a VM without `hostnamectl`] → Ubuntu server has it; cattle VMs skip the task.
- [A template appears during the build] → `create_template` fails at the end, the build machine stays; remove the template and rerun.

## Migration Plan

Rebuild the backend image. Move the current `Templates/Ubuntu-CLI` aside on the workstation, for example to `Templates/Ubuntu-CLI.old`; a directory without `template.yaml` does not list. Run the command. Rollback: move the old directory back.
