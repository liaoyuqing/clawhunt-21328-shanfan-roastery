import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"


def db_file() -> Path:
    override = os.environ.get("SHANFAN_DB")
    if override:
        return Path(override)
    return DATA_DIR / "shanfan.db"
