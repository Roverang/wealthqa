"""Run a local PostgreSQL without Docker or a system install (binaries from tools/node_modules).

python scripts/pg.py start | stop
"""

import glob
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".pgdata"
PORT = "5433"


def binary(name: str) -> str:
    folders = (
        [os.environ["PG_BIN"]]
        if os.getenv("PG_BIN")
        else glob.glob(str(ROOT / "tools/node_modules/@embedded-postgres/*/native/bin"))
    )
    for folder in folders:
        found = Path(folder) / (name + (".exe" if os.name == "nt" else ""))
        if found.exists():
            return str(found)
    sys.exit("PostgreSQL binaries not found. Run: npm --prefix tools install")


def running() -> bool:
    return (
        subprocess.run(
            [binary("pg_ctl"), "-D", str(DATA), "status"], capture_output=True
        ).returncode
        == 0
    )


def start() -> None:
    first = not (DATA / "PG_VERSION").exists()
    if first:
        password = ROOT / ".pgpassword"
        password.write_text("wealthqa")  # local-only development credential
        try:
            subprocess.run(
                [
                    binary("initdb"),
                    "-D",
                    str(DATA),
                    "-U",
                    "wealthqa",
                    "-E",
                    "UTF8",
                    "--locale=C",
                    "--auth=scram-sha-256",
                    f"--pwfile={password}",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
        finally:
            password.unlink()
    if not running():
        # DEVNULL: on Windows the server would otherwise keep the caller's pipes open.
        subprocess.run(
            [
                binary("pg_ctl"),
                "-D",
                str(DATA),
                "-l",
                str(ROOT / ".pgdata.log"),
                "-w",
                "-o",
                f"-p {PORT} -c listen_addresses=127.0.0.1",
                "start",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    create_databases()
    print(f"PostgreSQL running on 127.0.0.1:{PORT}")


def create_databases() -> None:
    code = (
        "import psycopg\n"
        "c = psycopg.connect('host=127.0.0.1 port=5433 user=wealthqa password=wealthqa "
        "dbname=postgres', autocommit=True)\n"
        "for name in ('wealthqa', 'wealthqa_test', 'wealthqa_e2e'):\n"
        "    if not c.execute('select 1 from pg_database where datname=%s', [name]).fetchone():\n"
        "        c.execute(f'create database {name}')\n"
    )
    venv = ROOT / "backend/.venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([str(venv if venv.exists() else sys.executable), "-c", code], check=True)


def stop() -> None:
    if running():
        subprocess.run([binary("pg_ctl"), "-D", str(DATA), "-m", "fast", "stop"], check=True)


if __name__ == "__main__":
    {"start": start, "stop": stop}[sys.argv[1] if len(sys.argv) > 1 else "start"]()
