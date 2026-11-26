import os

import httpx2
import uvicorn

from vm_herd.app import create_app
from vm_herd.codeg import Codeg, ConversationStatus

token = os.environ["CODEG_BEARER"]
http = httpx2.AsyncClient()


async def fetch_statuses(ip: str) -> list[ConversationStatus]:
    return await Codeg(ip, token, http).open_tab_statuses()


uvicorn.run(create_app(os.environ["DATABASE_PATH"], fetch_statuses), host="0.0.0.0", port=8000)
