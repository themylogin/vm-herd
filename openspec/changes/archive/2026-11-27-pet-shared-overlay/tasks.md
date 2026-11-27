# Tasks

Unit tests run with `docker compose --profile check run --rm --build check`. Browser tests run with `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e`, followed by `docker compose -f compose.yaml -f compose.e2e.yaml down -v`.

## 1. Pet overlay validation

- [x] 1.1 In `vm_herd/organizations.py`, change `overlay_only_for_cattle` so that a `pet` with `overlay.individual` raises `overlay.individual is only allowed for a cattle organization`, and a `pet` with `overlay.fallback` raises the same text with `overlay.fallback`. A pet with only `overlay.shared` loads. Verify with `tests/test_organizations.py`: the first case of `test_invalid_overlay_is_rejected` expects `overlay.individual is only allowed for a cattle organization`; a new case with a pet `fallback` expects `overlay.fallback is only allowed for a cattle organization`; a new test loads a pet with `shared` `src: /home/themylogin/Dev/personal-skills` and sync stores `{"individual": null, "shared": {"src": "/home/themylogin/Dev/personal-skills"}, "fallback": null}`.
- [x] 1.2 In `README.md`, replace "A `pet` organization cannot have an `overlay`." with a sentence that a `pet` organization can have only `shared`, and that vm-herd binds it into the work directory of each new pet VM. Verify that the text matches 1.1 and group 2.

## 2. Pet bind on creation and unbind on delete

- [x] 2.1 Add a test to `tests/test_api.py` for `create_vm` in `personal` with `overlay.shared` `{"src": "/home/themylogin/Dev/personal-skills"}`: `FakeVmHerdFs` gets `bind` with `("/home/themylogin/Dev/personal-skills", "/srv/vm-herd/workdir/personal/workstation")` before `create_vm`, and then the pet `mount` at `/home/themylogin/Dev/workstation` without `overlay` or `fallback`. `create_vm` needs no code change. Verify that the check command passes.
- [x] 2.2 In `delete_vm` of `vm_herd/api.py`, move the `binds`/`unbind` block out of the `cattle` branch, so it runs for every VM after the unmount step. Keep `rmtree` in the `cattle` branch. Verify with `tests/test_api.py`: replace `test_pet_delete_lists_no_binds` with a test where `binds` lists `/srv/vm-herd/workdir/personal/workstation` and the delete sends `unbind` with that path after `umount` of `/home/themylogin/Dev/workstation`, and the directory still exists; a pet delete with `binds` `[]` sends no `unbind`; a pet delete with `unbind_error` `unbind: EINVAL` returns that message and keeps the VM.
- [x] 2.3 In the delete paragraph of `README.md`, change "removes the shared bind mounts from the work directory of a `cattle` VM" so that the unbind step covers every VM and only the removal of the work directory is for `cattle`. Verify that the text matches 2.2.

## 3. Integration

- [x] 3.1 Run the check command and the e2e run, then run `down -v`. Verify that both pass.
