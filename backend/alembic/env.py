from sqlalchemy import create_engine

from alembic import context
from app.db import DATABASE_URL
from app.models import Base

url = context.config.get_main_option("sqlalchemy.url") or DATABASE_URL
with create_engine(url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
