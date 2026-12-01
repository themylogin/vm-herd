# Tasks

## 1. Backend rejects pet renames

- [x] 1.1 In `vm_herd/api.py` `rename_vm`, load the organization of the VM with `session.get_one(Organization, vm.organization_id)` and return `InvalidParams(f"VM {vm.name!r} is a pet; its title is its name")` when `organization.type == "pet"`, before the title changes. Add `test_rename_of_pet_vm_is_invalid_params` to `tests/test_api.py` with `add_organization(database_path, *PERSONAL)` and `add_vms(database_path, 1, "192.168.0.254")`: the call answers code `-32602`, a watcher socket receives no `vm_updated`, and `list_vms` still has `"title": "192.168.0.254"`. Verify that `docker compose --profile check run --rm --build check` passes ruff, mypy and pytest.

## 2. Frontend menu and rename guard

- [x] 2.1 In `frontend/src/main.tsx`, append `` ` (${vm.name})` `` to the IP line text when `cattle` is true: `172.30.0.13 (order-box)`, `Waiting for IP (order-box)`, `Unknown IP (order-box)`. Pet VMs keep the plain text. Render the "Rename" `ContextMenuItem` and the `onDoubleClick` handler only when `cattle` is true. Verify with `docker compose build frontend`.
- [x] 2.2 In `tests/e2e/test_ui.py`: drop VM 3 from the `rename_vm` loop of the `reset` fixture; change `test_pet_menu_has_stop_rename_and_delete` to `test_pet_menu_has_stop_and_delete` expecting `["Stop", "Delete"]`; add a test that a double-click on the first VM tab of `Two` shows no textbox and keeps the label `172.30.0.13`; add a test that the pet menu of `Two` starts with `172.30.0.13` and contains no `(`; in `test_menu_items_follow_the_order_with_icons` expect the menu to contain `172.30.0.13 (order-box)`; add a test on `resolve_current(page, "name-box")` that the menu starts with `Unknown IP (name-box)`; add a test that renames `order-box` to `build box` and still sees `172.30.0.13 (order-box)` in its menu. Run `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e` and then `down -v`. Verify that all e2e tests pass.

## 3. Documentation

- [x] 3.1 In `README.md`, add to the paragraph that starts "Right-click a VM tab and choose "Delete"" one sentence: the menu of a cattle VM starts with its IP and its machine name in parentheses, and only cattle VM tabs have "Rename" and a double-click rename. Verify that the README states both facts.
