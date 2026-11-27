# Proposal

## Why

Seven requirements have a description longer than 500 characters, so `openspec validate --specs --strict` fails for `organizations`, `vm-api` and `vm-tabs-ui`.

## What Changes

- Each long requirement keeps its name and all its scenarios. Its description loses one or more behaviors.
- Each removed behavior becomes its own requirement with a new scenario.
- No behavior changes. The new scenarios describe what the code already does.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organizations`: "Config file format", "Config validation" and "Organization table sync" get shorter. New: "Template glob", "Overlay validation", "Organization order on sync".
- `vm-api`: "Create VM" and "Delete VM" get shorter. New: "Create VM result", "Create VM errors", "Delete VM retry".
- `vm-tabs-ui`: "Create from the dialog" and "Provision item in the context menu" get shorter. New: "Memory field step", "Dialog locked while creating", "Provision icon colour on focus".

## Impact

- Main specs under `openspec/specs/` only. No code, test or README change.
