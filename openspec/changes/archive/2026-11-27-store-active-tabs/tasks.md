# Tasks

Run the unit tests with `docker compose --profile check run --rm --build check`. Run the browser tests with `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e`, then run `down -v`.

## 1. Database

- [x] 1.1 Add `active: Mapped[bool] = mapped_column(default=False)` to `Organization` and `Vm` in `vm_herd/models.py`. Add the revision `migrations/versions/2026-11-27_<HH-MM>-add_active_flags.py` from the design, after `5b8d2e6f1a93`. Verify with a new test in `tests/test_migrations.py`. It upgrades to `5b8d2e6f1a93`, inserts one organization and one VM, and upgrades to `head`. Both rows then have `active` `0`. A downgrade to `5b8d2e6f1a93` drops both columns.

## 2. API

- [x] 2.1 In `vm_herd/api.py`, add `active` and `active_vm_id` to `OrganizationJson` and `list_organizations`. Verify with `tests/test_api.py`. `test_list_organizations_orders_by_order_then_id_with_type` asserts `"active": false, "active_vm_id": null` on both items, and the other `list_organizations` literals gain the same keys.
- [x] 2.2 Add `activate_organization` and `activate_vm` to `vm_herd/api.py`, and wire both in `vm_herd/app.py`. Verify with new tests in `tests/test_api.py`:
  - An activation of organization 2 after organization 1 leaves only organization 2 active.
  - `activate_vm` for VM 2 keeps VM 3 of organization 2 active.
  - Ids 9 and 99 answer `-32602` and change nothing.
  - A second socket receives no message after either call.
  - `delete_vm` of the active VM gives `"active_vm_id": null`.
  - A new `client` on the same database still reports the flags. This stands for a restart.
- [x] 2.3 In `README.md`, add one sentence to the first paragraph: the page opens at the organization and the VM tabs that were last clicked in any browser. Verify the sentence against 2.1 and 2.2.

## 3. Frontend

- [x] 3.1 In `frontend/src/main.tsx`, add `active` and `active_vm_id` to `Organization`. Seed `organizationId`, `currentVms` and `visited` as the design says. Call `activate_organization` from `selectOrganization` and `activate_vm` from `selectVm`. Verify that `npm run build` passes in the frontend image.
- [x] 3.2 In `tests/e2e/test_ui.py`, extend the `reset` fixture: it activates organization 1 and the first VM of each organization in `list_vms` order. Verify that the existing e2e tests pass.
- [x] 3.3 Add e2e tests for the scenarios of the spec:
  - A click on the second VM tab, then `page.reload()`, keeps it current and shows its iframe.
  - A click on `Two`, then a reload, keeps `Two` selected.
  - A stored VM in `Four` is current after a reload, a click on `One` and a click on `Four`.
  - A deleted stored VM leaves the first VM of `Four` current after a reload.
  - A drag of the second tab sends no `activate_vm`. Record the websocket frames through `page.on("websocket")`.
  - A second browser keeps `One` while the first one clicks `Two`, and shows `Two` after its reload.

  Verify that the e2e run passes, then run `down -v`.

## 4. Integration

- [x] 4.1 Run the check and the e2e command. Verify that ruff, mypy, the unit tests and the browser tests pass, then run `down -v`.
- [x] 4.2 Rebuild the dev stack, so `migrate` adds the columns. Ask the user to select an organization and a VM, to reload the page, and to confirm that the same tabs open.
