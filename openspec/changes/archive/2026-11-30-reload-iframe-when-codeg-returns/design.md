# Design

## Context

`activity.poll_once` calls `is_busy` for the control codeg and every running VM with an `ip`, every 2 seconds. `is_busy` catches every `httpx2.HTTPError`, logs a warning and returns `False`. `Context` holds `busy`, `running` and other per-VM dicts; `apply_states` clears `busy` and `ip_pending` when a VM stops. Notifications go out through `broadcast`.

The page keeps a `reloads` counter per VM in component state and uses it as the `key` of the iframe. The "Reload after the first provision" effect bumps it, through `provisionedIds`, a ref of the VMs the page has seen with `provision` `"done"`. The notification handler sits at module level and talks to the component only through the module stores (`vms`, `control`, `terminal`).

The e2e fake codeg (`tests/e2e/fake_codeg.py`) can change its statuses through `POST /control/statuses`. It cannot go down.

## Goals / Non-Goals

**Goals:**
- One notification per return of a VM's codeg, from the existing poll loop, with no extra request.
- No reload of a healthy frame because codeg answered slowly.

**Non-Goals:**
- A "codeg unreachable" indicator in the tab bar.
- A reload of the control codeg frame.

## Decisions

**Reachable state lives in `Context.reachable: dict[int, bool]`, missing means unreachable.**
`apply_states`, `stop_vm` and `delete_vm` pop the entry next to `busy`. So a stopped VM, a VM the backend never polled, and a VM whose request failed all count as unreachable, and the first success after any of them sends the notification. Alternative: a separate "seen down" flag. Rejected, the dict with a default does the same.

**`is_busy` returns a small dataclass `Poll(busy: bool, reachable: bool | None)`.**
`None` means "no information": the request timed out while it waited for the answer (`httpx2.ReadTimeout`, `httpx2.PoolTimeout`). `False` comes from `httpx2.ConnectError`, `httpx2.ConnectTimeout` and `httpx2.HTTPStatusError`. `poll_once` stores `reachable` only when it is not `None`, and sends `codeg_reachable` when the stored value goes from `False` (or missing) to `True`. Alternative: treat every `HTTPError` as unreachable. Rejected, a 2 second read timeout on a loaded codeg would reload a working frame and lose its state. Alternative: require N failures in a row. Rejected, it delays the reload after a boot and still misfires under load.

**A dedicated notification `codeg_reachable` with `{"id"}`, not a `reachable` field on `vm_updated`.**
The page needs an edge, not a state. A field would need edge detection in the page, like `provisionedIds` does for provision. A notification carries the edge itself. The control codeg sends none: its frame has no reload key and its boot is not the case in the request.

**The page bumps the reload counter for the VM id without a check for a mounted iframe.**
`reloads` moves from `useState` into a module-level `store`, so the notification handler can bump it. The provision effect and `provisionedIds` go away: during the first provision the poller sees connection refused until the playbook starts `codeg-server`, and the next successful poll sends `codeg_reachable`. Alternative: keep both. Rejected, the provision reload would fire a second time on the same event. A `key` change on an iframe that is not mounted has no effect, and a later first visit mounts the iframe fresh. So "reload every frame of that VM" needs no condition.

**The e2e fake codeg gets `POST /control/available` with `{"available": bool}`.**
While unavailable, every `/api/*` route answers `503`. `HTTPStatusError` makes the VM unreachable, so the browser test can take `172.30.0.13` down and up and count workspace loads with the existing `workspace_loads` helper. Alternative: stop the container from the test. Rejected, the test has no Docker socket.

## Risks / Trade-offs

- [A `503` or `401` during a boot sends the notification only once the request succeeds] → that is the intended edge; no reload happens while codeg still fails.
- [The page reloads a frame that did not fail, when a request to a healthy codeg got a connection error once] → a connection error from a healthy codeg is rare on the LAN; the reload costs the scroll position of the frame, codeg keeps the tabs server-side.
- [A page that connected after the return gets no notification] → it loads the frame fresh on the first visit, same as today.
