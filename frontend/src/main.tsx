import {
  CircleCheck,
  CircleX,
  HardDrive,
  LoaderCircle,
  Pencil,
  Play,
  Plus,
  Power,
  RefreshCw,
  Square,
  SteeringWheel,
  Trash2,
} from "lucide-react"
import { Reorder } from "motion/react"
import { FormEvent, useEffect, useRef, useState, useSyncExternalStore } from "react"
import { createRoot } from "react-dom/client"

import {
  ContextMenu,
  ContextMenuContent,
  ContextMenuItem,
  ContextMenuLabel,
  ContextMenuTrigger,
} from "@/components/ui/context-menu"
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import "./index.css"
import { randomName } from "./names"
import { connect } from "./rpc"

type Organization = {
  id: number
  name: string
  title: string
  type: "cattle" | "pet"
  template: string
  active: boolean
  active_vm_id: number | null
}
type Provision = "running" | "failed" | "done"
type Vm = {
  id: number
  organization_id: number
  name: string
  ip: string | null
  title: string
  template: string
  busy: boolean
  mounted: boolean
  running: boolean
  ip_pending: boolean
  provision: Provision | null
}
type Template = { name: string; cpus: number; memory: number; disks: number; disk_size: number }
type Terminal = { id: number | null; text: string }
type Control = { url: string; busy: boolean }

function store<T>(initial: T) {
  let value = initial
  const subscribers = new Set<() => void>()
  return {
    get: () => value,
    set(next: T) {
      value = next
      subscribers.forEach((notify) => notify())
    },
    subscribe(notify: () => void) {
      subscribers.add(notify)
      return () => subscribers.delete(notify)
    },
  }
}

const organizations = store<Organization[]>([])
const vms = store<Vm[]>([])
const terminal = store<Terminal>({ id: null, text: "" })
const control = store<Control>({ url: "", busy: false })
const reloads = store<Record<number, number>>({})

const url = new URL("/rpc", location.href)
url.protocol = url.protocol.replace("http", "ws")

async function resync() {
  organizations.set((await rpc.call("list_organizations")) as Organization[])
  vms.set((await rpc.call("list_vms")) as Vm[])
  control.set((await rpc.call("get_control")) as Control)
}

const rpc = await connect(
  url.href,
  (method, params) => {
    if (method === "vm_updated") {
      const updated = params as Vm
      vms.set(vms.get().map((vm) => (vm.id === updated.id ? updated : vm)))
    }
    if (method === "control_updated") {
      const updated = params as { busy: boolean }
      control.set({ ...control.get(), busy: updated.busy })
    }
    if (method === "vm_created") {
      vms.set([...vms.get(), params as Vm])
    }
    if (method === "organizations_reordered") {
      const reordered = params as { ids: number[] }
      organizations.set(reordered.ids.map((id) => organizations.get().find((organization) => organization.id === id)!))
    }
    if (method === "vms_reordered") {
      const reordered = params as { organization_id: number; ids: number[] }
      const others = vms.get().filter((vm) => vm.organization_id !== reordered.organization_id)
      vms.set([...others, ...reordered.ids.map((id) => vms.get().find((vm) => vm.id === id)!)])
    }
    if (method === "vm_deleted") {
      const deleted = params as { id: number }
      vms.set(vms.get().filter((vm) => vm.id !== deleted.id))
    }
    if (method === "codeg_reachable") {
      const { id } = params as { id: number }
      reloads.set({ ...reloads.get(), [id]: (reloads.get()[id] ?? 0) + 1 })
    }
    if (method === "provision_output") {
      const output = params as { id: number; text: string }
      const current = terminal.get()
      if (output.id === current.id) {
        terminal.set({ id: current.id, text: current.text + output.text })
      }
    }
  },
  resync,
)
await resync()

