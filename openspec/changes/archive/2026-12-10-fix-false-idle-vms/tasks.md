# Tasks

## 1. Codeg client

- [x] 1.1 Add `AsyncTask` TypedDict and `async_tasks: NotRequired[list[AsyncTask]]` to `Snapshot`. Add `running_background_tasks` to `SessionSnapshot`, counted from entries with `state == "running"`. Update the snapshot tests in `tests/test_codeg.py`, and add one that patches the recorded snapshot with states `running`, `running`, `completed` and expects 2.
- [x] 1.2 Replace `open_tab_statuses` with `open_tab_activity`, which returns `TabActivity(status, running_background_tasks)` per open tab. It gets the snapshots of all open-tab conversations with `asyncio.gather`. A `None` snapshot gives 0. Rewrite the `open_tab_statuses` tests for the new method. Add a test where conversation 9 is `pending_review` with one running task. Assert the `conversationId` that codeg receives.

## 2. Activity

- [x] 2.1 Replace `FetchStatuses` with `FetchActivity` in `vm_herd/activity.py`, `vm_herd/app.py` and `vm_herd/__main__.py`. In `is_busy`, a VM is busy if any tab is `in_progress` or has `running_background_tasks > 0`. Extend `test_busy_rule` with a `pending_review` tab with 1 running task (busy) and one with 0 (not busy).
- [x] 2.2 Make `Poll.busy` `bool | None`. Return `busy=None` for a timeout. Skip the busy update for VMs and for the control codeg when `busy` is `None`. Add tests: a busy VM stays busy after a `ReadTimeout`, and the busy control codeg stays busy after a `ReadTimeout`. Keep `test_failed_request_is_not_busy_and_logs_a_warning` passing for `ConnectError`.

## 3. Integration

- [x] 3.1 Run `docker compose --profile check run --rm check` and verify that tests, ruff and mypy pass.
- [x] 3.2 Run the e2e suite with `compose.e2e.yaml` and verify that `test_indicator_follows_busy_state` still passes. The fake codeg returns `null` snapshots for status tabs, so it checks the new snapshot requests against a codeg without sessions.
- [x] 3.3 Run the backend against a VM. Start a background command in a codeg tab there and end the turn. Verify that the VM tab shows Busy until the command ends, then Idle.
