# Tasks

## 1. Backend state and polling

- [x] 1.1 Add `control_url: str` and `control_busy: bool = False` to `Context` in `vm_herd/context.py`. Add the parameter `control_url` to `create_app`, and pass `os.environ["CONTROL_CODEG_URL"]` from `vm_herd/__main__.py`. Update the `create_app` and `Context` calls in the tests. Verify with `mypy` in the check run.
- [x] 1.2 In `activity.poll_once`, add `is_busy(fetch_statuses, "control-codeg")` to the `gather`. When the result differs from `context.control_busy`, store it and broadcast `control_updated` with `{"busy": ...}`. Add unit tests:
  - a fake `fetch_statuses` that answers `["in_progress"]` for `control-codeg` sends one `control_updated` with `{"busy": true}`;
  - a second cycle with the same answer sends none;
  - a failing request for `control-codeg` makes it not busy, and the VMs still get polled.

  Verify that the tests pass.
- [x] 1.3 Add `CONTROL_CODEG_URL: ${CONTROL_CODEG_URL:?}` to the `backend` environment in `compose.yaml`. Verify that `docker compose config` without `CONTROL_CODEG_URL` stops with an error that names it.

## 2. API

- [x] 2.1 Add `get_control` to `vm_herd/api.py`, returning `{"url", "busy"}` as a `TypedDict`, and register it in `vm_herd/app.py`. Add a test with `control_url` `http://192.168.0.3:3082` that expects `{"url": "http://192.168.0.3:3082", "busy": false}`. Verify that it passes.
- [x] 2.2 Run `docker compose --profile check run --rm --build check`. Verify that ruff, mypy and pytest pass.

## 3. Frontend

- [x] 3.1 In `frontend/src/main.tsx`, add a `control` store. Load it with `get_control` after `list_vms`, and update it on `control_updated`. Verify with the frontend build in `docker compose build frontend`.
- [x] 3.2 Render the Control tab before the organization `Reorder.Item`s: a plain `role="tab"` `div` labelled "Control", with the `Indicator` of the control state, no `ContextMenu` and no drag. A click calls `selectControl`, which sets `organizationId` to `"control"` and calls no backend method. Verify in 3.4.
- [x] 3.3 Render the VM tab row only while `organizationId` is not `"control"`. Add the control pane: one tabpanel with the iframe `<url>/workspace`, visible while the Control tab is selected, mounted on the first click and kept mounted. Verify in 3.4.
- [x] 3.4 In `compose.e2e.yaml`, override `control-codeg` with the e2e image and `command: ["python", "tests/e2e/fake_codeg.py"]`, `ports: !reset []` and `volumes: !reset []`. Give it `CODEG_BEARER: e2e-secret`, and give the e2e backend `CONTROL_CODEG_URL: http://control-codeg:3080`. Make the backend `depends_on` it. Make `organization_tabs` in `tests/e2e/test_ui.py` skip the Control tab. Add e2e tests:
  - the organization row starts with `Control`;
  - a click shows the iframe `http://control-codeg:3080/workspace`, no VM tab row and no IP;
  - the iframe keeps its state after a switch to an organization and back;
  - `set_statuses("control-codeg", ["in_progress"])` gives a spinner within 5 seconds, and the organization tabs keep their checkmarks;
  - a right-click opens no menu, and drags in either direction keep `Control` first;
  - a reload after a click on Control selects the stored organization.

  Run the e2e suite and then `down -v`. Verify that all e2e tests pass.

## 4. Documentation

- [x] 4.1 In `README.md`, add `CONTROL_CODEG_URL` to the `.env` example. Describe the Control tab in the first paragraph and in the "Control codeg" section: first organization tab, no VM tabs while selected, iframe kept, indicator polled at `http://control-codeg:3080`, no menu, no drag, not stored. Verify that the `.env` example names `CONTROL_CODEG_URL` once.
