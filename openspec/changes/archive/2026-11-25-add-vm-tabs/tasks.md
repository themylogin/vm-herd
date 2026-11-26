# Tasks

## 1. Project scaffold

- [x] 1.1 Create `pyproject.toml` for project `vm-herd` with uv, the runtime dependencies, and a dev group (ruff, mypy, pytest, playwright). Add the ruff config (line length 120; E, F, ASYNC, TID, I) and `[tool.mypy] strict = true`. Verify that `uv lock` runs in Docker.
- [x] 1.2 Write the backend `Dockerfile` with a runtime stage and a test stage. Write `compose.yaml` with `migrate`, `backend`, `frontend` and `seed` (profile `dev`). Add `check` (profile `check`). Pass `CODEG_BEARER` from `.env` to `backend` only. Verify that `docker compose config` passes.

## 2. Database

- [x] 2.1 Add the `Vm` model (`id`, `ip`, `title`) and Alembic with the date file template. Add the first revision. Verify that `docker compose run --rm migrate` creates the `vm` table in the volume.
- [x] 2.2 Add `python -m vm_herd.seed <ip> ...`. Verify that `docker compose --profile dev run --rm seed` inserts `192.168.0.254` and `192.168.0.198` with the IP as title.

## 3. Codeg client

- [x] 3.1 Record the `list_opened_tabs` and `list_all_conversations` responses from codeg 0.42.0 as test data. Include one draft tab and one conversation without an open tab.
- [x] 3.2 Implement `vm_herd/codeg.py` (`Codeg.open_tab_statuses`, bearer header, 2-second timeout, raise on non-2xx). Verify with pytest through `httpx2.MockTransport`: the token header, the join, a skipped draft tab, and errors on 401 and connection refusal.

## 4. API and activity

- [x] 4.1 Implement `vm_herd/api.py` (`list_vms`, `rename_vm`) and `vm_herd/app.py` (lifespan, `/rpc` WebSocket, dispatch, broadcast). Verify with `TestClient` tests on a migrated temporary database: `list_vms` shape and order, rename and persistence, `-32602` for an unknown id, `-32601` for an unknown method, and the `vm_updated` notification to a second client.
- [x] 4.2 Implement `vm_herd/activity.py` (busy rule, 2-second cycle, change detection, warning on failure). Verify with pytest and a fake `Codeg`: each busy-rule scenario, no notification without a change, and a new row polled in the next cycle.
- [x] 4.3 Add `vm_herd/__main__.py`. Verify that `docker compose stop backend` ends the container in less than 2 seconds.
- [x] 4.4 Run `docker compose --profile check run --rm --build check` and verify that ruff, mypy and pytest pass.

## 5. Frontend

- [x] 5.1 Create `frontend/` with Vite and TypeScript, `rpc.ts`, the tab strip, one lazy iframe per VM, the spinner and checkmark, and right-click rename (Enter or focus loss saves). Write the `Dockerfile` (Node build, nginx) and `nginx.conf` with the `/rpc` WebSocket proxy. Verify that `docker compose up -d --build` serves the page on port 3081.
- [x] 5.2 Run the dev stack with the seed against the two real VMs. Ask the user to check the tabs, the iframes, the indicators and rename in the browser.

## 6. End-to-end tests

- [x] 6.1 Write `tests/e2e/fake_codeg.py` (the two codeg methods, `/workspace`, `POST /control/statuses`). Write `compose.e2e.yaml` with the static subnet, two fake VMs, the seed with fake IPs, and a Playwright runner. Verify that the runner reaches `http://frontend/`.
- [x] 6.2 Write Playwright tests for each `vm-tabs-ui` scenario: page load, tab switch, iframe kept, spinner on and off, rename with reload, rename seen in a second browser context, and no secret in the vm-herd responses. Verify that `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e` passes (the file sets the project name `vm-herd-e2e`).
- [x] 6.3 Document the run, seed, check and e2e commands in `README.md`. Verify that each command runs as written.
