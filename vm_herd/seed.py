import os
import sys

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from vm_herd.models import Organization, Vm
from vm_herd.organizations import load_config, sync_organizations

engine = create_engine(f"sqlite:///{os.environ['DATABASE_PATH']}")
with Session(engine) as session:
    sync_organizations(session, load_config(os.environ["CONFIG_PATH"]))
    for pair in sys.argv[1:]:
        name, ip = pair.split("=")
        organization = session.scalars(select(Organization).where(Organization.name == name)).one()
        order = session.scalar(
            select(func.coalesce(func.max(Vm.order) + 1, 0)).where(Vm.organization_id == organization.id)
        )
        session.add(
            Vm(
                organization_id=organization.id,
                name=ip,
                ip=ip,
                title=ip,
                template="",
                order=order,
                workdir="/root/work",
                provision_output="",
            )
        )
    session.commit()
