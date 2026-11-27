# Tasks

Run the browser tests with `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e`, then run `down -v`. Build the frontend with `npm run build` in the frontend image.

## 1. Waiting indicator

- [x] 1.1 In `frontend/src/main.tsx`, give `Indicator` the `waiting` prop with the check order and the purple `LoaderCircle` labelled "Waiting" from the design. Pass `vm.ip_pending || vm.provision === "running"` on VM tabs and `false` on organization tabs. Verify that `npm run build` passes.
- [x] 1.2 In `tests/e2e/test_ui.py`, change the "Idle" checks right after "Start" or a creation to "Waiting" with class `text-purple-600`: `test_create_sends_the_fields_and_starts_the_new_vm`, both checks in `test_stop_and_start_from_the_menu`, and `test_started_vm_waits_for_its_ip_and_then_shows_it`. Add a test: `start_and_resolve` for `prov-box` shows "Waiting" while the provision item shows `Provisioning`, then shows "Idle" after `Provisioned`. Verify that the e2e run passes.
- [x] 1.3 In `README.md`, add the purple spinner to the paragraph about the tab icons: a running VM shows it while it waits for its IP or its provision run. Verify that the text matches the check order of 1.1.

## 2. Reload after the first provision

- [x] 2.1 In `frontend/src/main.tsx`, add the ref of the VM ids seen with `"done"`, the effect on `list`, the reload counter and the iframe key from the design. Verify that `npm run build` passes.
- [x] 2.2 Add e2e tests that count the requests of `http://172.30.0.13:3080/workspace` through `page.on("request")`. First test: the tab of `prov-box` is current before `start_and_resolve` sets its IP, and the count reaches 2 after `Provisioned`. Second test: "Provision again" in the same test ends with `Provisioned`, and the count stays 2. Third test: another tab is current during the first run, and the count stays 0. Verify that the e2e run passes.
- [x] 2.3 In `README.md`, add one sentence after the provision paragraph: the first successful run reloads the codeg frame of the current tab. Verify that the sentence matches 2.1.

## 3. Rename by double-click

- [x] 3.1 In `frontend/src/main.tsx`, add `onDoubleClick={() => setRenaming(vm.id)}` to the VM tab `div`. Verify that `npm run build` passes.
- [x] 3.2 Add an e2e test: a double-click on the first tab shows a focused text field, `fill("build box")` and Enter give the label `build box`, and the label stays after `page.reload()`. Verify that the e2e run passes.
- [x] 3.3 In `README.md`, change "Right-click a VM tab to rename it." so that it also names the double-click. Verify the sentence.

## 4. Context menu

- [x] 4.1 In `frontend/src/main.tsx`, put the menu items in the order of the design under the IP label. Give each item its lucide icon. Show "Mount" for a cattle VM that is not mounted, and the green "Mounted" item of the design for a mounted cattle VM. Show the provision item only for `vm.running && vm.provision !== null`. Give "Delete" `variant="destructive"`. Verify that `npm run build` passes.
- [x] 4.2 Add e2e tests. Test 1: after `start_and_resolve` and `Provisioned`, the `menuitem` texts of `prov-box` are `Mount`, `Stop`, `Provisioned`, `Rename`, `Delete`, and `menu(page)` still starts with `172.30.0.13`. Test 2: the menu items of the running pet VM `172.30.0.13` in `Two` are `Stop`, `Rename`, `Delete`. Test 3: each of `Mount`, `Stop`, `Rename` and `Delete` of `172.30.0.11` holds an `svg`. Test 4: `Delete` has `data-variant="destructive"`, and its text and its icon have a colour that `Rename` does not have. Test 5: after "Mount" on `172.30.0.11`, its menu has a `Mounted` item and no exact `Mount` item. The text and the icon of `Mounted` keep the same green colour when the item has focus. A click on it sends no `mount` to the fs fake. Test 6: after "Stop" on the provisioned `prov-box`, its menu has no `Provisioned` item. Verify that the e2e run passes, including the existing mount, start, stop and delete tests.
- [x] 4.3 In `README.md`, describe the menu order, the red "Delete", the green "Mounted" item of a mounted VM, and that the provision item hides on a stopped VM. Verify that the text matches 4.1.

## 5. Tab bar IP and mounted icon

- [x] 5.1 In `frontend/src/main.tsx`, add the `span` with `aria-label="IP"` and `ml-auto` after the "Add VM" button. It shows `ip` of the current VM when that value is not null. Give the tab `HardDrive` the class `text-orange-500`. Verify that `npm run build` passes.
- [x] 5.2 Add e2e tests. Test 1: `page.get_by_label("IP")` shows `172.30.0.11` on load. Test 2: it shows `172.30.0.12` after a click on the second tab. Test 3: the current `ip-box` without IP has no `IP` element, and the element shows `172.30.0.13` after `set_vm_daemon(ips=...)`. Test 4: the "Mounted" icon has class `text-orange-500` in `test_mount_from_the_menu_moves_the_storage_icon`. Verify that the e2e run passes.
- [x] 5.3 In `README.md`, add that the right end of the VM tabs shows the IP of the current VM. Also say that the storage icon is orange. Verify the text.

## 6. Integration

- [x] 6.1 Run `docker compose --profile check run --rm --build check` and the e2e command. Verify that ruff, mypy, the unit tests and the browser tests pass, then run `down -v`.
- [x] 6.2 Rebuild the dev stack. Ask the user to check four things. First, create a VM and see the purple spinner until its provision ends. Second, see the frame reload once after the first provision. Third, rename a tab by double-click. Fourth, check the menu order, the icons, the red "Delete", the orange icon and the IP at the right end of the VM tabs.
