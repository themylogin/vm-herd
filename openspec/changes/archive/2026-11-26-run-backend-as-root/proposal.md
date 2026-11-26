# Proposal

## Why

The delete of a `cattle` VM fails with `[Errno 13] Permission denied`. The VM runs as `root` and writes into its work directory over NFS, so the files belong to root on the workstation. The backend runs as `UID`/`GID` and cannot remove them.

## What Changes

- The `runtime` image runs as root. The migration, the backend and the seed run as root.
- The delete of a `cattle` VM removes files of any owner from the work directory.
- After it creates a work directory, the backend sets the owner of that directory to `UID`/`GID`. It does the same for `workdir` and `workdir/<organization>`.
- The database `vm-herd.db` belongs to root. This change does not set its owner.
- `UID` and `GID` stop being build args. The backend still requires both in its environment, for `squash` and for the work directory owner.
- The README drops the advice to `chown -R` the data directory.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: the requirement "Backend user" changes. The processes run as root, and only the work directories get the owner `UID`/`GID`.
- `vm-mount`: the requirement "Work directory of a deleted VM" gets a scenario for files that the VM's root wrote.

## Impact

- `Dockerfile`: no `UID`/`GID` args, no `vm-herd` user, no `USER` line.
- `compose.yaml`: no build args. The backend keeps `UID` and `GID` in its environment.
- `vm_herd/api.py`: `create_vm` sets the owner of the new directories.
- `tests/conftest.py`, `tests/test_api.py`: the fake vm-herd-fs gets a `squash`, and a test checks the owner.
- `README.md`: the `UID`/`GID` paragraph.
- No database, frontend or playbook change.
