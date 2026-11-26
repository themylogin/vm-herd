import { CircleCheck, LoaderCircle } from "lucide-react"
import { useState, useSyncExternalStore } from "react"
import { createRoot } from "react-dom/client"

import { ContextMenu, ContextMenuContent, ContextMenuItem, ContextMenuTrigger } from "@/components/ui/context-menu"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import "./index.css"
import { connect } from "./rpc"

type Organization = { id: number; name: string; title: string }
type Vm = { id: number; organization_id: number; ip: string; title: string; busy: boolean }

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
  const current = currentVms[organizationId] ?? firstVm(organizationId)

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
          {list
            .filter((vm) => String(vm.organization_id) === organizationId)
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
                <ContextMenu key={vm.id}>
                  <ContextMenuTrigger asChild>
                    {/* ContextMenuTrigger overwrites data-state with "closed", so data-active never matches; style aria-selected */}
                    <TabsTrigger
                      value={String(vm.id)}
                      className={`${tab} text-neutral-600 aria-selected:bg-[#f5f5f5] aria-selected:text-foreground`}
                    >
                      <Indicator busy={vm.busy} />
                      {vm.title}
                    </TabsTrigger>
                  </ContextMenuTrigger>
                  <ContextMenuContent>
                    <ContextMenuItem onSelect={() => setRenaming(vm.id)}>Rename</ContextMenuItem>
                  </ContextMenuContent>
                </ContextMenu>
              ),
            )}
        </TabsList>
        {list
          .filter((vm) => visited.includes(String(vm.id)))
          .map((vm) => (
            <TabsContent key={vm.id} value={String(vm.id)} forceMount className="data-[state=inactive]:hidden">
              <iframe src={`http://${vm.ip}:3080/workspace`} className="size-full" />
            </TabsContent>
          ))}
      </Tabs>
    </div>
  )
}

createRoot(document.getElementById("root")!).render(<App />)
