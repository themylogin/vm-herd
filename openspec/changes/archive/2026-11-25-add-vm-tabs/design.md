# Design

## Context

`vm-herd` is empty. Each VM serves codeg 0.42.0 on port 3080. The codeg API is `POST /api/<method>` with a JSON body and a bearer token. Two calls give the status of each open codeg tab:

- `list_opened_tabs` returns `{"items": [{"conversation_id": 9, ...}], "version": 39}`. `conversation_id` is `null` for draft tabs.
- `list_all_conversations` returns `[{"id": 9, "status": "in_progress", ...}]`. It returns no transcript.

The codeg UI colours its tab dots from the same `status` field.

## Goals / Non-Goals

**Goals:**
- A codeg API change touches only `vm_herd/codeg.py` and its recorded test data.
- One `docker compose up` starts the full stack.

**Non-Goals:**
- Authentication for the vm-herd page itself.
- Use of the codeg WebSocket events. Polling is enough for one indicator.

## Decisions

**One Python project `vm-herd`, package `vm_herd`.** It holds the backend, the codeg client, the seed script, the migrations and the tests. Services differ only by their Compose command.

**Backend stack: Starlette, uvicorn, jsonrpcserver.** `vm_herd/app.py` only wires: the lifespan, the `/rpc` WebSocket route, and `async_dispatch` with an inline `methods={...}` table. `list_vms` and `rename_vm` live in `vm_herd/api.py`. FastAPI adds nothing here, because the API is not HTTP routes.

**Storage: SQLAlchemy 2 async with aiosqlite.** The database file is `/data/vm-herd.db` on a named volume. Alembic uses the sync `sqlite` driver and the `%Y-%m-%d_%H-%M-<slug>` file template. A one-shot `migrate` service runs `alembic upgrade head`. `backend` starts only after it completes. The app never migrates and has no fallback for a missing table.

**Codeg client: `vm_herd/codeg.py`.** `Codeg(ip, token, http)` has one public method, `open_tab_statuses() -> list[ConversationStatus]`. It calls `list_opened_tabs` and `list_all_conversations` and joins them by conversation id. `TypedDict`s type the codeg 0.42.0 responses. httpx2 raises on a non-2xx status and after a 2-second timeout.
- Alternative: `get_folder_conversation` per tab. Rejected, because it returns the full transcript every 2 seconds.
- Alternative: subscribe to codeg WebSocket events. Rejected, because it couples vm-herd to a larger, unstable part of codeg.

**Activity loop: `vm_herd/activity.py`.** The lifespan starts one asyncio task. Each cycle reads all `vm` rows and polls all VMs at the same time. It compares each result with an in-memory `dict[int, bool]` and sends `vm_updated` for each change. Then it sleeps 2 seconds. A failed poll counts as not busy and logs one warning line. The busy state stays in memory, because it is live data.

**Notifications.** The app keeps the set of open WebSockets. `rename_vm` and the activity loop call one `broadcast(vm)` function.

**Frontend: Vite and TypeScript, no framework.** The page has one tab strip and one iframe per VM. The page creates an iframe on the first visit to a tab and hides it when the tab is not current. A small client in `frontend/src/rpc.ts` matches responses by `id` and sends notifications to a handler. A Node build stage feeds an nginx image. nginx serves the files and proxies `/rpc` to `backend:8000` with WebSocket upgrade headers. The page and the API share one origin, so no CORS is necessary.

**Secret.** Compose passes `CODEG_BEARER` from `.env` to `backend` only. The iframe loads codeg directly from the VM. The user signs in to codeg inside the iframe, as in the POC.

**Dev seed.** `python -m vm_herd.seed <ip> ...` inserts one row per IP with the IP as title. The `seed` service in the `dev` profile runs it with `192.168.0.254 192.168.0.198`.

**Tests.**
- Profile `check`: ruff, `mypy --strict` and pytest in the backend test image.
  - Codeg client tests replay responses that were recorded from codeg 0.42.0 through `httpx2.MockTransport`.
  - API tests open WebSockets through the Starlette `TestClient` on a temporary database. A test helper migrates that database.
- Profile `e2e`: a second Compose file, `compose.e2e.yaml`, with its own project name and volume.
  - Two fake codeg containers run on a static subnet at `172.30.0.11` and `172.30.0.12`, port 3080. Each serves the two codeg methods, a `/workspace` page, and `POST /control/statuses` to set tab statuses.
  - The seed adds the two fake IPs.
  - A Playwright (Python) runner drives Chromium against `http://frontend/` and covers the `vm-tabs-ui` scenarios.
  - The fake codeg is test code in `tests/e2e/fake_codeg.py`.

**Shutdown.** uvicorn handles SIGTERM itself, so `vm_herd/__main__.py` adds no signal handler.

## Risks / Trade-offs

- [A VM that is down shows a green checkmark, as the user asked] → The backend logs a warning for each failed poll.
- [A new codeg version changes the response shape] → Record new responses, adapt `codeg.py`, and run the `check` profile.
- [A codeg version adds frame-blocking headers] → The iframe goes blank. codeg 0.42.0 sends no `X-Frame-Options` and no CSP.
- [The page has no login, so anyone who reaches port 3081 can rename VMs] → Accepted for the POC.
- [The e2e subnet `172.30.0.0/24` collides with a local network] → Change the subnet in `compose.e2e.yaml`.

## Migration Plan

New project, no data to migrate. To start it:

1. Create `.env` with `CODEG_BEARER=secret`.
2. Run `docker compose up -d --build`.
3. Run `docker compose --profile dev run --rm seed` once.
