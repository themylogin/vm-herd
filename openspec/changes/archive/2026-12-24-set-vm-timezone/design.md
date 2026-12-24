# Design

## Context

- `HOST_IP` and `CLAUDE_DIR` travel this way: `.env` → `${VAR:?}` in the backend `environment` of `compose.yaml` → `os.environ` in `vm_herd/__main__.py` → `AnsibleConfig` → one JSON `-e` argument in `vm_herd/provision.py`.
- The backend image `python:3.13-slim` has `/usr/share/zoneinfo`, so `TZ` in its environment changes its local time.
- The image installs the `ansible` package, which holds `community.general`.
- `ansible/playbook.yml` already detects `middlewared.service` and branches on `use_mount_units`. On such a VM, the mount units start after `middlewared.service`.
- On a TrueNAS VM, the middleware writes `/etc/localtime` at every boot from `system.general.config.timezone`. The default is `America/Los_Angeles`. `system.general.update` checks the name, stores it and applies it at once with `timedatectl set-timezone`. Source: `etc_files/localtime_config.py` and `plugins/system_general/timezone.py` in github.com/truenas/middleware.

## Goals / Non-Goals

**Goals:**
- Every provisioned VM runs in the zone that `.env` names, also after a reboot.

**Non-Goals:**
- A timezone for the control codeg containers.
- A timezone in the Ubuntu template build. Provisioning covers every VM.
- A check of `TZ` when the backend starts.
- A restart of the codeg server or of running chats after a zone change.

## Decisions

**The variable is `TZ`, required with `${TZ:?}`.** The user picked this name. It also gives the backend local log times, which is welcome. Alternative: `VM_TIMEZONE`, which leaves the backend in UTC. Rejected, because two names for one zone confuse. Alternative: a default `Etc/UTC`. Rejected, because a forgotten setting then looks like a bug on the VMs.

**`AnsibleConfig` gets a `timezone` field, and the run passes it as `timezone`.** This is the same path as `host_ip`. The run does not read it per run, because Compose sets it only at container start.

**Non-TrueNAS VMs use `community.general.timezone`.** It calls `timedatectl` on a systemd VM, reports `ok` when the zone already matches, and fails on an unknown name. Alternative: a `command` task with `timedatectl set-timezone`. Rejected, because it needs a second task to compare the zone first.

**TrueNAS VMs use `midclt`.** One task reads `midclt call system.general.config`, and a second task calls `midclt call system.general.update '{"timezone": "<zone>"}'` only when the stored zone differs. The update reports `changed`, and the read reports `ok`. Alternative: the `timezone` module on TrueNAS too. Rejected, because the middleware reverts `/etc/localtime` at the next boot.

**The timezone tasks run after the mount tasks and before the codeg archives.** On a TrueNAS VM, the mount unit start waits for `middlewared.service`, so `midclt` can connect. On a fresh VM, the codeg server then starts in the new zone. Alternative: next to the hostname task. Rejected, because the middleware can still be starting at that point.

## Risks / Trade-offs

- [A zone name that the VM does not know fails every run] → The README tells the user to copy the name from `timedatectl show -p Timezone --value` on the workstation.
- [`middlewared` is active but does not answer `midclt` yet] → The run fails, and "Provision again" repeats it. The integration task checks this on a freshly booted TrueNAS VM.
- [A running chat keeps the old zone after "Provision again"] → New chats start new processes, which read the new zone. The README states this.
- [The backend log times move from UTC to local time] → This is the intended effect of `TZ`.

## Migration Plan

- Add `TZ` to `.env`, then run `docker compose up -d --build`. Without `TZ`, Compose stops and names it.
- Click "Provision again" on each existing VM.
- Rollback: the old image ignores `TZ`. The VMs keep the zone they got.
