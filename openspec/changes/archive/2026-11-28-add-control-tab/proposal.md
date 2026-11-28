# Proposal

## Why

The control codeg runs on `CONTROL_CODEG_PORT`, but the vm-herd page does not show it. The user has to open it in a separate browser tab and cannot see from vm-herd whether its agents work.

## What Changes

- The organization tab row starts with a fixed "Control" tab, before all organization tabs.
- While the Control tab is selected, the page shows no VM tabs and shows the control codeg workspace at `CONTROL_CODEG_URL` in an iframe. A switch to an organization and back does not reload it.
- The Control tab shows the same spinner and green checkmark as a VM tab. The backend polls the control codeg in the Compose network at `http://control-codeg:3080`, not at `CONTROL_CODEG_URL`.
- The Control tab has no context menu and no drag. Organization tabs cannot move before it.
- A click on the Control tab stores nothing. A reload opens the last stored organization.
- New RPC parts: the method `get_control` and the notification `control_updated`. The database does not change.
- `.env` requires `CONTROL_CODEG_URL`. Compose passes it to the backend.
- **BREAKING**: `docker compose up` stops when `CONTROL_CODEG_URL` is missing.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `vm-tabs-ui`: the Control tab in the organization row, its iframe and its indicator.
- `vm-api`: `CONTROL_CODEG_URL`, `get_control` and `control_updated`.
- `vm-activity`: the busy state of the control codeg and its polling.

## Impact

- `vm_herd/activity.py`, `vm_herd/context.py`, `vm_herd/api.py`, `vm_herd/app.py`, `vm_herd/__main__.py`.
- `frontend/src/main.tsx`.
- `compose.yaml`: `CONTROL_CODEG_URL` for the backend.
- `compose.e2e.yaml`: a fake codeg as `control-codeg`. `tests/e2e/test_ui.py`: the organization tab helper skips the Control tab.
- Unit tests for the API and the poller. `README.md`.
