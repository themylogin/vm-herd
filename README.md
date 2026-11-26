# vm-herd

One page with a tab for each organization and, below it, a tab for each VM of the selected organization. The current VM tab shows the codeg workspace of the VM. A spinner on a tab means that an open codeg tab on that VM is in progress. A green checkmark means that no open codeg tab is in progress. An organization tab shows a spinner when one of its VMs does. Right-click a VM tab to rename it.

## Run

Put the codeg secret and the data directory in `.env`:

```
CODEG_BEARER=secret
DATA_DIR=./data
```

The data directory holds the database `vm-herd.db` and `config.yaml`. git ignores `./data`. Write `config.yaml` before the first start:

```yaml
organizations:
  truenas:
    title: TrueNAS
    type: cattle
    template: "TrueNAS-*"
    dst: /home/themylogin/Dev/truenas
  personal:
    title: Personal
    type: pet
    template: Ubuntu-CLI
    dst: /home/themylogin/Dev/%s
```

Each organization needs `title`, `type` (`cattle` or `pet`), `template` and `dst`. `dst` is an absolute path, and the `dst` of a `pet` contains `%s`. The backend checks the file on start and does not start when it is invalid. On each start, it adds new organizations to the database and updates their titles and order. An organization that you remove from the file stays in the database.

Start the stack. The page is on http://localhost:3081/.

```
docker compose up -d --build
```

Add the dev VMs: `192.168.0.254` to `truenas` and `192.168.0.198` to `personal`. Run this once, because each run adds the rows again.

```
docker compose --profile dev run --rm seed
```

## Check

Run ruff, mypy and the unit tests:

```
docker compose --profile check run --rm --build check
```

Run the browser tests against three fake codeg VMs in the organizations of `tests/e2e/config.yaml`. Then remove the e2e stack, because the next run seeds its database again.

```
docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e
docker compose -f compose.yaml -f compose.e2e.yaml down -v
```

## New codeg version

`vm_herd/codeg.py` is the only code that calls codeg. It targets codeg 0.42.0. For a new version:

1. Record the responses of `list_opened_tabs` and `list_all_conversations` into a new `tests/codeg_<version>/` directory.
2. Point `tests/test_codeg.py` to it and adapt `vm_herd/codeg.py`.
3. Run the check command.
