import { CircleCheck, HardDrive, LoaderCircle, Plus } from "lucide-react"
import { FormEvent, useState, useSyncExternalStore } from "react"
import { createRoot } from "react-dom/client"

import { ContextMenu, ContextMenuContent, ContextMenuItem, ContextMenuTrigger } from "@/components/ui/context-menu"
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import "./index.css"
import { randomName } from "./names"
import { connect } from "./rpc"

type Organization = { id: number; name: string; title: string; type: "cattle" | "pet" }
type Vm = {
  id: number
  organization_id: number
  name: string
  ip: string | null
  title: string
  busy: boolean
  mounted: boolean
}

let vms: Vm[] = []
const subscribers = new Set<() => void>()

function setVms(next: Vm[]) {
  vms = next
  subscribers.forEach((notify) => notify())
}

function subscribe(notify: () => void) {
  subscribers.add(notify)
  return () => subscribers.delete(notify)
}

const url = new URL("/rpc", location.href)
url.protocol = url.protocol.replace("http", "ws")
const rpc = await connect(url.href, (method, params) => {
  if (method === "vm_updated") {
    const updated = params as Vm
    setVms(vms.map((vm) => (vm.id === updated.id ? updated : vm)))
  }
  if (method === "vm_created") {
    setVms([...vms, params as Vm])
  }
})
const organizations = (await rpc.call("list_organizations")) as Organization[]
setVms((await rpc.call("list_vms")) as Vm[])

const tab =
  "h-full flex-none rounded-t-lg rounded-b-none px-3 focus-visible:border-transparent focus-visible:ring-0 focus-visible:outline-none"

function Indicator({ busy }: { busy: boolean }) {
  if (busy) {
    return <LoaderCircle aria-label="Busy" className="animate-spin" />
  }
  return <CircleCheck aria-label="Idle" className="text-green-600" />
}

function firstVm(organizationId: string) {
  return String(vms.find((vm) => String(vm.organization_id) === organizationId)?.id)
}

function App() {
  const list = useSyncExternalStore(subscribe, () => vms)
  const [organizationId, setOrganizationId] = useState(String(organizations[0]?.id))
  const [currentVms, setCurrentVms] = useState<Record<string, string>>({})
  const [visited, setVisited] = useState([firstVm(organizationId)])
  const [renaming, setRenaming] = useState<number>()
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState<string>()
  const current = currentVms[organizationId] ?? firstVm(organizationId)
  const cattle = organizations.find((organization) => String(organization.id) === organizationId)?.type === "cattle"
  const ownVms = list.filter((vm) => String(vm.organization_id) === organizationId)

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
  }

  function defaultName() {
    if (cattle) {
      return randomName(new Set(ownVms.map((vm) => vm.name)))
    }
    return ""
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = new FormData(event.currentTarget).get("name") as string
    try {
      const vm = (await rpc.call("create_vm", { organization_id: Number(organizationId), name })) as Vm
      setAdding(false)
      selectVm(String(vm.id))
    } catch (failure) {
      setError((failure as Error).message)
    }
  }

  function mount(id: number) {
    rpc.call("mount_vm", { id }).catch((failure: Error) => alert(failure.message))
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
              <Indicator busy={list.some((vm) => vm.organization_id === organization.id && vm.busy)} />
              {organization.title}
            </TabsTrigger>
          ))}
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
                    <Indicator busy={vm.busy} />
                    {vm.mounted && <HardDrive aria-label="Mounted" />}
                    {vm.title}
                  </TabsTrigger>
                </ContextMenuTrigger>
                <ContextMenuContent>
                  <ContextMenuItem onSelect={() => setRenaming(vm.id)}>Rename</ContextMenuItem>
                  {cattle && <ContextMenuItem onSelect={() => mount(vm.id)}>Mount</ContextMenuItem>}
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
            <label className="flex flex-col gap-1 text-sm">
              Name
              <Input name="name" autoFocus defaultValue={defaultName()} aria-invalid={error !== undefined} />
            </label>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <button
              type="submit"
              className="self-end rounded-4xl bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90"
            >
              Create
            </button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}

createRoot(document.getElementById("root")!).render(<App />)
