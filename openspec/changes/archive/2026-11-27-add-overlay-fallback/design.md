# Design

## Context

`Overlay` in `vm_herd/organizations.py` has the members `individual` and `shared`. `sync_organizations` stores `overlay.model_dump()` as JSON in `organization.overlay` on each backend start. `mount_vm` reads `stored["individual"]` from that JSON and passes it to `VmHerdFs.mount`. That method adds the `overlay` key only when the value is not `None`. vm-herd-fs (change `add-fallback-store`) takes `fallback` as a top-level `mount` param `{"src"}`. It rejects unknown keys, and it requires `fallback.src` to be an existing directory.

## Goals / Non-Goals

**Goals:**
- Send the configured fallback store with every cattle mount, and keep the params of an organization without it unchanged.

**Non-Goals:**
- A check in vm-herd that `fallback.src` exists. The daemon checks it, as it does for the other stores.

## Decisions

### Config shape

A `FallbackOverlay` model with `src` (absolute path) and `extra="forbid"` becomes `Overlay.fallback: FallbackOverlay | None = None`. `FallbackOverlay` duplicates `SharedOverlay`, but the two stay apart, because each mirrors a different daemon param. The fallback lives under `overlay` because the user puts it there in `config.yaml`. `StoredOverlayJson` gains `fallback: FallbackJson | None`.

### No migration

The overlay is a JSON text column. Every backend start rewrites it from the file before it serves the API, so every row has the `fallback` key when `mount_vm` reads it.

### Client

`VmHerdFs.mount` gets the keyword `fallback: FallbackJson | None = None` after `overlay`. It sends `fallback` only when the value is not `None`, like `overlay`. A daemon without `add-fallback-store` rejects the unknown key, so this rule keeps old daemons working when no fallback is configured. `FallbackJson` (`{"src": str}`) lives in `vm_herd/vm_herd_fs.py` next to `OverlayJson`. `MountJson` gains `fallback: FallbackJson | None`, because the daemon now returns it in `mounts`.

### Call sites

Only `mount_vm` passes `stored["fallback"]`. The pet mount at creation and the cattle mount that frees a pet `dst` during a delete stay without it, because a pet organization has no overlay.

## Risks / Trade-offs

- [The deployed vm-herd-fs lacks `add-fallback-store`, and a config sets `fallback`] → Each "Mount" fails with the daemon message in the error dialog. The README says that `fallback` needs that daemon version.