const tabList = "flex h-9 w-full items-center justify-start px-2 pt-[3px]"
const tab =
  "relative inline-flex h-full cursor-pointer items-center justify-center gap-1.5 rounded-t-lg border border-transparent px-3 py-1 text-sm font-medium whitespace-nowrap transition-colors select-none [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4"

function Indicator({
  busy,
  running,
  pending,
  waiting,
}: {
  busy: boolean
  running: boolean
  pending: boolean
  waiting: boolean
}) {
  if (pending) {
    return <LoaderCircle aria-label="Pending" className="animate-spin text-red-600" />
  }
  if (!running) {
    return <Power aria-label="Stopped" className="text-neutral-400" />
  }
  if (waiting) {
    return <LoaderCircle aria-label="Waiting" className="animate-spin text-purple-600" />
  }
  if (busy) {
    return <LoaderCircle aria-label="Busy" className="animate-spin" />
  }
  return <CircleCheck aria-label="Idle" className="text-green-600" />
}

function provisionLabel(state: Provision | null) {
  if (state === "running") {
    return "Provisioning"
  }
  if (state === "failed") {
    return "Provision failed"
  }
  if (state === "done") {
    return "Provisioned"
  }
  return ""
}

function ProvisionIcon({ state }: { state: Provision }) {
  if (state === "running") {
    return <LoaderCircle aria-label="Provisioning" className="size-4 animate-spin" />
  }
  if (state === "failed") {
    return <CircleX aria-label="Failed" className="size-4 text-red-600" />
  }
  return <CircleCheck aria-label="Done" className="size-4 text-green-600" />
}

function firstVm(organizationId: string) {
  return String(vms.get().find((vm) => String(vm.organization_id) === organizationId)?.id)
}

