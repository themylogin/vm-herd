# Design

## Context

`frontend/src/rpc.ts` exports `connect(url, onNotification)`. It opens one `WebSocket`, awaits `onopen`, and returns an `Rpc` with `call`. `call` sends a frame and stores the pending promise by id. There is no `onclose` handler. `main.tsx` awaits `connect` at module level, then loads the three lists into module stores. Every action in the component calls `rpc.call` and shows a rejection in the error dialog.

The e2e browser is Playwright Chromium. `context.set_offline(True)` does not close a WebSocket that is already open, so it cannot simulate a drop. `page.route_web_socket` can close the page side of a routed socket, and the suite already uses it. The backend in the e2e stack is not restarted.

## Goals / Non-Goals

**Goals:**
- A page that survives a backend restart without a manual reload.
- State that is current again after the gap.

**Non-Goals:**
- A "disconnected" indicator in the tab bar.
- Replay of notifications missed during the gap. `codeg_reachable` events missed in the gap are lost; the frame recovers on the next visit or page reload, as today.
- A queue of calls made while disconnected.

## Decisions

**One open loop in `rpc.ts`, used for the first open and for every reopen.**
`connect` becomes `connect(url, onNotification, onReconnect)`. An inner `open()` creates the socket and resolves on `onopen`; on `onerror` or `onclose` before open it waits 2 seconds and tries again. `connect` resolves after the first success. `onclose` of an open socket rejects every pending call with `Connection lost`, clears the map, waits 2 seconds, and starts `open()` again. The wait also covers a server that accepts and closes at once, so no retry loop runs without a pause; when that succeeds the loop calls `onReconnect`. Alternative: `location.reload()` on close. Rejected, it drops every codeg frame and its state.

**`main.tsx` passes a resync callback that reloads the three lists.**
It sets the `organizations`, `vms` and `control` stores from `list_organizations`, `list_vms` and `get_control`, the same calls as at page load. The stores drive the tabs, so a VM created or deleted in the gap appears or disappears. Iframe keys do not change, so frames stay. The `reloads` store is untouched.

**`call` on a closed socket rejects at once with `Not connected`.**
It checks `socket.readyState === WebSocket.OPEN` before `send`. Alternative: queue the call until reconnect. Rejected, a rename or a start the user asked for 30 seconds ago should not fire later without their knowledge.

**The e2e tests drop the socket through `page.route_web_socket`.**
A small test class routes every `/rpc` socket to the server and keeps the routes. `drop()` closes them and makes the handler close new sockets at once; setting `up` back lets the next retry through. `set_statuses` during and after the gap proves notifications stop and then flow again. `ensure_vm` during the gap proves the resync. "Mount" during the gap proves the error message; rename does not use the error dialog, so it cannot prove it. Alternative: `context.set_offline`. Rejected, Chromium keeps an open WebSocket alive while offline. Alternative: restart the backend container from the test. Rejected, the test has no Docker socket.

## Risks / Trade-offs

- [A reconnect storm from many open pages after a restart] → one attempt every 2 seconds per page; the backend answers `list_vms` from SQLite and memory.
- [A VM that booted during the gap keeps its failed frame] → the frame recovers on the next page reload; a later change can make the poller resend `codeg_reachable` to a client that just connected.
