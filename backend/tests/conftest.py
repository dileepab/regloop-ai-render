"""Pytest fixtures: isolated DB + storage, sample inputs, TestClient."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

# Configure an isolated environment BEFORE importing the app/settings.
_TMP = Path(tempfile.mkdtemp(prefix="regloop_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'test.db'}"
os.environ["STORAGE_DIR"] = str(_TMP / "storage")
# Force deterministic demo mode for tests (env vars override any backend/.env).
os.environ["LLM_PROVIDER"] = "demo"
os.environ.pop("ANTHROPIC_API_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample-inputs"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def samples():
    return {
        "regulation": SAMPLE_DIR / "DORA_ICT_Risk_Update_2026.pdf",
        "policies": [
            SAMPLE_DIR / "ICT_Risk_Policy.pdf",
            SAMPLE_DIR / "Vendor_Risk_Policy.pdf",
            SAMPLE_DIR / "Incident_Response_Policy.pdf",
        ],
        "matrix": SAMPLE_DIR / "responsibility_matrix.csv",
    }
