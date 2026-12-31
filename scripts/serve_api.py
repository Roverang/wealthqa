"""Migrate, seed and serve the API.  --fresh wipes the data first (used by browser tests)."""

import argparse
import os
import subprocess

from common import BACKEND, LOCAL_DB, PYTHON

parser = argparse.ArgumentParser()
parser.add_argument("--database", default="wealthqa")
parser.add_argument("--port", default="8000")
parser.add_argument("--fresh", action="store_true")
args = parser.parse_args()

env = dict(os.environ)
env.setdefault("DATABASE_URL", LOCAL_DB + args.database)


def run(*command: str) -> None:
    subprocess.run([PYTHON, "-m", *command], cwd=BACKEND, env=env, check=True)


run("alembic", "upgrade", "head")
run("app.seed", *(["--reset"] if args.fresh else []))
run("uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", args.port)
