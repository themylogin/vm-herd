# Tasks

## 1. Config

- [x] 1.1 In `vm_herd/organizations.py`, add `FallbackOverlay` (`src` with `absolute_path`, `extra="forbid"`) and `Overlay.fallback`. In `vm_herd/vm_herd_fs.py`, add `FallbackJson`, and add `fallback: FallbackJson | None` to `StoredOverlayJson`. Verify with `tests/test_organizations.py`. The example of the organizations spec loads with all three members. An overlay with only `fallback` loads. A relative fallback `src` is rejected with `absolute path`. A fallback with `directories` is rejected with a message that names `directories`. The existing `model_dump` asserts gain `"fallback": None`.
- [x] 1.2 Extend `test_sync_stores_the_overlay_and_drops_it_with_the_file` in `tests/test_organizations.py`, or add a test next to it. The stored JSON holds `"fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}` for a file with a fallback, and `"fallback": null` for a file with an overlay without it. Verify that the test passes.
- [x] 1.3 In the `config.yaml` section of `README.md`, add `fallback` to the example and describe it. Each entry of its `src`, such as `.git`, shows read-only in every project of the mounted view that lacks it. vm-herd sends it with every cattle mount. It needs a vm-herd-fs with the `fallback` param. Link the vm-herd-fs README for the rules. Verify that the example in the README loads with `load_config`.

## 2. Mount

- [x] 2.1 In `vm_herd/vm_herd_fs.py`, give `VmHerdFs.mount` the keyword `fallback: FallbackJson | None = None`, sent only when not `None`. Add `fallback` to `MountJson`. Verify with `tests/test_vm_herd_fs.py`. A `mount` with a fallback posts `"fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}` next to `overlay` and `squash`. A `mount` without one posts no `fallback` key. `mounts` returns items with `fallback`.
- [x] 2.2 In `tests/conftest.py`, give `FakeVmHerdFs.mount` the `fallback` keyword and record it in `fallbacks`. Add `"fallback": None` to the `MountJson` literals in `tests/test_api.py`. Verify that mypy and the existing unit tests pass.
- [x] 2.3 In `vm_herd/api.py` `mount_vm`, pass `stored["fallback"]` to `context.fs.mount`. Verify with `tests/test_api.py`. A mount in an organization with `individual` and `fallback` records the overlay in `overlays` and `{"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}` in `fallbacks`. A fallback-only overlay records `overlays == [None]` and that fallback. An organization without an overlay records `fallbacks == [None]`. A daemon error that names `fallback.src` returns `-32000` with that message and keeps the mounted VM.
- [x] 2.4 Give `four` in `tests/e2e/config.yaml` the fallback `/dev/fallback/four`. Extend `test_mount_in_an_organization_with_overlay_sends_the_overlay`: its expected params gain `"fallback": {"src": "/dev/fallback/four"}`. The `One` mount tests keep their params without `fallback`. Verify that `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e` passes, then run `down -v`.

## 3. Integration

- [x] 3.1 Run `docker compose --profile check run --rm --build check` and the e2e command. Verify that ruff, mypy, the unit tests and the browser tests pass, then run `down -v`.
- [x] 3.2 Ask the user to install the vm-herd-fs build with `add-fallback-store`, to add `overlay.fallback` to `truenas` in the real `config.yaml`, and to create its `src` with a `.git`. Rebuild the dev stack. Then ask the user to mount a truenas VM and to confirm that a project without `.git` shows the fallback `.git` at `dst`.
