# Tasks

## 1. Toolkit setup

- [x] 1.1 Add React 19, `@vitejs/plugin-react`, Tailwind 4 (`tailwindcss`, `@tailwindcss/vite`) and the React types to `frontend/`. Add `vite.config.ts` with both plugins and the `@` alias. Set `jsx` and the `@/*` path in `tsconfig.json`. Put `@import "tailwindcss";` in `src/index.css`. Verify that `npm run build` passes in a `node:22-alpine` container.
- [x] 1.2 In a `node:22-alpine` container with `git`, run `shadcn init -b radix -p maia`. Set `iconLibrary` to `lucide` and run `shadcn add tabs context-menu input`. Install `lucide-react` and remove `@hugeicons/*`. Verify that `components.json` has `radix-maia`, `neutral` and `lucide`, and that `package.json` has no `@hugeicons` entry.

## 2. Page

- [x] 2.1 Write `src/main.tsx`: the VM list from `list_vms` and `vm_updated`, the `Tabs` with one trigger per VM, and one `TabsContent` per visited VM with `forceMount`, `data-[state=inactive]:hidden` and the iframe. Add the `LoaderCircle` and `CircleCheck` indicators with the labels "Busy" and "Idle". Delete `src/main.ts` and `src/style.css`, and point `index.html` to `main.tsx`. Add `vite.config.ts` to the frontend Dockerfile. Verify that `docker compose up -d --build` serves the page on port 3081.
- [x] 2.2 Add the context menu with "Rename" and the inline `Input` (Enter or focus loss saves). Verify with the e2e rename tests that the field keeps the focus after the menu closes.

## 3. Tests

- [x] 3.1 Change `tests/e2e/test_ui.py` to use the roles `tab` and `menuitem`, `aria-selected`, and the labels "Busy" and "Idle". Make the rename tests choose "Rename" first. Verify that `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e` passes, then run `down -v`.
- [x] 3.2 Run `docker compose --profile check run --rm --build check` and verify that ruff and mypy pass on the changed tests.
- [x] 3.3 Ask the user to check the page in the browser: the look, the tabs, the indicators and the rename through the context menu.
