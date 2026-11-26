import fnmatch

from pydantic import BaseModel, ValidationError

from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Organization
from vm_herd.vm_herd_vm import VmHerdVm


class VmBlock(BaseModel):
    os_type: str
    cpus: int
    memory: int
    disks: int
    disk_size: int
    bridge_adapter: str
    efi: bool


class Template(BaseModel):
    workdir: str
    vm: VmBlock


async def templates_of(daemon: VmHerdVm, organization: Organization) -> dict[str, Template]:
    templates = {}
    for item in await daemon.list_templates():
        if not fnmatch.fnmatchcase(item["name"], organization.template):
            continue
        try:
            templates[item["name"]] = Template.model_validate(item["template"])
        except ValidationError as error:
            problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())
            raise JsonRpcError(f"template {item['name']!r}: {problems}") from error
    return templates
