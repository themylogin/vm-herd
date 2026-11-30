import os

import httpx2
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import uvicorn

from vm_herd.app import create_app
from vm_herd.codeg import Codeg, ConversationStatus
from vm_herd.context import AnsibleConfig
from vm_herd.organizations import LiveConfig, load_config, sync_organizations
from vm_herd.vm_herd_fs import VmHerdFs
from vm_herd.vm_herd_vm import VmHerdVm

data_dir = os.environ["DATA_DIR"]
if not data_dir.startswith("/"):
    raise SystemExit(f"DATA_DIR must be an absolute path, got {data_dir!r}")

config = load_config(os.environ["CONFIG_PATH"])
with Session(create_engine(f"sqlite:///{os.environ['DATABASE_PATH']}")) as session:
    sync_organizations(session, config)

token = os.environ["CODEG_BEARER"]
http = httpx2.AsyncClient()


async def fetch_statuses(ip: str) -> list[ConversationStatus]:
    return await Codeg(ip, token, http).open_tab_statuses()


app = create_app(
    os.environ["DATABASE_PATH"],
    data_dir,
    os.environ["WORKDIR_PATH"],
    VmHerdFs(os.environ["VM_HERD_FS_URL"], http, int(os.environ["UID"]), int(os.environ["GID"])),
    VmHerdVm(os.environ["VM_HERD_VM_URL"], http),
    fetch_statuses,
    AnsibleConfig(
        os.environ["PLAYBOOK_PATH"],
        os.environ["SSH_KEY_PATH"],
        os.environ["SSH_PUB_KEY_PATH"],
        os.environ["HOST_IP"],
        os.environ["CLAUDE_DIR"],
        os.environ["CONTROL_CODEG_SSH_PUB_KEY_PATH"],
    ),
    lambda ip: Codeg(ip, token, http),
    os.environ["MCP_BEARER"],
    os.environ["CONTROL_CODEG_URL"],
    LiveConfig(os.environ["CONFIG_PATH"]),
    os.environ["KNOWN_HOSTS_PATH"],
)
uvicorn.run(app, host="0.0.0.0", port=8000)
