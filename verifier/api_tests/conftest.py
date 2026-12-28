import os

import httpx
import pytest

BASE_URL = os.environ.get("VERIFIER_API_URL", "").rstrip("/")


@pytest.fixture(scope="session")
def api():
    if not BASE_URL:
        raise RuntimeError("VERIFIER_API_URL is required")
    with httpx.Client(base_url=BASE_URL + "/api/v1", timeout=60.0) as client:
        yield client


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL + "/api/v1"


def code_of(response):
    try:
        detail = response.json().get("detail")
        if isinstance(detail, dict):
            return detail.get("code", "")
    except Exception:
        pass
    return ""