function App() {
  const list = useSyncExternalStore(vms.subscribe, vms.get)
  const output = useSyncExternalStore(terminal.subscribe, terminal.get)
  const controlState = useSyncExternalStore(control.subscribe, control.get)
  const reloadCounts = useSyncExternalStore(reloads.subscribe, reloads.get)
  const organizationList = useSyncExternalStore(organizations.subscribe, organizations.get)
  const [organizationId, setOrganizationId] = useState(() =>
    String((organizations.get().find((organization) => organization.active) ?? organizations.get()[0])?.id),
  )
  const [currentVms, setCurrentVms] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      organizations
        .get()
        .filter((organization) => vms.get().some((vm) => vm.id === organization.active_vm_id))
        .map((organization) => [String(organization.id), String(organization.active_vm_id)]),
    ),
  )
  const [visited, setVisited] = useState(() => [currentVms[organizationId] ?? firstVm(organizationId)])
  const [renaming, setRenaming] = useState<number>()
  const [adding, setAdding] = useState(false)
  const [creating, setCreating] = useState(false)
  const [pending, setPending] = useState<number[]>([])
  const [templates, setTemplates] = useState<Template[]>([])
  const [template, setTemplate] = useState<string>()
  const [error, setError] = useState<string>()
  const [provisioning, setProvisioning] = useState<number>()
  const [failure, setFailure] = useState<string>()
  const [deleting, setDeleting] = useState<Vm>()
  const [organizationDraft, setOrganizationDraft] = useState<number[]>()
  const [vmDraft, setVmDraft] = useState<number[]>()
  const dragged = useRef(false)
  const screen = useRef<HTMLPreElement>(null)
  const ownVms = list.filter((vm) => String(vm.organization_id) === organizationId)
  const remembered = currentVms[organizationId]
  const current = ownVms.some((vm) => String(vm.id) === remembered) ? remembered : firstVm(organizationId)
  const organization = organizationList.find((organization) => String(organization.id) === organizationId)
  const cattle = organization?.type === "cattle"
  const organizationOrder = organizationDraft ?? organizationList.map((item) => item.id)
  const vmOrder = vmDraft ?? ownVms.map((vm) => vm.id)
  const chosen = templates.find((item) => item.name === template)
  const provisioned = list.find((vm) => vm.id === provisioning)
  const provisionState = provisioned?.provision ?? null
  const currentIp = ownVms.find((vm) => String(vm.id) === current)?.ip

  useEffect(() => {
    if (provisioning !== undefined && provisionState !== "running") {
      loadOutput(provisioning)
    }
  }, [provisioning, provisionState])

  useEffect(() => {
    if (screen.current) {
      screen.current.scrollTop = screen.current.scrollHeight
    }
  }, [output.text])

  function visit(vmId: string) {
    setVisited((ids) => [...new Set([...ids, vmId])])
  }

  function selectOrganization(value: string) {
    const vmId = currentVms[value] ?? firstVm(value)
    setOrganizationId(value)
    setCurrentVms((ids) => ({ ...ids, [value]: vmId }))
    visit(vmId)
    act("activate_organization", { id: Number(value) })
  }

  function selectVm(value: string) {
    setCurrentVms((ids) => ({ ...ids, [organizationId]: value }))
    visit(value)
    act("activate_vm", { id: Number(value) })
  }

  function selectControl() {
    setOrganizationId("control")
    visit("control")
  }

  function rename(id: number, title: string) {
    setRenaming(undefined)
    rpc.call("rename_vm", { id, title })
  }

  function openDialog(open: boolean) {
    setAdding(open)
    setError(undefined)
    setTemplates([])
    setTemplate(undefined)
    if (!open) {
      return
    }
    rpc
      .call("list_templates", { organization_id: Number(organizationId) })
      .then((result) => {
        const items = result as Template[]
        setTemplates(items)
        setTemplate(items[0]?.name)
        if (items.length === 0) {
          setError(`No template matches ${organization?.template}`)
        }
      })
      .catch((failure: Error) => setError(failure.message))
  }

  function defaultName() {
    if (cattle) {
      return randomName(new Set(ownVms.map((vm) => vm.name)))
    }
    return ""
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setCreating(true)
    setError(undefined)
    try {
      const vm = (await rpc.call("create_vm", {
        organization_id: Number(organizationId),
        name: data.get("name") as string,
        template,
        cpus: Number(data.get("cpus")),
        memory: Math.round(Number(data.get("memory")) * 1024),
        disks: Number(data.get("disks")),
        disk_size: Number(data.get("disk_size")),
      })) as Vm
      setAdding(false)
      selectVm(String(vm.id))
    } catch (failure) {
      setError((failure as Error).message)
    }
    setCreating(false)
  }

  function act(method: string, params?: object) {
    return rpc.call(method, params).catch((error: Error) => setFailure(error.message))
  }

  function saveOrder(draft: number[] | undefined, stored: number[], method: string, params: object, clear: () => void) {
    if (draft === undefined || draft.join() === stored.join()) {
      clear()
      return
    }
    act(method, { ...params, ids: draft }).finally(clear)
  }

  function clickUnlessDragged(select: () => void) {
    if (!dragged.current) {
      select()
    }
  }

  async function power(method: string, id: number) {
    setPending((ids) => [...ids, id])
    try {
      await rpc.call(method, { id })
    } catch (error) {
      setFailure((error as Error).message)
    }
    setPending((ids) => ids.filter((pendingId) => pendingId !== id))
  }

  function loadOutput(id: number) {
    rpc.call("provision_output", { id }).then((result) => terminal.set({ id, text: result as string }))
  }

  function openProvision(id: number) {
    terminal.set({ id, text: "" })
    setProvisioning(id)
    loadOutput(id)
  }

  function provision(id: number) {
    terminal.set({ id, text: "" })
    act("provision_vm", { id })
  }

  return (
    <div className="flex h-screen flex-col">
      <Reorder.Group
        as="div"
        role="tablist"
        axis="x"
        values={organizationOrder}
        onReorder={setOrganizationDraft}
        className={`${tabList} bg-[#3c6da5]`}
      >
        <div
          role="tab"
          aria-selected={organizationId === "control"}
          onClick={selectControl}
          className={`${tab} flex-none text-white/80 aria-[selected=false]:hover:text-white aria-selected:bg-[#d3e3fd] aria-selected:text-foreground [&_svg]:-translate-y-px`}
        >
          <SteeringWheel aria-hidden />
          <Indicator busy={controlState.busy} running pending={false} waiting={false} />
          Control
        </div>
        {organizationOrder.flatMap((id) =>
          organizationList
            .filter((organization) => organization.id === id)
            .map((organization) => (
              <Reorder.Item
                key={organization.id}
                as="div"
                value={organization.id}
                drag="x"
                onDragStart={() => (dragged.current = true)}
                onDragEnd={() =>
                  saveOrder(
                    organizationDraft,
                    organizationList.map((item) => item.id),
                    "reorder_organizations",
                    {},
                    () => setOrganizationDraft(undefined),
                  )
                }
                className="h-full flex-none"
              >
                <div
                  role="tab"
                  aria-selected={String(organization.id) === organizationId}
                  onPointerDown={() => (dragged.current = false)}
                  onClick={() => clickUnlessDragged(() => selectOrganization(String(organization.id)))}
                  className={`${tab} text-white/80 aria-[selected=false]:hover:text-white aria-selected:bg-[#d3e3fd] aria-selected:text-foreground [&_svg]:-translate-y-px`}
                >
                  <Indicator
                    busy={list.some((vm) => vm.organization_id === organization.id && vm.busy)}
                    running
                    pending={false}
                    waiting={false}
                  />
                  {organization.title}
                </div>
              </Reorder.Item>
            )),
        )}
        <button
          type="button"
          aria-label="Refresh"
          onClick={() => act("refresh_vms")}
          className="-mt-[3px] ml-auto flex w-7 items-center justify-center self-stretch rounded-md text-white/80 hover:text-white"
        >
          <RefreshCw className="size-4" />
        </button>
      </Reorder.Group>
      <div className="flex min-h-0 flex-1 flex-col">
        {organizationId !== "control" && (
          <Reorder.Group
            as="div"
            role="tablist"
            axis="x"
            values={vmOrder}
            onReorder={setVmDraft}
            className={`${tabList} bg-[#d3e3fd]`}
          >
            {vmOrder.flatMap((id) =>
              ownVms
                .filter((vm) => vm.id === id)
                .map((vm) =>
                  vm.id === renaming ? (
                    <Input
                      key={vm.id}
                      autoFocus
                      defaultValue={vm.title}
                      onFocus={(event) => event.target.select()}
                      onBlur={(event) => rename(vm.id, event.target.value)}
                      onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
                      className="h-7 w-40"
                    />
                  ) : (
                    <Reorder.Item
                      key={vm.id}
                      as="div"
                      value={vm.id}
                      drag="x"
                      onDragStart={() => (dragged.current = true)}
                      onDragEnd={() =>
                        saveOrder(
                          vmDraft,
                          ownVms.map((item) => item.id),
                          "reorder_vms",
                          { organization_id: Number(organizationId) },
                          () => setVmDraft(undefined),
                        )
                      }
                      className="h-full flex-none"
                    >
                      <ContextMenu>
                        <ContextMenuTrigger asChild>
                          {/* ContextMenuTrigger overwrites data-state with "closed", so style aria-selected */}
                          <div
                            role="tab"
                            aria-selected={String(vm.id) === current}
                            onPointerDown={() => (dragged.current = false)}
                            onClick={() => clickUnlessDragged(() => selectVm(String(vm.id)))}
                            onDoubleClick={() => cattle && setRenaming(vm.id)}
                            className={`${tab} text-neutral-600 aria-[selected=false]:hover:bg-[#a8c7fa] aria-[selected=false]:hover:text-foreground data-[state=open]:bg-[#a8c7fa] aria-selected:bg-[#f5f5f5] aria-selected:text-foreground`}
                          >
                            <Indicator
                              busy={vm.busy}
                              running={vm.running}
                              pending={pending.includes(vm.id)}
                              waiting={vm.ip_pending || vm.provision === "running"}
                            />
                            {vm.mounted && <HardDrive aria-label="Mounted" className="text-orange-500" />}
                            {vm.title}
                          </div>
                        </ContextMenuTrigger>
                        <ContextMenuContent>
                          <ContextMenuLabel className="flex items-center gap-2">
                            {vm.ip_pending && <LoaderCircle aria-label="Resolving" className="size-4 animate-spin" />}
                            {vm.ip ?? (vm.ip_pending ? "Waiting for IP" : "Unknown IP")}
                            {cattle && ` (${vm.name})`}
                          </ContextMenuLabel>
                          {cattle && vm.template !== "" && <ContextMenuLabel>{vm.template}</ContextMenuLabel>}
                          {cattle && !vm.mounted && (
                            <ContextMenuItem onSelect={() => act("mount_vm", { id: vm.id })}>
                              <HardDrive />
                              Mount
                            </ContextMenuItem>
                          )}
                          {cattle && vm.mounted && (
                            <ContextMenuItem className="text-green-600 focus:text-green-600">
                              <HardDrive className="text-green-600" />
                              Mounted
                            </ContextMenuItem>
                          )}
                          {vm.running ? (
                            <ContextMenuItem onSelect={() => power("stop_vm", vm.id)}>
                              <Square />
                              Stop
                            </ContextMenuItem>
                          ) : (
                            <ContextMenuItem onSelect={() => power("start_vm", vm.id)}>
                              <Play />
                              Start
                            </ContextMenuItem>
                          )}
                          {vm.running && vm.provision !== null && (
                            <ContextMenuItem onSelect={() => openProvision(vm.id)}>
                              <ProvisionIcon state={vm.provision} />
                              {provisionLabel(vm.provision)}
                            </ContextMenuItem>
                          )}
                          {cattle && (
                            <ContextMenuItem onSelect={() => setRenaming(vm.id)}>
                              <Pencil />
                              Rename
                            </ContextMenuItem>
                          )}
                          <ContextMenuItem variant="destructive" onSelect={() => setDeleting(vm)}>
                            <Trash2 />
                            Delete
                          </ContextMenuItem>
                        </ContextMenuContent>
                      </ContextMenu>
                    </Reorder.Item>
                  ),
                ),
            )}
            <button
              type="button"
              aria-label="Add VM"
              onClick={() => openDialog(true)}
              className="ml-1 flex size-7 items-center justify-center rounded-md text-neutral-600 hover:bg-white/60"
            >
              <Plus className="size-4" />
            </button>
            {currentIp && (
              <span aria-label="IP" className="ml-auto px-2 text-sm text-neutral-600">
                {currentIp}
              </span>
            )}
          </Reorder.Group>
        )}
        {/* Panes keep id order: a reorder that moved an iframe in the DOM would reload it. */}
        {[...list]
          .sort((first, second) => first.id - second.id)
          .filter((vm) => visited.includes(String(vm.id)))
          .map((vm) => (
            <div key={vm.id} role="tabpanel" hidden={String(vm.id) !== current} className="flex-1">
              {vm.ip !== null && (
                <iframe key={reloadCounts[vm.id] ?? 0} src={`http://${vm.ip}:3081/workspace`} className="size-full" />
              )}
            </div>
          ))}
        {visited.includes("control") && (
          <div role="tabpanel" hidden={organizationId !== "control"} className="flex-1">
            <iframe src={`${controlState.url}/workspace`} className="size-full" />
          </div>
        )}
      </div>
      <Dialog open={adding} onOpenChange={openDialog}>
        <DialogContent aria-describedby={undefined}>
          <DialogTitle>New VM</DialogTitle>
          <form onSubmit={create} className="flex flex-col gap-3">
            <fieldset disabled={creating} className="flex flex-col gap-3">
              <label className="flex flex-col gap-1 text-sm">
                Name
                <Input name="name" autoFocus defaultValue={defaultName()} aria-invalid={error !== undefined} />
              </label>
              <div className="flex flex-col gap-1 text-sm">
                Template
                <Select value={template ?? ""} onValueChange={setTemplate}>
                  <SelectTrigger aria-label="Template" className="w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {templates.map((item) => (
                      <SelectItem key={item.name} value={item.name}>
                        {item.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div key={template} className="grid grid-cols-2 gap-3">
                <label className="flex flex-col gap-1 text-sm">
                  CPUs
                  <Input name="cpus" type="number" min={1} defaultValue={chosen?.cpus} />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  Memory (GB)
                  <Input name="memory" type="number" min={2} step={2} defaultValue={chosen && chosen.memory / 1024} />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  Disks
                  <Input name="disks" type="number" min={1} defaultValue={chosen?.disks} />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  Disk size (GB)
                  <Input name="disk_size" type="number" min={1} defaultValue={chosen?.disk_size} />
                </label>
              </div>
            </fieldset>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            {creating ? (
              <LoaderCircle aria-label="Creating" className="self-end animate-spin" />
            ) : (
              <button
                type="submit"
                disabled={template === undefined}
                className="self-end rounded-4xl bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
              >
                Create
              </button>
            )}
          </form>
        </DialogContent>
      </Dialog>
      <Dialog open={provisioning !== undefined} onOpenChange={(open) => !open && setProvisioning(undefined)}>
        <DialogContent aria-describedby={undefined} className="sm:max-w-3xl">
          <DialogTitle>
            {provisioned?.title}: {provisionLabel(provisionState)}
          </DialogTitle>
          <pre
            ref={screen}
            className="h-96 overflow-y-auto rounded-md bg-neutral-900 p-3 font-mono text-xs whitespace-pre-wrap text-neutral-100"
          >
            {output.text}
          </pre>
          <div className="flex justify-end gap-2">
            {provisionState !== "running" && provisioning !== undefined && (
              <button
                type="button"
                onClick={() => provision(provisioning)}
                className="rounded-4xl bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90"
              >
                Provision again
              </button>
            )}
            <button
              type="button"
              onClick={() => setProvisioning(undefined)}
              className="rounded-4xl bg-secondary px-4 py-2 text-sm font-medium text-secondary-foreground hover:bg-secondary/80"
            >
              Close
            </button>
          </div>
        </DialogContent>
      </Dialog>
      <Dialog open={deleting !== undefined} onOpenChange={(open) => !open && setDeleting(undefined)}>
        <DialogContent aria-describedby={undefined}>
          <DialogTitle>Delete {deleting?.title}?</DialogTitle>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setDeleting(undefined)}
              className="rounded-4xl bg-secondary px-4 py-2 text-sm font-medium text-secondary-foreground hover:bg-secondary/80"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => {
                setDeleting(undefined)
                power("delete_vm", deleting!.id)
              }}
              className="rounded-4xl bg-destructive px-4 py-2 text-sm font-medium text-white hover:bg-destructive/90"
            >
              Delete
            </button>
          </div>
        </DialogContent>
      </Dialog>
      <Dialog open={failure !== undefined} onOpenChange={(open) => !open && setFailure(undefined)}>
        <DialogContent aria-describedby={undefined}>
          <DialogTitle>Error</DialogTitle>
          <p className="text-sm break-words whitespace-pre-wrap">{failure}</p>
          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => setFailure(undefined)}
              className="rounded-4xl bg-secondary px-4 py-2 text-sm font-medium text-secondary-foreground hover:bg-secondary/80"
            >
              Close
            </button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}

createRoot(document.getElementById("root")!).render(<App />)
