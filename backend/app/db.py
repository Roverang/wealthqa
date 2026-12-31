import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DEFAULT_URL = "postgresql+psycopg://wealthqa:wealthqa@127.0.0.1:5433/wealthqa"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_URL)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_session():
    """One database transaction per request: commit on success, roll back on any error."""
    with SessionLocal() as session, session.begin():
        yield session
