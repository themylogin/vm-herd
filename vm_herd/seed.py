import os
import sys

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from vm_herd.models import Vm

engine = create_engine(f"sqlite:///{os.environ['DATABASE_PATH']}")
with Session(engine) as session:
    session.add_all(Vm(ip=ip, title=ip) for ip in sys.argv[1:])
    session.commit()
