# Proposal

## Why

The frontend uses hand-written DOM code and CSS. Codeg uses shadcn/ui, so vm-herd moves to the same toolkit. Then the two UIs look alike, and the tab strip and the context menu use ready-made components.

## What Changes

- Rewrite the frontend in React 19 with Tailwind CSS 4 and shadcn/ui: style `radix-maia`, base colour neutral, lucide icons. This is the codeg setup. Vite stays the build tool, and nginx still serves the files.
- The tab strip uses the shadcn `Tabs`. The current tab still shows the codeg workspace in an iframe, and each iframe stays loaded.
- The indicator uses lucide icons: a spinning loader when the VM is busy, a green check circle when it is not busy.
- **BREAKING (UI behavior)**: a right-click on a tab opens a context menu with the item "Rename". Choosing it replaces the label with a text field. Before, the right-click showed the text field at once.
- The e2e tests follow the new markup and the new rename flow.

Out of scope: dark mode and a theme switch. The backend and the API do not change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-tabs-ui`: rename starts from a context menu item instead of directly from the right-click.

## Impact

- `frontend/`: new React sources, `components.json`, the shadcn components `tabs`, `context-menu` and `input`, and new npm dependencies. `src/main.tsx` replaces `src/main.ts` and `src/style.css`. `src/rpc.ts` stays.
- `tests/e2e/test_ui.py`: new selectors and rename steps.
