# Design

## Context

`activity.poll_once` calls a fetch function for each running VM and for the control codeg every 2 seconds. Today the function returns the conversation statuses of the open tabs (`Codeg.open_tab_statuses`). `is_busy` turns every request error into `busy=False`. It also sets `reachable=None` for a timeout, and `poll_once` already skips the reachable update in that case.

codeg 0.42.0 lists background tasks in the `async_tasks` field of `acp_get_session_snapshot_by_conversation`. Each entry has `task_id`, `task_type` and `state`. A live probe showed `state` `running` for the full run of a background shell command, while the conversation was `pending_review` and the session was `connected`. When the task ended, `state` changed to `completed`. The recorded 0.42.0 snapshot in `tests/codeg_0_42_0` has no `async_tasks` field, so codeg omits it when a session has no tasks.

## Goals / Non-Goals

**Goals:**
- A busy VM stays busy through slow polls.
- A VM with a running background task is busy.

**Non-Goals:**
- The `idle` flag of MCP sessions (`vm_herd/mcp.py`). It has the same gap for background tasks. A separate change can use the new snapshot field there.
- The `/ws/events` WebSocket of codeg. The web UI uses it, but HTTP polling gives the same snapshot.

## Decisions

**Timeout keeps the last busy state.** `is_busy` returns `busy=None` with `reachable=None`, and `poll_once` skips the busy update when `busy` is `None`. `Poll.busy` becomes `bool | None`, like `Poll.reachable`. A connection error or an error status still gives `busy=False`. When codeg is down or refuses the token, no agent in it can work. Alternative: keep the busy state for every error. It hides a VM whose codeg died during a run, so we reject it.

**The client returns tab activity, the activity module decides.** `Codeg.open_tab_activity()` replaces `open_tab_statuses()`. It returns a list of `TabActivity(status, running_background_tasks)`. `FetchStatuses` becomes `FetchActivity`. `is_busy` applies the rule: any status `in_progress` or any `running_background_tasks > 0`. The busy rule stays in one module, as the specs split it today.

**Snapshots in parallel for every open tab.** `open_tab_activity` gets the conversations of the open tabs, then calls `snapshot_by_conversation` for each one with `asyncio.gather`. This makes the cycle at most three request rounds long (tabs, conversations, snapshots). Alternative: skip the snapshots when a tab is already `in_progress`. It saves a few requests but adds a branch, and a VM has few tabs.

**`SessionSnapshot` gets `running_background_tasks`.** `snapshot_by_conversation` counts the `async_tasks` entries with `state == "running"`. The `Snapshot` TypedDict gets `async_tasks: NotRequired[list[AsyncTask]]`, because codeg omits the field without tasks. Any task type counts, including `turn`: a running turn means the agent works.

## Risks / Trade-offs

- [More requests per cycle make a timeout more likely] → A timeout now keeps the busy state, so it no longer causes a false idle.
- [A timeout keeps a stale busy state] → The next successful poll corrects it. A VM that times out on every poll stays in its last state until a poll succeeds or the user stops it.
- [codeg can rename `async_tasks` or its states in a later version] → The client tests replay the 0.42.0 shape. A version bump must re-record the fixtures.
