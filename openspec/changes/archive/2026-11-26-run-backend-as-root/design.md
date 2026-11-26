# Design

## Context

The `runtime` image creates the user `vm-herd` from the build args `UID` and `GID` and ends with `USER vm-herd`. The `migrate`, `backend` and `seed` services all use this image. Only one call creates files under `DATA_DIR`: `os.makedirs` in `create_vm` (`vm_herd/api.py`). SQLite creates the database and its short-lived `-journal` file. `VmHerdFs` already holds `UID` and `GID` as `squash`.

## Goals / Non-Goals

**Goals:**
- The delete of a `cattle` VM removes files of any owner.
- New work directories stay owned by the user of the workstation.

**Non-Goals:**
- The owner of `vm-herd.db`.
- The paths in error messages, which show `/data/...` from inside the container.

## Decisions

### Run the image as root

The `runtime` image has no `USER` line. Inside the container, root is root on the bind mount of `DATA_DIR`, so `shutil.rmtree` removes the files that a VM's root wrote.

Alternative: keep the user and call a root-owned delete script through `sudo`. This needs `sudo` in the image, a sudoers rule and a script that checks the path. A plain sudoers rule with `*` also accepts `..`. The root image needs none of this.

### Set the owner with `os.chown`

After `os.makedirs`, `create_vm` calls `os.chown` on `context.workdir`, on `context.workdir/<organization>` and on the work directory. It sets all three on each creation, so it does not need to know which ones `os.makedirs` added. A `chown` that fails stops the creation with the error, like a failed `os.makedirs`.

The owner comes from `context.fs.squash`. `squash` already is "`UID` and `GID` of `.env`", so the backend keeps one source for both values.

Alternative: new `uid` and `gid` fields on `Context`. This changes every `Context(...)` call in the tests and gives the same values twice.

### Keep `UID` and `GID` in `.env`

Compose stops using them as build args. The backend still reads both from its environment, and the `UID missing` scenario still holds because the backend environment uses `${UID:?}`.

## Risks / Trade-offs

- [The backend has root rights on everything it mounts: `DATA_DIR`, the SSH keys and `contrib`] → The mounts stay as they are; the keys and `contrib` stay read-only.
- [`vm-herd.db` and the `-journal` file belong to root] → The backend, the migration and the seed are all root, so they open it. Only a manual edit on the workstation needs `sudo`.

## Migration Plan

1. Rebuild the images and start the stack: `docker compose up -d --build`.
2. Choose "Delete" on `musing-shockley` again. The delete now removes the root-owned files.

Rollback: revert the commit and rebuild. The delete of a cattle VM with root-owned files fails again.
