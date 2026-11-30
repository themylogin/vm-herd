# Tasks

## 1. Reconnect

- [x] 1.1 In `frontend/src/rpc.ts`, add the `onReconnect` parameter and the `open()` loop: retry every 2 seconds until `onopen`; on `onclose` of an open socket reject every pending call with `Error("Connection lost")`, clear the map, wait 2 seconds and reopen; call `onReconnect` after each reopen. Make `call` reject with `Error("Not connected")` when the socket is not open. Verify with `docker compose build frontend`.
- [x] 1.2 In `frontend/src/main.tsx`, pass a resync callback to `connect` that sets the `organizations`, `vms` and `control` stores from `list_organizations`, `list_vms` and `get_control`. Verify in 1.3.
- [x] 1.3 In `tests/e2e/test_ui.py`, add a test class `RpcLink` that routes `/rpc` with `page.route_web_socket`, closes the routed sockets on `drop()`, and closes new ones while `up` is `False`. Add tests:
  - during a drop, `set_statuses("172.30.0.11", ["in_progress"])` keeps the checkmark; after `up`, the spinner shows within 10 seconds, and the iframe of `172.30.0.11` loaded once;
  - a VM created with `ensure_vm` during a drop shows its tab after `up` without `page.reload()`;
  - "Mount" during a drop opens the `Error` dialog with `Not connected`.

  Delete the created VM at the end. Run `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e` and then `down -v`. Verify that all e2e tests pass.

## 2. Documentation

- [x] 2.1 In `README.md`, in the first paragraph after "Pages that are already open keep their tabs.", add that a page reconnects to the backend on its own after a restart and refreshes its tabs; a click made while it is disconnected shows "Not connected". Verify that the sentence is under 25 words each.
