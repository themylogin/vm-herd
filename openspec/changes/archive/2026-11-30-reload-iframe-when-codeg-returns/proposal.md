# Proposal

## Why

When a VM boots or reboots, its codeg frame in the page tries to load before codeg answers and shows the browser error page. The frame stays on that error page after codeg comes up. The user has to reload the page or click away and back. The backend already polls every running VM's codeg every 2 seconds, but a failed request only means "not busy"; nothing tells the page that codeg is back.

## What Changes

- The backend remembers, per running VM, whether its last codeg request succeeded. It sends the new notification `codeg_reachable` with the VM id when a request succeeds after the VM was unreachable.
- A request counts as failed for this purpose when the connection fails or codeg answers with an error status, such as `401`. A slow answer that hits the 2 second timeout does not change the state, so a busy codeg does not trigger a reload.
- A stopped VM counts as unreachable, so the first successful request after a start sends the notification.
- The page reloads the codeg frame of that VM when it receives `codeg_reachable`. It reloads a hidden frame too, so a VM tab the user visited during the boot does not show the error page later. A VM tab that was never visited has no frame and loads it fresh on the first visit, as before.
- The control codeg sends no such notification. Its frame does not reload.
- The reload after the first provision goes away. The first provision installs and starts codeg, so the poller sees the VM unreachable and then reachable, and the new reload covers that case. One mechanism replaces two.
- The fake codeg of the e2e stack gets a control endpoint to make its API unavailable and available again.

Assumption: "if active" in the request means "if the frame exists on the page". A hidden frame that failed to load stays broken when the user returns to it, and the backend sends the notification once, so the page reloads every frame of that VM.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `vm-activity`: the reachable state of each running VM's codeg and when it changes.
- `vm-api`: the notification `codeg_reachable`.
- `vm-tabs-ui`: the reload of the codeg frame on `codeg_reachable`; the requirement "Reload after the first provision" is removed.

## Impact

- `vm_herd/activity.py`, `vm_herd/context.py`: reachable state and the notification.
- `frontend/src/main.tsx`: the reload counter moves to a module store so the notification handler can bump it. The `provisionedIds` ref and its effect go away.
- `tests/test_activity.py`, `tests/test_api.py`: unit tests. `tests/e2e/fake_codeg.py`, `tests/e2e/test_ui.py`: the availability toggle, new browser tests, and the two provision reload tests go away.
- `README.md`: the sentence about the provision reload becomes a sentence about the reload after codeg returns.
