# Design

## Context

vm-herd-fs serves a pet view as `src` at `dst` with `squash` and nothing else. It refuses a pet
`mount` with a non-null `overlay` or `fallback`. `bind` takes any host directory and does not know
the mount type. `create_vm` in `vm_herd/api.py` already binds `overlay.shared` without a type check.
Only the config validator stops a pet from having an overlay. `delete_vm` runs the unbind step only
for cattle.

## Goals / Non-Goals

**Goals:**

- Pets get the entries of a shared store, as cattle do.
- No change to vm-herd-fs.

**Non-Goals:**

- `individual` and `fallback` for pets.
- A bind for pet VMs that exist before the change.

## Decisions

**Only `shared` for a pet.** The other members are useless for a pet and need a daemon change.
`individual` keeps IDE directories when another VM takes the same `dst`. Each pet has its own `dst`,
so its `.idea` stays in its work directory. `fallback` adds entries to each project under a cattle
`dst`. The pet work directory persists, so it can hold its own `.git`. Alternative: allow all three
and change vm-herd-fs. Rejected, because nothing gains from it.

**The validator names the refused member.** The error is
`overlay.individual is only allowed for a cattle organization`, or the same text with
`overlay.fallback`. This tells the user which key to remove.

**Unbind on pet delete, keep the directory.** A pet delete keeps the work directory. Without an
unbind, the kept directory holds bind mounts of the shared store. vm-herd-fs binds them again at each
start, and a manual `rm -rf` of the directory deletes the files of the store. The unbind runs after
the unmount step, as for cattle. Alternative: keep the binds so a kept directory still shows the
skills. Rejected, because of the `rm -rf` risk and the daemon state for a VM that no longer exists.

## Risks / Trade-offs

- [A pet delete now calls `binds`, so a down vm-herd-fs stops it at this step] → The unmount step
  before it already needs vm-herd-fs. The user runs "Delete" again when the daemon is up.
