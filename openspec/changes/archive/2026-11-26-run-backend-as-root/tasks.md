# Tasks

## 1. Image and Compose

- [x] 1.1 In `Dockerfile`, remove the `UID`/`GID` args, the `vm-herd` user and group, the `chown` of `/data` and `USER vm-herd` from the `runtime` stage. Verify that `docker compose run --rm --no-deps backend id -u` prints `0`.
- [x] 1.2 In `compose.yaml`, remove the `args` block from `x-runtime` and keep `UID` and `GID` in the backend environment. Verify that `docker compose config` still stops with an error that names `UID` when `.env` has no `UID`.

## 2. Work directory owner

- [x] 2.1 In `tests/conftest.py`, set `squash` to `{"uid": 1000, "gid": 1000}` in `FakeVmHerdFs.__init__`.
- [x] 2.2 In `create_vm` (`vm_herd/api.py`), call `os.chown` on `context.workdir`, on `context.workdir/<organization>` and on the work directory, with `context.fs.squash`, in the same `try` as `os.makedirs`. Add a test in `tests/test_api.py` that checks that all three directories belong to uid 1000 and gid 1000 after `create_vm`. Verify that the test passes.
- [x] 2.3 Add a test in `tests/test_api.py`: a cattle VM whose work directory holds `middleware` with files owned by uid 0 and mode `0755` is deleted, and the work directory is gone. Verify that the test passes.
- [x] 2.4 Update the `UID`/`GID` paragraph of `README.md`: the three services run as root, a new work directory and its parents belong to `UID`/`GID`, the database belongs to root. Remove the `sudo chown -R` advice.

## 3. Checks

- [x] 3.1 Run `docker compose --profile check run --rm --build check`. Verify that ruff, mypy and pytest pass.
- [x] 3.2 Run the e2e suite with `compose.e2e.yaml`. Verify that it passes.
