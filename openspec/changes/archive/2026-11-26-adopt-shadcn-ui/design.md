# Design

## Context

The frontend is one TypeScript module with DOM code (`src/main.ts`), a WebSocket JSON-RPC client (`src/rpc.ts`) and `src/style.css`. Codeg uses shadcn/ui with the `radix-maia` style, the neutral base colour and lucide icons.

A trial run of the shadcn CLI 4.23 in a scratch container showed three facts:
- `shadcn init -b radix -p maia` on an existing Vite project writes only `components.json`, `src/index.css` and `src/lib/utils.ts`. The Vite template adds much more: ESLint, Prettier and a 229-line theme provider.
- The `maia` preset sets hugeicons and installs `@hugeicons/*`. With `iconLibrary` set to `lucide`, `shadcn add` writes components that import `lucide-react`, but it does not install that package.
- `shadcn init` needs `git` in the container.

## Goals / Non-Goals

**Goals:**
- Same toolkit and look as codeg, with as little own code as possible.

**Non-Goals:**
- Dark mode. The generated `.dark` CSS block stays as generated and has no effect.
- Changes to `rpc.ts`, the backend or the API.

## Decisions

**Init on the existing project, not the Vite template.** Add React and Tailwind to the current `frontend/` by hand, then run `shadcn init -b radix -p maia`. This keeps the files to `components.json`, `index.css`, `lib/utils.ts` and the three components. The CLI runs once, at development time, in a `node:22-alpine` container with `git`. The generated files go into the repository, so the Docker build does not run the CLI.

**Icons: lucide, as in codeg.** Set `iconLibrary` to `lucide` in `components.json` before `shadcn add`. Install `lucide-react` and remove the `@hugeicons/*` packages.

**One component in `src/main.tsx`.** It keeps the VM list, the current id, the ids of visited tabs and the id under rename in `useState`. It connects through `rpc.ts` before the first render, as now. There are no other own components and no state library.

**Tabs.**
- `Tabs` gets `value` set to the current id, and `TabsList` holds one `TabsTrigger` per VM.
- A `TabsContent` with the iframe exists only for visited tabs, so each iframe still loads on the first visit.
- Each content has `forceMount` and the class `data-[state=inactive]:hidden`. Radix unmounts inactive content by default, and that would reload the iframe.

**Indicator.** `LoaderCircle` with `animate-spin` and `aria-label="Busy"`, or `CircleCheck` with a green text colour and `aria-label="Idle"`. The labels give the e2e tests a stable selector.

**Rename.**
- `ContextMenuTrigger asChild` wraps the `TabsTrigger`. `ContextMenuContent` has one `ContextMenuItem` "Rename".
- `ContextMenuTrigger asChild` overwrites the `data-state` of the tab with `closed`. The shadcn `data-active` styles never match, so the tab styles use `aria-selected`.
- During a rename, the shadcn `Input` takes the place of the trigger, not a place inside it. An input inside a `button` gets the button's key handling.
- The field keeps the focus after the menu closes. Radix would move the focus back to the trigger, but the field has replaced the trigger. An e2e test asserts the focus, so `onCloseAutoFocus` is not needed.

**Colours.** The strip uses the Chrome tab strip blue `#d3e3fd`. The selected tab uses the codeg tab bar grey `#f5f5f5`, with rounded top corners only, so it joins the codeg tab bar below.

**Build.** The frontend Dockerfile also copies `vite.config.ts`. The rest of the Dockerfile and `nginx.conf` stay the same.

## Risks / Trade-offs

- [The page bundle grows from about 2 kB to the size of React, Radix and Tailwind] → Accepted. The page loads once on a LAN.
- [A later `shadcn add` writes components that differ from the committed ones] → The components live in the repository. Update them only on purpose.
- [The e2e tests used class names from the old DOM code] → The tests use roles and accessible names: `tab`, `menuitem`, "Busy" and "Idle".
