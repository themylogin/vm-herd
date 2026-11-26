import { CircleCheck, LoaderCircle } from "lucide-react"
import { useState, useSyncExternalStore } from "react"
import { createRoot } from "react-dom/client"

import { ContextMenu, ContextMenuContent, ContextMenuItem, ContextMenuTrigger } from "@/components/ui/context-menu"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import "./index.css"
import { connect } from "./rpc"

type Vm = { id: number; ip: string; title: string; busy: boolean }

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
setVms((await rpc.call("list_vms")) as Vm[])

function App() {
  const list = useSyncExternalStore(subscribe, () => vms)
  const [current, setCurrent] = useState(String(list[0]?.id))
  const [visited, setVisited] = useState([current])
  const [renaming, setRenaming] = useState<number>()

  function select(value: string) {
    setCurrent(value)
    setVisited((ids) => [...new Set([...ids, value])])
  }

  function rename(id: number, title: string) {
    setRenaming(undefined)
    rpc.call("rename_vm", { id, title })
  }

  return (
    <Tabs value={current} onValueChange={select} className="h-screen gap-0">
      <TabsList className="w-full justify-start rounded-none bg-[#d3e3fd] px-2 pb-0">
        {list.map((vm) =>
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
                  className="h-full flex-none rounded-t-lg rounded-b-none px-3 text-neutral-600 aria-selected:bg-[#f5f5f5] aria-selected:text-foreground focus-visible:border-transparent focus-visible:ring-0 focus-visible:outline-none"
                >
                  {vm.busy ? (
                    <LoaderCircle aria-label="Busy" className="animate-spin" />
                  ) : (
                    <CircleCheck aria-label="Idle" className="text-green-600" />
                  )}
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
  )
}

createRoot(document.getElementById("root")!).render(<App />)
