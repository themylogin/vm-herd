# Tasks

## 1. Direct pet unmount

- [x] 1.1 In the unmount step of `delete_vm` in `vm_herd/api.py`, send `umount` for the matching item and remove the `type` `pet` check with its cattle `mount`; verify `grep -n 'mount("cattle"' vm_herd/api.py` finds nothing
- [x] 1.2 In `tests/test_api.py`, rename `test_delete_of_a_mounted_pet_replaces_the_view_unmounts_and_keeps_the_directory` to `test_delete_of_a_mounted_pet_unmounts_and_keeps_the_directory` and assert `fs.calls == []` with no `fs.overlays` check; verify the test passes
- [x] 1.3 Delete `test_pet_delete_after_a_failed_umount_only_unmounts` from `tests/test_api.py`; verify the compose `test` profile passes
