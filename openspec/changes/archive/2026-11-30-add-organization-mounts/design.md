# Design

## Context

See proposal.md - Why. `sync_organizations` copies each organization of `config.yaml` into the `organization` table on start. `overlay` goes into a `Text` column as JSON. `provision.start` reads the VM and the organization name, and `provision.run` passes six variables as one `-e` JSON argument. `ansible/playbook.yml` has two `ansible.posix.mount` tasks with `vers=3,local_lock=all,_netdev,nofail,x-systemd.automount`. Tests run the real `ansible-playbook` against `tests/ansible/playbook.yml`, which prints the variables with `debug`.

## Goals / Non-Goals

**Goals:**
- The playbook mounts the organization entries with the same options as the existing mounts.
- A run uses the mounts in the database at the time of the run, so "Provision again" applies a changed list.

**Non-Goals:**
- Removing an entry from a VM. A `dst` that leaves `config.yaml` stays in `/etc/fstab` of the VMs that a run already provisioned.
- Checks against the work directory or `/root/.claude`. A `dst` that equals one of them is the user's error.
- NFS exports on the workstation.

## Decisions

### Store mounts in a new `organization.mounts` column

The column is `Text`, not null, with server default `'[]'`. `sync_organizations` writes `json.dumps` of the list from `model_dump()`, so each entry holds `src`, `dst` and `readonly`. This follows `overlay` and keeps the backend reading organization data from one place.

Alternative: read `config.yaml` again at run time. Rejected: the rest of the backend reads the table, and the file can change after the start.

Alternative: `NULL` when absent, like `overlay`. Rejected: an empty list needs no branch in the playbook or in Python.

### Pydantic model `Mount`

`Mount` has `extra="forbid"`, `src` and `dst` with the `absolute_path` validator, and `readonly: bool = False`. `OrganizationConfig.mounts: list[Mount] = []`. A model validator rejects a repeated `dst` and names it. No validator limits `mounts` by `type`, so pet and cattle accept it.

### Pass `mounts` as a playbook variable

`provision.start` selects the `Organization` row instead of its name. `run` takes the row, uses `organization.name` for `workdir_src`, and adds `"mounts": json.loads(organization.mounts)` to the variables. The JSON `-e` argument carries the list as is.

### One looped mount task

`ansible/playbook.yml` gets one `ansible.posix.mount` task after "Mount the claude directory". It loops over `mounts` with `loop_control.label: "{{ item.dst }}"`. `opts` is the existing option string, plus `,ro` when `item.readonly` is true. `state: mounted` creates `dst` and its parents, as it does for `/root/.claude`.

## Risks / Trade-offs

- [A change of `readonly` on a provisioned VM updates `/etc/fstab`, but the active automount keeps the old options until the VM reboots] → Same as for the existing mounts. The README tells the user to reboot the VM after "Provision again".
- [A `src` that the workstation does not export makes the first access to `dst` fail, not the run] → `nofail` and the automount defer the mount to first access. The README says to export each `src`.

## Migration Plan

A new Alembic revision after `3b39eeb3c453` adds `organization.mounts` with server default `'[]'`. The `migrate` service applies it before the backend starts. Downgrade drops the column.
