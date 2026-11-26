from logging.config import fileConfig
import os

from alembic import context
from sqlalchemy import create_engine

from vm_herd.models import Base

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)

engine = create_engine(f"sqlite:///{os.environ['DATABASE_PATH']}")
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
