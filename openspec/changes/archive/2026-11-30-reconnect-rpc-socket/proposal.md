# Proposal

## Why

The page opens one WebSocket to `/rpc` and never reopens it. After a backend restart, or any drop of the connection, the page looks normal but receives no notification: no busy spinner, no new tab from another browser, no `provision` state and no reload of a codeg frame. Every action fails until the user reloads the page. This is the likely reason the reload after the first provision never showed in practice.

## What Changes

- When the WebSocket closes, the page opens a new one. It tries again every 2 seconds until it succeeds. The first open uses the same loop.
- After a new connection, the page loads `list_organizations`, `list_vms` and `get_control` again, so the state it missed while it was disconnected is current. The selected organization, the current VM tabs and the codeg frames stay as they are.
- A call made while the page is disconnected fails with the message `Not connected`. The existing error dialog shows it. A call whose answer was pending when the socket closed fails with `Connection lost`.
- The page shows no connection indicator.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `vm-tabs-ui`: the reconnect, the resync after it, and the error messages of calls made while disconnected.

## Impact

- `frontend/src/rpc.ts`: the reconnect loop and the pending-call rejection.
- `frontend/src/main.tsx`: the resync after a reconnect.
- `tests/e2e/test_ui.py`: browser tests that take the browser context offline and back.
- `README.md`: one sentence about the reconnect.
