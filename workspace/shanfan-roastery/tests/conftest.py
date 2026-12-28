import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "api"
sys.path.insert(0, str(API_DIR))


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    db = tmp_path_factory.mktemp("legacy") / "legacy.db"
    env = dict(os.environ)
    env["SHANFAN_DB"] = str(db)
    env["PYTHONPATH"] = str(API_DIR)
    env.pop("SHANFAN_FAULT", None)
    seed = subprocess.run([sys.executable, "-m", "app.seed", "--reset", "--bulk-ledger", "20"], cwd=str(API_DIR), env=env, capture_output=True, text=True)
    assert seed.returncode == 0, seed.stderr
    os.environ["SHANFAN_DB"] = str(db)
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def error_code(response) -> str:
    body = response.json()
    detail = body.get("detail")
    if isinstance(detail, dict):
        return detail.get("code", "")
    return ""
