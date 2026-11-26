from typing import Any

import httpx2


class JsonRpcError(Exception):
    def __init__(self, message: str, code: int = -32000) -> None:
        super().__init__(message)
        self.code = code


class JsonRpcClient:
    timeout: float

    def __init__(self, url: str, http: httpx2.AsyncClient) -> None:
        self.url = url
        self.http = http

    async def call(self, method: str, params: dict[str, Any]) -> Any:
        response = await self.http.post(
            f"{self.url}/api",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            timeout=self.timeout,
        )
        response.raise_for_status()
        body = response.json()
        if "error" in body:
            raise JsonRpcError(body["error"]["message"], body["error"]["code"])
        return body["result"]
