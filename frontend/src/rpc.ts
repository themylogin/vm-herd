type Pending = { resolve: (result: unknown) => void; reject: (error: Error) => void }

export type Rpc = { call(method: string, params?: object): Promise<unknown> }

export async function connect(url: string, onNotification: (method: string, params: unknown) => void): Promise<Rpc> {
  const socket = new WebSocket(url)
  const pending = new Map<number, Pending>()
  let nextId = 1

  socket.onmessage = (event) => {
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

  await new Promise((resolve, reject) => {
    socket.onopen = resolve
    socket.onerror = reject
  })

  return {
    call(method, params) {
      const id = nextId++
      socket.send(JSON.stringify({ jsonrpc: "2.0", method, params, id }))
      return new Promise((resolve, reject) => pending.set(id, { resolve, reject }))
    },
  }
}
