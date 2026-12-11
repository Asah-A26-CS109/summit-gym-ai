"""Memuat model terlatih beserta metadata; fallback ke model dummy bila belum ada.

Artefak (dibuat oleh `python -m training.train`):
- models/model_meta.json  : versi, jenis ("sklearn"/"keras"), fitur, ambang label, metrik
- models/model.pkl        : sklearn Pipeline lengkap (jenis sklearn)
- models/preprocessor.pkl + models/model.keras (jenis keras)
"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from pipeline.features import SEMUA_FITUR

logger = logging.getLogger(__name__)

AMBANG_DEFAULT = {"sedang": 0.4, "tinggi": 0.7}


def label_dari_skor(skor: float, ambang: dict) -> str:
    if skor >= ambang["tinggi"]:
        return "Tinggi"
    if skor >= ambang["sedang"]:
        return "Sedang"
    return "Rendah"


class DummyModel:
    """Skor deterministik sederhana, hanya agar format respons final bisa dicoba."""

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        skor = (
            0.5
            + 0.15 * (X["jumlah_perpanjangan"] == 0)
            - 0.02 * X["kunjungan_30h"]
            + 0.01 * X["hari_sejak_kunjungan_terakhir"]
        ).clip(0.01, 0.99)
        skor = skor.to_numpy(dtype=float)
        return np.column_stack([1 - skor, skor])


@dataclass
class ModelService:
    model: object
    version: str
    ambang: dict = field(default_factory=lambda: dict(AMBANG_DEFAULT))
    termuat: bool = False
    preprocessor: object | None = None
    fitur: list[str] = field(default_factory=lambda: list(SEMUA_FITUR))

    def skor(self, fitur: list[dict]) -> list[float]:
        # Pakai daftar fitur saat model dilatih (model_meta.json), supaya model lama
        # tetap jalan walau pipeline sudah menambah fitur baru.
        X = pd.DataFrame(fitur)[self.fitur]
        if self.preprocessor is not None:  # model keras
            Xt = self.preprocessor.transform(X)
            proba = np.asarray(self.model.predict(Xt, verbose=0)).reshape(-1)
        else:
            proba = self.model.predict_proba(X)[:, 1]
        return [float(np.clip(p, 0.0, 1.0)) for p in proba]

    def label(self, skor: float) -> str:
        return label_dari_skor(skor, self.ambang)


def load_model_service(model_dir: Path) -> ModelService:
    meta_path = Path(model_dir) / "model_meta.json"
    if not meta_path.exists():
        logger.warning("model_meta.json tidak ditemukan di %s, memakai model dummy", model_dir)
        return ModelService(model=DummyModel(), version="dummy-0")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    ambang = meta.get("ambang", AMBANG_DEFAULT)
    kolom = list(meta.get("fitur", SEMUA_FITUR))
    kurang = [k for k in kolom if k not in SEMUA_FITUR]
    if kurang:
        logger.error("Model butuh fitur yang tidak dihitung pipeline: %s, memakai model dummy", kurang)
        return ModelService(model=DummyModel(), version="dummy-0")
    try:
        if meta["jenis"] == "keras":
            import tensorflow as tf  # impor lambat: hanya jika model terpilih NN

            model = tf.keras.models.load_model(Path(model_dir) / "model.keras")
            pre = joblib.load(Path(model_dir) / "preprocessor.pkl")
            return ModelService(model, meta["version"], ambang, True, pre, kolom)
        model = joblib.load(Path(model_dir) / "model.pkl")
        return ModelService(model, meta["version"], ambang, True, fitur=kolom)
    except Exception:
        logger.exception("Gagal memuat model, memakai model dummy")
        return ModelService(model=DummyModel(), version="dummy-0")
