# Proposal

## Why

Each VM runs its own codeg workspace. To see which VM has an agent at work, the user opens each workspace in turn. vm-herd shows all VMs as tabs in one page. Each tab shows whether that VM has a codeg tab in progress.

## What Changes

- New Docker project in `vm-herd`: a Python backend, a static frontend, and a one-shot migration service. Docker builds all parts.
- SQLite database with Alembic migrations. Table `vm`: `id`, `ip`, `title`.
- JSON-RPC 2.0 API over one WebSocket. The backend pushes VM changes as notifications.
- The backend polls the codeg API of each VM with the bearer secret from `.env` (`CODEG_BEARER`). The browser never calls the codeg API.
- UI: one tab per VM. The current tab shows the codeg workspace of the VM in an iframe.
- Tab indicator: a spinner when an open codeg tab of the VM is in progress, a green checkmark otherwise.
- Right-click on a tab renames the VM. The new title goes to the `title` column.
- Python interface to codeg in its own module, so a new codeg version changes only that module.
- A dev seed adds the VMs `192.168.0.254` and `192.168.0.198`.
- Unit tests and end-to-end browser tests, both in Docker.

Out of scope: adding or deleting VMs from the UI.

## Capabilities

### New Capabilities

- `codeg-client`: Python interface to the codeg HTTP API of one VM.
- `vm-activity`: the busy state of each VM and when the backend reports a change.
- `vm-api`: the JSON-RPC methods and notifications over WebSocket.
- `vm-tabs-ui`: the tab list, the current tab, the indicator, and rename.

### Modified Capabilities

None.

## Impact

- New code in `/root/work/vm-herd`: `pyproject.toml`, package `vm_herd`, `migrations/`, `frontend/`, `compose.yaml`, and Dockerfiles.
- Outbound HTTP from the backend to port 3080 of each VM.
- The UI listens on host port 3081.
