# vm-herd

One page with a tab for each VM. The current tab shows the codeg workspace of the VM. A spinner on a tab means that an open codeg tab on that VM is in progress. A green checkmark means that no open codeg tab is in progress. Right-click a tab to rename it.

## Run

Put the codeg secret in `.env`:

```
CODEG_BEARER=secret
```

Start the stack. The page is on http://localhost:3081/.

```
docker compose up -d --build
```

Add the dev VMs `192.168.0.254` and `192.168.0.198`. Run this once, because each run adds the rows again.

```
docker compose --profile dev run --rm seed
```

## Check

Run ruff, mypy and the unit tests:

```
docker compose --profile check run --rm --build check
```

Run the browser tests against two fake codeg VMs. Then remove the e2e stack, because the next run seeds its database again.

```
docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e
docker compose -f compose.yaml -f compose.e2e.yaml down -v
```

## New codeg version

`vm_herd/codeg.py` is the only code that calls codeg. It targets codeg 0.42.0. For a new version:

1. Record the responses of `list_opened_tabs` and `list_all_conversations` into a new `tests/codeg_<version>/` directory.
2. Point `tests/test_codeg.py` to it and adapt `vm_herd/codeg.py`.
3. Run the check command.
