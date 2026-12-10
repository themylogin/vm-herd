# Proposal

## Why

The UI shows a VM as idle while an agent in one of its codeg tabs still works. This has two causes:

- A codeg request that times out makes the VM not busy. A busy VM answers slowly most often, so the indicator flickers to idle during work.
- codeg sets a conversation to `pending_review` when the agent ends its turn. A background task of that agent can still run. The busy rule reads only the conversation status, so it misses that task.

## What Changes

- A polling request that times out while it waits for the answer keeps the busy state of the VM as it is. The same applies to the control codeg. A connection error or an error status still makes it not busy.
- A VM is also busy when the live session of an open tab has a background task with state `running`. codeg reports these tasks in the `async_tasks` list of the session snapshot.
- The codeg client reads the session snapshot of each open tab in each polling cycle. It returns the number of running background tasks for each tab.
- The session snapshot of a conversation also returns the number of running background tasks.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-activity`: the busy rule counts running background tasks. A timed-out request keeps the busy state of a VM and of the control codeg.
- `codeg-client`: the client returns the activity of open tabs (status and running background tasks) instead of the statuses only. The session snapshot of a conversation returns the number of running background tasks.

## Impact

- `vm_herd/codeg.py`: new snapshot field, open tab activity replaces open tab statuses.
- `vm_herd/activity.py`: busy rule and timeout handling.
- `vm_herd/__main__.py`: the polling function.
- Tests: `tests/test_codeg.py`, `tests/test_activity.py`.
- Each polling cycle sends one more codeg request per open tab.
