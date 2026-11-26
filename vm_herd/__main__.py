import os

import httpx2
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import uvicorn

from vm_herd.app import create_app
from vm_herd.codeg import Codeg, ConversationStatus
from vm_herd.organizations import load_config, sync_organizations

config = load_config(os.environ["CONFIG_PATH"])
with Session(create_engine(f"sqlite:///{os.environ['DATABASE_PATH']}")) as session:
    sync_organizations(session, config)

token = os.environ["CODEG_BEARER"]
http = httpx2.AsyncClient()


async def fetch_statuses(ip: str) -> list[ConversationStatus]:
    return await Codeg(ip, token, http).open_tab_statuses()


uvicorn.run(create_app(os.environ["DATABASE_PATH"], fetch_statuses), host="0.0.0.0", port=8000)
