# Design

## Context

The page builds the organization tab row and the VM tab row in `frontend/src/main.tsx`, each as a `Reorder.Group` of `Reorder.Item`s. Each current VM tab shows `http://<ip>:3080/workspace` in an iframe. Panes stay mounted after the first visit, so a switch does not reload them.

`vm_herd/activity.py` polls every running VM with an IP every 2 seconds. It calls `fetch_statuses(ip)`, which builds `Codeg(ip, CODEG_BEARER, http).open_tab_statuses()`, and it broadcasts `vm_updated` when `busy` changes. `Codeg` builds its URLs as `http://<host>:3080/api/...`, so the host `control-codeg` works as its `ip` argument.

The `control-codeg` service of `compose.yaml` listens on port 3080 in the Compose network. The browser reaches it at `CONTROL_CODEG_URL`, which `.env` already holds.

## Goals / Non-Goals

**Goals:**
- One Control tab at the left end of the organization tab row, with one iframe.
- The busy state of the control codeg reaches the page as fast as the state of a VM.
- No database change.

**Non-Goals:**
- No context menu, drag, start, stop or provision for the Control tab.
- No stored Control selection. A reload opens the stored organization.
- No "Stopped" icon for the control codeg. When it does not answer, the tab shows the green checkmark, as a VM whose codeg request fails does.
- No effect of the control codeg on the organization indicators.
- No MCP tool for the control codeg.

## Decisions

### Backend state: two fields on `Context`

`Context` gets `control_url: str` and `control_busy: bool`. `create_app` takes `control_url`, and `vm_herd/__main__.py` reads it from `CONTROL_CODEG_URL`. Compose passes `CONTROL_CODEG_URL: ${CONTROL_CODEG_URL:?}` to the backend.

Alternative: a row in the database. The state is in memory, like `busy` of a VM, and the URL comes from `.env`. A table adds a migration and gives nothing.

### Polling: one more host in `poll_once`

`poll_once` adds `is_busy(fetch_statuses, "control-codeg")` to its `asyncio.gather`, next to the VMs. When the result differs from `context.control_busy`, it stores it and broadcasts `control_updated` with `{"busy": ...}`. `is_busy` already turns a failed request into "not busy" and logs it. The host `control-codeg` is the Compose service name, so the literal stays in `activity.py`.

Alternative: a second task with its own loop. It duplicates the 2-second loop and its cancel in `create_app`.

### API: `get_control` in `vm_herd/api.py`

`get_control` returns `{"url": context.control_url, "busy": context.control_busy}` as a `TypedDict`. The page calls it once after `list_vms`.

### Selection: in the page only

A click on Control sets the selected organization of the page to the value `"control"` and calls no backend method. `activate_organization` stays the only stored selection, so a reload opens the last clicked organization.

Alternative: store the Control selection in the database. That needs a column and a migration, and the user wants none.

### Frontend: a plain tab before the organization `Reorder.Item`s

- **Tab:** the Control tab is a plain `div` with `role="tab"`, inside the organization `Reorder.Group` before the items. It is not a `Reorder.Item`, so motion does not drag it, and the organization order does not hold it. It uses the organization tab classes and the same `Indicator`, with `running` set to true and `busy` from the store.
- **Selection:** `selectControl` sets `organizationId` to `"control"` and marks the pane as visited. `selectOrganization` works as before.
- **VM row:** the VM `Reorder.Group` renders only while `organizationId` is not `"control"`. With no VMs of `"control"`, no VM pane is visible and `currentIp` is empty.
- **State:** a store `control` holds `get_control` and follows `control_updated`.
- **Pane:** one more tabpanel with the iframe `<url>/workspace`, visible while `organizationId` is `"control"`. It mounts on the first click and stays mounted.

### e2e: a fake codeg named `control-codeg`

`compose.e2e.yaml` overrides `control-codeg` with the e2e image and `tests/e2e/fake_codeg.py`, so the backend polls a fake at `http://control-codeg:3080`. The e2e backend gets `CONTROL_CODEG_URL: http://control-codeg:3080`, which the browser in the e2e container also resolves. The helper `organization_tabs` in `tests/e2e/test_ui.py` skips the Control tab, so the existing `nth()` indexes stay valid.

## Risks / Trade-offs

- [The control codeg answers slowly] → `Codeg.call` has a 2-second timeout, and `gather` runs the control request in parallel with the VMs. A slow control codeg does not delay the VM indicators by more than that timeout.
- [`CONTROL_CODEG_URL` points to the wrong host] → The iframe shows a browser error, but the indicator still works, because polling does not use the URL.
- [The fake `control-codeg` in e2e replaces the real service] → The e2e project never builds the real control codeg image. Only the base `compose.yaml` runs it.

## Migration Plan

1. `.env` must hold `CONTROL_CODEG_URL`. Yours already does.
2. Run `docker compose up -d --build`. The database does not change.

Rollback: revert the code.
