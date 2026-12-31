"""One-command local start without Docker:  python scripts/dev.py   (Ctrl+C to stop)

Installs missing dependencies, starts PostgreSQL, migrates, seeds, serves API and dashboard.
"""

import os
import shutil
import subprocess
import sys
import venv

from common import BACKEND, ROOT

NPM = shutil.which("npm") or sys.exit("Node.js 20+ is required")
VENV_PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*command, **kwargs):
    subprocess.run([str(c) for c in command], check=True, **kwargs)


if not VENV_PYTHON.exists():
    venv.create(BACKEND / ".venv", with_pip=True)
    run(VENV_PYTHON, "-m", "pip", "install", "-q", "-r", BACKEND / "requirements-dev.txt")
for folder in ("tools", "frontend"):
    if not (ROOT / folder / "node_modules").exists():
        run(NPM, "--prefix", ROOT / folder, "ci")

run(sys.executable, ROOT / "scripts/pg.py", "start")
children = [
    subprocess.Popen([str(VENV_PYTHON), str(ROOT / "scripts/serve_api.py")]),
    subprocess.Popen([NPM, "run", "dev"], cwd=ROOT / "frontend"),
]
print("\nDashboard: http://localhost:5173    API docs: http://127.0.0.1:8000/docs\n")
try:
    children[0].wait()
except KeyboardInterrupt:
    pass
finally:
    for child in children:
        if os.name == "nt":  # npm and uvicorn start grandchildren; end only our own trees
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(child.pid)], capture_output=True)
        else:
            child.terminate()
    run(sys.executable, ROOT / "scripts/pg.py", "stop")
