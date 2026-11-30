type Pending = { resolve: (result: unknown) => void; reject: (error: Error) => void }

export type Rpc = { call(method: string, params?: object): Promise<unknown> }

export async function connect(
  url: string,
  onNotification: (method: string, params: unknown) => void,
  onReconnect: () => void,
): Promise<Rpc> {
  const pending = new Map<number, Pending>()
  let nextId = 1
  let socket = await open()

  async function open(): Promise<WebSocket> {
    while (true) {
      const candidate = new WebSocket(url)
      const opened = await new Promise<boolean>((resolve) => {
        candidate.onopen = () => resolve(true)
        candidate.onclose = () => resolve(false)
      })
      if (opened) {
        attach(candidate)
        return candidate
      }
      await new Promise((resolve) => setTimeout(resolve, 2000))
    }
  }

  function attach(candidate: WebSocket) {
    candidate.onmessage = (event) => {
      const message = JSON.parse(event.data)
      if (!("id" in message)) {
        onNotification(message.method, message.params)
        return
      }
      const request = pending.get(message.id)!
      pending.delete(message.id)
      if ("error" in message) {
        request.reject(new Error(message.error.message))
      } else {
        request.resolve(message.result)
      }
    }
    candidate.onclose = async () => {
      for (const request of pending.values()) {
        request.reject(new Error("Connection lost"))
      }
      pending.clear()
      await new Promise((resolve) => setTimeout(resolve, 2000))
      socket = await open()
      onReconnect()
    }
  }

  return {
    call(method, params) {
      if (socket.readyState !== WebSocket.OPEN) {
        return Promise.reject(new Error("Not connected"))
      }
      const id = nextId++
      socket.send(JSON.stringify({ jsonrpc: "2.0", method, params, id }))
      return new Promise((resolve, reject) => pending.set(id, { resolve, reject }))
    },
  }
}
