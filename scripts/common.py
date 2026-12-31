import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
_venv = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PYTHON = str(_venv if _venv.exists() else sys.executable)
LOCAL_DB = "postgresql+psycopg://wealthqa:wealthqa@127.0.0.1:5433/"
