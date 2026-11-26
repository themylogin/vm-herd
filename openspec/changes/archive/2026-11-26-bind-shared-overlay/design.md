# Design

## Context

`organization.overlay` holds the `overlay` of `config.yaml` as JSON: `{"individual", "shared"}`.
`mount_vm` sends this JSON unchanged as the vm-herd-fs `overlay` param. vm-herd-fs now rejects it,
because its `overlay` is `{"src", "directories"}` with no unknown fields. The shared store moved to
the vm-herd-fs methods `bind {src, dst}`, `unbind {dst}` and `binds`.

The backend has two names for the work directory. `context.vm_dir()` gives the host path under
`DATA_DIR`, which vm-herd-fs gets. `context.workdir` is the same directory inside the container,
which `os.makedirs` and `shutil.rmtree` use.

## Goals / Non-Goals

**Goals:**
- Mount sends only `individual`. Creation binds `shared` once.
- No delete path runs `rmtree` on a work directory that still has bind mounts.

**Non-Goals:**
- No bind for VMs that exist now, and no bind again on start, mount or refresh.
- No change to pet organizations. They cannot have an `overlay`.
- No change to vm-herd-fs.

## Decisions

**The stored overlay keeps the config shape.** `organization.overlay` stays the JSON of the
config `overlay`. The backend reads `individual` for `mount` and `shared` for `bind`. No migration
is necessary, and the rows that exist now stay valid. A typed dict for the stored JSON goes into
`organizations.py`. `vm_herd_fs.OverlayJson` becomes the vm-herd-fs shape `{src, directories}`,
and `MountJson.overlay` uses it too. Alternative: store `individual` and `shared` in two columns.
That needs a migration and gives no behavior.

**Bind comes before `create_vm`.** The order is: row, `makedirs`, `bind`, `create_vm`. A failed
bind then only has to undo the row and an empty directory, because a failed `bind` changes
nothing at the daemon. The machine also sees the shared entries over NFS at its first boot.
Alternative: bind after `create_vm`. Then a failed bind must destroy the machine too.

**Rollback of a failed `create_vm` unbinds first.** The backend knows that it bound the directory,
so it calls `unbind` without `binds`. `unbind` removes the empty mount points, so `os.rmdir`
then works. When `unbind` fails, the backend skips `os.rmdir` and keeps the directory. It deletes
the row and reports the `create_vm` message, because that is the cause. The directory then blocks
the name until the user removes it by hand. `rmtree` is never used here, so the store stays safe.

**Delete reads `binds` and does not read the config.** The step runs after the unmount and before
`rmtree`, for cattle VMs only. It calls `unbind` only when an item has `dst == context.vm_dir()`.
This catches a VM whose organization lost `overlay.shared` after the VM was created. It also makes
a second delete safe: `unbind` fails for a `dst` without binds, and the `binds` check skips it.
Alternative: unbind when the config has `shared`. That fails the retry after a partial delete and
misses the config change.

**`FakeVmHerdFs` in `tests/conftest.py` gets `bind`, `unbind` and `binds`.** It records the
calls, holds a `binds` list, and has one error field per new method. This follows the
`umount_error` pattern that exists now. The e2e fake daemon keeps a `binds` list too: `bind`
adds or replaces the item of its `dst`, `unbind` removes it, `binds` returns it, and
`/control/state` clears it.

## Risks / Trade-offs

- [`binds` returns resolved paths. A `DATA_DIR` with a symlink in it never matches
  `context.vm_dir()`. Then the delete sends no `unbind`, and `rmtree` deletes the files of the
  store.] → The README requires a `DATA_DIR` without symlinks. The README already requires the
  same `DATA_DIR` path on both hosts.
- [A new entry in the shared store does not show in VMs that exist already.] → The user chose a
  bind at creation only. The README states it.
- [An NFS client cannot replace a top-level bound file through a rename.] → vm-herd-fs documents
  it. vm-herd changes nothing about it.

## Migration Plan

1. Run vm-herd-fs with `bind`, `unbind` and `binds` that take `src` and `dst`.
2. Change `overlay.shared.src` in `config.yaml` to the store, for example
   `/home/themylogin/Dev/truenas-skills`, and restart the backend.
3. VMs that exist now have no bind. Delete them as before: `binds` lists nothing for them.
