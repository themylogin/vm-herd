import { CircleCheck, CircleX, HardDrive, LoaderCircle, Plus, Power, RefreshCw } from "lucide-react"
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import "./index.css"
import { randomName } from "./names"
import { connect } from "./rpc"

type Organization = { id: number; name: string; title: string; type: "cattle" | "pet"; template: string }
type Provision = "running" | "failed" | "done"
type Vm = {
  id: number
  organization_id: number
  name: string
  ip: string | null
  title: string
  busy: boolean
  mounted: boolean
  running: boolean
  ip_pending: boolean
  provision: Provision | null
}
type Template = { name: string; cpus: number; memory: number; disks: number; disk_size: number }
type Terminal = { id: number | null; text: string }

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

const vms = store<Vm[]>([])
const terminal = store<Terminal>({ id: null, text: "" })

const url = new URL("/rpc", location.href)
url.protocol = url.protocol.replace("http", "ws")
const rpc = await connect(url.href, (method, params) => {
  if (method === "vm_updated") {
    const updated = params as Vm
    vms.set(vms.get().map((vm) => (vm.id === updated.id ? updated : vm)))
  }
  if (method === "vm_created") {
    vms.set([...vms.get(), params as Vm])
  }
  if (method === "provision_output") {
    const output = params as { id: number; text: string }
    const current = terminal.get()
    if (output.id === current.id) {
      terminal.set({ id: current.id, text: current.text + output.text })
    }
  }
})
const organizations = (await rpc.call("list_organizations")) as Organization[]
vms.set((await rpc.call("list_vms")) as Vm[])

const tab =
  "h-full flex-none rounded-t-lg rounded-b-none px-3 focus-visible:border-transparent focus-visible:ring-0 focus-visible:outline-none"

function Indicator({ busy, running, pending }: { busy: boolean; running: boolean; pending: boolean }) {
  if (pending) {
    return <LoaderCircle aria-label="Pending" className="animate-spin text-red-600" />
  }
  if (!running) {
    return <Power aria-label="Stopped" className="text-neutral-400" />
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
  const [organizationId, setOrganizationId] = useState(String(organizations[0]?.id))
  const [currentVms, setCurrentVms] = useState<Record<string, string>>({})
  const [visited, setVisited] = useState([firstVm(organizationId)])
  const [renaming, setRenaming] = useState<number>()
  const [adding, setAdding] = useState(false)
  const [creating, setCreating] = useState(false)
  const [pending, setPending] = useState<number[]>([])
  const [templates, setTemplates] = useState<Template[]>([])
  const [template, setTemplate] = useState<string>()
  const [error, setError] = useState<string>()
  const [provisioning, setProvisioning] = useState<number>()
  const screen = useRef<HTMLPreElement>(null)
  const current = currentVms[organizationId] ?? firstVm(organizationId)
  const organization = organizations.find((organization) => String(organization.id) === organizationId)
  const cattle = organization?.type === "cattle"
  const chosen = templates.find((item) => item.name === template)
  const ownVms = list.filter((vm) => String(vm.organization_id) === organizationId)
  const provisioned = list.find((vm) => vm.id === provisioning)
  const provisionState = provisioned?.provision ?? null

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
    setOrganizationId(value)
    visit(currentVms[value] ?? firstVm(value))
  }

  function selectVm(value: string) {
    setCurrentVms((ids) => ({ ...ids, [organizationId]: value }))
    visit(value)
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
    rpc.call(method, params).catch((failure: Error) => alert(failure.message))
  }

  async function power(method: string, id: number) {
    setPending((ids) => [...ids, id])
    try {
      await rpc.call(method, { id })
    } catch (failure) {
      alert((failure as Error).message)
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
      <Tabs value={organizationId} onValueChange={selectOrganization} className="gap-0">
        <TabsList className="w-full justify-start rounded-none bg-[#3c6da5] px-2 pb-0">
          {organizations.map((organization) => (
            <TabsTrigger
              key={organization.id}
              value={String(organization.id)}
              className={`${tab} text-white/80 hover:text-white aria-selected:bg-[#d3e3fd] aria-selected:text-foreground`}
            >
              <Indicator
                busy={list.some((vm) => vm.organization_id === organization.id && vm.busy)}
                running
                pending={false}
              />
              {organization.title}
            </TabsTrigger>
          ))}
          <button
            type="button"
            aria-label="Refresh"
            onClick={() => act("refresh_vms")}
            className="-mt-[3px] ml-auto flex w-7 items-center justify-center self-stretch rounded-md text-white/80 hover:text-white"
          >
            <RefreshCw className="size-4" />
          </button>
        </TabsList>
      </Tabs>
      <Tabs value={current} onValueChange={selectVm} className="min-h-0 flex-1 gap-0">
        <TabsList className="w-full justify-start rounded-none bg-[#d3e3fd] px-2 pb-0">
          {ownVms.map((vm) =>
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
              <ContextMenu key={vm.id}>
                <ContextMenuTrigger asChild>
                  {/* ContextMenuTrigger overwrites data-state with "closed", so data-active never matches; style aria-selected */}
                  <TabsTrigger
                    value={String(vm.id)}
                    className={`${tab} text-neutral-600 hover:bg-[#a8c7fa] data-[state=open]:bg-[#a8c7fa] aria-selected:bg-[#f5f5f5] aria-selected:hover:bg-[#a8c7fa] aria-selected:text-foreground`}
                  >
                    <Indicator busy={vm.busy} running={vm.running} pending={pending.includes(vm.id)} />
                    {vm.mounted && <HardDrive aria-label="Mounted" />}
                    {vm.title}
                  </TabsTrigger>
                </ContextMenuTrigger>
                <ContextMenuContent>
                  <ContextMenuLabel className="flex items-center gap-2">
                    {vm.ip_pending && <LoaderCircle aria-label="Resolving" className="size-4 animate-spin" />}
                    {vm.ip ?? (vm.ip_pending ? "Waiting for IP" : "Unknown IP")}
                  </ContextMenuLabel>
                  {vm.provision !== null && (
                    <ContextMenuItem onSelect={() => openProvision(vm.id)}>
                      <ProvisionIcon state={vm.provision} />
                      {provisionLabel(vm.provision)}
                    </ContextMenuItem>
                  )}
                  <ContextMenuItem onSelect={() => setRenaming(vm.id)}>Rename</ContextMenuItem>
                  {cattle && <ContextMenuItem onSelect={() => act("mount_vm", { id: vm.id })}>Mount</ContextMenuItem>}
                  {vm.running ? (
                    <ContextMenuItem onSelect={() => power("stop_vm", vm.id)}>Stop</ContextMenuItem>
                  ) : (
                    <ContextMenuItem onSelect={() => power("start_vm", vm.id)}>Start</ContextMenuItem>
                  )}
                </ContextMenuContent>
              </ContextMenu>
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
        </TabsList>
        {list
          .filter((vm) => visited.includes(String(vm.id)))
          .map((vm) => (
            <TabsContent key={vm.id} value={String(vm.id)} forceMount className="data-[state=inactive]:hidden">
              {vm.ip !== null && <iframe src={`http://${vm.ip}:3080/workspace`} className="size-full" />}
            </TabsContent>
          ))}
      </Tabs>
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
    </div>
  )
}

createRoot(document.getElementById("root")!).render(<App />)
