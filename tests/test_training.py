"""Tahap 4: metrik, baseline, dan simpan/muat model (cepat, tanpa TensorFlow)."""

import json
from datetime import date

import numpy as np
import pandas as pd

from app.services.model import label_dari_skor, load_model_service
from pipeline.features import SEMUA_FITUR, build_features
from training.evaluate import hitung_metrik
from training.models import BaselineAturan, buat_model
from training.train import simpan_model


def data_sintetis(n=200, seed=0):
    rng = np.random.default_rng(seed)
    baris, y = [], []
    for i in range(n):
        perp = int(rng.integers(0, 3))
        kunj = [date(2026, 1, int(d)) for d in rng.choice(range(1, 24), size=int(rng.integers(0, 15)), replace=False)]
        baris.append(build_features(date(2026, 1, 24), date(2025, 12, 1), rng.choice(["Gym", "Gym+Treadmill"]), perp, kunj))
        y.append(int(len(kunj) < 6 or perp > 1))
    return pd.DataFrame(baris)[SEMUA_FITUR], np.array(y)


def test_metrik_sempurna_dan_acak():
    y = np.array([0, 0, 1, 1])
    m = hitung_metrik(y, np.array([0.1, 0.2, 0.8, 0.9]))
    assert m["f1_1"] == 1.0 and m["roc_auc"] == 1.0
    m0 = hitung_metrik(y, np.array([0.6, 0.6, 0.6, 0.6]))
    assert m0["recall_1"] == 1.0 and m0["roc_auc"] == 0.5


def test_baseline_aturan():
    X = pd.DataFrame({"jumlah_perpanjangan": [0, 0, 0, 1, 2]})
    y = np.array([1, 0, 0, 1, 1])
    b = BaselineAturan().fit(X, y)
    p = b.predict_proba(X)[:, 1]
    assert np.allclose(p, [1 / 3, 1 / 3, 1 / 3, 1, 1])


def test_simpan_dan_muat_model(tmp_path):
    X, y = data_sintetis()
    m = buat_model("logistic_regression").fit(X, y)
    jenis = simpan_model("logistic_regression", m, tmp_path)
    (tmp_path / "model_meta.json").write_text(
        json.dumps({"version": "lr-tes", "jenis": jenis, "ambang": {"sedang": 0.4, "tinggi": 0.7}})
    )
    svc = load_model_service(tmp_path)
    assert svc.termuat and svc.version == "lr-tes"
    skor = svc.skor(X.head(5).to_dict("records"))
    assert np.allclose(skor, m.predict_proba(X.head(5))[:, 1])


def test_label_dari_skor():
    ambang = {"sedang": 0.4, "tinggi": 0.7}
    assert [label_dari_skor(s, ambang) for s in [0.1, 0.4, 0.69, 0.7, 1.0]] == [
        "Rendah", "Sedang", "Sedang", "Tinggi", "Tinggi"
    ]
