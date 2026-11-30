# Tasks

## 1. Backend reachable state

- [x] 1.1 Add `reachable: dict[int, bool]` to `Context` in `vm_herd/context.py`. In `apply_states`, pop the entry of a VM that is not running, next to `busy`. Pop it in `stop_vm` and `delete_vm` too. Add a unit test in `tests/test_activity.py`: a stop pops `reachable[1]`, and the next success after a start sends `codeg_reachable`. Make the API tests skip `codeg_reachable` through one `receive` helper, because the first poll sends it before or after the socket connects. Verify that it passes.
- [x] 1.2 In `vm_herd/activity.py`, make `is_busy` return a frozen dataclass `Poll(busy, reachable)`: success gives `Poll(busy, True)`; `httpx2.ConnectError`, `httpx2.ConnectTimeout` and `httpx2.HTTPStatusError` give `Poll(False, False)`; every other `httpx2.HTTPError` gives `Poll(False, None)`. Keep the warning log. In `poll_once`, store `reachable` when it is not `None`, and broadcast `codeg_reachable` with `{"id": vm.id}` when the stored value changes to `True`. The control codeg result ignores `reachable`. Update the existing tests to the new return shape. Add unit tests with a recorded `broadcast`:
  - connection refused, then success, then success sends `codeg_reachable` `{"id": 1}` once;
  - a `HTTPStatusError` with status 401 after success, then success, sends it once;
  - a `ReadTimeout` between two successes sends nothing and leaves `reachable[1]` `True`;
  - the first success after `context_for(database_path, 1)` sends it (missing counts as unreachable);
  - a failing then succeeding `control-codeg` sends no `codeg_reachable`.

  Verify that `docker compose --profile check run --rm --build check` passes ruff, mypy and pytest.

## 2. Frontend reload

- [x] 2.1 In `frontend/src/main.tsx`, replace the `reloads` `useState` with a module-level `store<Record<number, number>>({})`, read with `useSyncExternalStore`. On `codeg_reachable`, increment the count of `params.id` in the handler. Remove `provisionedIds` and the effect that reloads after the first provision. Keep `key={reloads[vm.id] ?? 0}` on the iframe. Verify with `docker compose build frontend`.
- [x] 2.2 In `tests/e2e/fake_codeg.py`, add `available: bool = True`, `POST /control/available` that sets it from `{"available": bool}`, and a `503` answer from every `/api/*` route while it is `False`. Add `set_available(ip, available)` next to `set_statuses` in `tests/e2e/test_ui.py`, and set `172.30.0.13` available in the `reset` fixture. Add e2e tests on `172.30.0.13` with `workspace_loads` and `wait_for_loads`:
  - the current frame of a VM on `172.30.0.13` loads again, once, after `set_available(False)`, a 3 second wait, and `set_available(True)`;
  - the frame of a visited VM on `172.30.0.13` loads again, once, while another VM tab is current, and the current frame does not;
  - a VM on `172.30.0.13` the user never clicked gets no load from the toggle, and a later click loads it once.

  Remove `test_first_provision_reloads_the_current_iframe_once` and `test_first_provision_of_a_hidden_vm_reloads_no_iframe`. Run `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e` and then `down -v`. Verify that all e2e tests pass.

## 3. Documentation

- [x] 3.1 In `README.md`, replace the last sentence of the provision paragraph ("When the first successful run ends and the tab of the VM is current, the page reloads the codeg frame of the VM.") with: the page reloads the codeg frame of a VM when codeg on that VM answers again after it was down, for example after a boot or after the first provision. Verify that `README.md` no longer mentions a reload after the provision run.
