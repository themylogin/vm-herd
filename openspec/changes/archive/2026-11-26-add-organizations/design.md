# Design

## Context

- **Database:** it lives in the named volume `data` at `/data/vm-herd.db`, and the Dockerfile sets `DATABASE_PATH`. `migrate`, `backend` and `seed` mount the volume.
- **VMs:** the table `vm` has `id`, `ip` and `title`. The dev seed takes plain IPs.
- **API:** `list_vms` and `rename_vm` live in `vm_herd/api.py`, and `vm_updated` carries the `VmJson` shape.
- **UI:** `frontend/src/main.tsx` has one `Tabs` for the VMs. Each visited VM has a `TabsContent` with `forceMount`, so its iframe stays loaded.
- **Current data:** the volume holds two VMs: `192.168.0.254`, and `192.168.0.198` with the title `192.168.0.198 xx`.

## Goals / Non-Goals

**Goals:**
- Validate the whole file before the backend serves anything.
- Keep the old VM rows and titles.

**Non-Goals:**
- Any use of `type`, `template` and `dst` beyond validation.
- Organization edits from the UI, and live reload of `config.yaml`. A changed file needs a backend restart.
- Deleting organizations.

## Decisions

**Data directory.** Compose mounts `${DATA_DIR:?}:/data` into `migrate`, `backend` and `seed`, and the named volume goes away. The Dockerfile keeps `DATABASE_PATH=/data/vm-herd.db` and adds `CONFIG_PATH=/data/config.yaml`. `.env` gets `DATA_DIR=./data`, so the data lives in the repository directory. A new `.gitignore` lists `/data`, so git ignores the database and `config.yaml`.

**Config module: `vm_herd/organizations.py`.**
- `load_config(path)` reads the YAML file with a `SafeLoader` subclass that rejects duplicate mapping keys. Plain PyYAML keeps the last duplicate without an error.
- pydantic models check the content:
  - `Config` has `organizations: dict[str, Organization]` with `min_length=1`.
  - `Organization` has `title`, `type: Literal["cattle", "pet"]`, `template` and `dst`. Each string has `min_length=1`.
  - Both models use `extra="forbid"`.
  - A field validator on `dst` requires a leading `/` and no NUL byte. A model validator requires `%s` in `dst` when `type` is `pet`.
- Errors are not caught. The pydantic and YAML errors name the field and the line, and an uncaught error ends the process with a non-zero code.
- Alternative: hand-written checks. Rejected, because pydantic gives the same checks with exact error paths in fewer lines.

**Sync: `sync_organizations(session, config)` in the same module.** For each name in file order, it selects the row by name. It inserts the row if it is missing, then sets `title` and `order` (the position, from 0). It does not touch rows whose name is not in the file. Both `__main__` and `seed` load the config and call the sync before their own work, so the seed works before the backend has run once.

**Schema.**
- New model `Organization`: `id`, `name` (unique), `title`, and `order`. SQLAlchemy quotes the keyword column `order`.
- `Vm` gets `organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"))`.
- A new Alembic revision creates the table and adds the column with batch mode. The column is NOT NULL, so the revision works only on an empty `vm` table. That is true for the new database in `DATA_DIR`.
- SQLite does not enforce foreign keys without `PRAGMA foreign_keys`. vm-herd never deletes organizations, and the seed looks the organization up by name, so the pragma has no effect today. It is left out.

**Data migration, once, by hand.**
1. Create `DATA_DIR` and put the user's `config.yaml` in it.
2. Run `migrate`, which creates the new empty database. Start `backend`, which syncs the organizations.
3. A one-off script reads the two rows from the old volume and inserts them with their ids and titles: `192.168.0.254` into `truenas`, `192.168.0.198` into `personal`.
4. Remove the volume `vm-herd_data`.

No code for this step stays in the repository.

**Seed.** `python -m vm_herd.seed <organization>=<ip> ...` looks each organization up by name. An unknown name raises before the commit, so no row is added. The dev command is `truenas=192.168.0.254 personal=192.168.0.198`.

**API.**
- `api.list_organizations` returns `OrganizationJson` (`id`, `name`, `title`), ordered by `order` and then `id`.
- `VmJson` gets `organization_id`.
- Organizations change only when the backend restarts, so there is no organization notification.

**UI.**
- `main.tsx` loads the organizations once, next to `list_vms`.
- A second `Tabs` above the VM strip selects the organization. The selected organization is kept in state.
- The current VM is kept per organization, in a `Record<number, string>` that defaults to the first VM of the organization.
- The VM `TabsList` shows only the VMs of the selected organization.
- The `TabsContent` elements stay for every visited VM of every organization. A content whose VM is not the current VM of the selected organization is inactive and hidden, so its iframe stays loaded.
- The organization indicator is the VM indicator rule over the organization's VMs: `LoaderCircle` with the label "Busy" if one is busy, otherwise `CircleCheck` with "Idle".
- Colours:
  - The organization strip is `#3c6da5` (user choice). Its labels are white, so they read on the dark blue.
  - The selected organization tab is `#d3e3fd` with dark text, so it joins the VM strip below it.
  - The VM strip does not change: `#d3e3fd`, with the selected VM tab in `#f5f5f5`.
  - Both strips use the `aria-selected` styles and no focus ring, as now.

**Tests.**
- **Unit tests** (`tests/test_organizations.py`): each validation rule, the example file, and the sync cases (insert, update title and order, keep a removed name).
- **Existing tests:** they add an organization through a shared helper and expect `organization_id`.
- **API test:** a new test for `list_organizations`.
- **E2E config:** a `tests/e2e/config.yaml` with `one` (fake VMs `172.30.0.11` and `172.30.0.12`) and `two` (new fake VM `vm-c` at `172.30.0.13`).
- **E2E stack:** `compose.e2e.yaml` replaces the `/data` mount with its own volume and mounts the test config read-only at `/data/config.yaml`.
- **E2E tests:** the existing tests run inside `one`. New tests cover organization selection, the organization indicator, a busy VM in the other organization, and the return to an organization.

## Risks / Trade-offs

- [A new directory on this NFS mount can look empty to Docker] → Check that the container sees `config.yaml`. If it does not, rename the directory away and back.
- [The organization strip and the VM strip take two rows of height] → Accepted. Each row is about 36 px.
- [A typo in the name of an existing organization creates a second organization, and the old one stays] → Accepted, because organizations are never deleted (user choice). Fix it in the database by hand.
- [The NOT NULL column breaks the revision on a database that has VMs] → Only this host has data, and the hand migration avoids the case.
