import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Env tes diset sebelum app diimpor. Env var mengalahkan isi .env lokal.
os.environ["AI_SERVICE_API_KEY"] = "kunci-tes"
os.environ["GEMINI_API_KEY"] = ""
os.environ["MODEL_DIR"] = str(ROOT / "tests" / "_tidak_ada_model")  # paksa model dummy
os.environ["KODE_STATUS_VALIDASI"] = "422"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.main import app  # noqa: E402

HEADER = {"X-API-Key": "kunci-tes"}
DATA_DIR = ROOT / "data" / "raw"


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _ada_data() -> bool:
    from pipeline.load import cari_file

    try:
        cari_file(DATA_DIR, "riwayat_membership")
        return True
    except FileNotFoundError:
        return False


def perlu_data():
    return pytest.mark.skipif(not _ada_data(), reason="CSV belum disalin ke data/raw")
