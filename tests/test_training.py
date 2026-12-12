"""Tahap 4: metrik, baseline, dan simpan/muat model (cepat, tanpa TensorFlow)."""

import json
from datetime import date

import numpy as np
import pytest
import pandas as pd

from app.services.model import label_dari_skor, load_model_service
from pipeline.features import SEMUA_FITUR, build_features
from training.evaluate import hitung_metrik
from training.models import BaselineAturan, buat_model
from training.train import pilih_split, pisah_uji_resmi, simpan_model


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
    X = pd.DataFrame({"kunjungan_30h": [0, 1, 5, 5, 12]})
    y = np.array([1, 1, 0, 1, 0])
    b = BaselineAturan().fit(X, y)
    assert np.allclose(b.predict_proba(X)[:, 1], [1, 1, 0.5, 0.5, 0])
    # kelompok yang tidak ada di data latih -> proporsi keseluruhan
    assert np.allclose(b.predict_proba(pd.DataFrame({"kunjungan_30h": [25]}))[:, 1], [0.6])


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


def test_model_lama_tanpa_fitur_tren_tetap_bisa_dipakai(tmp_path):
    """Model yang dilatih sebelum fitur tren ada tetap dimuat sesuai daftar fitur di meta."""
    from sklearn.compose import ColumnTransformer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    X, y = data_sintetis()
    lama = ["kunjungan_30h", "hari_sejak_kunjungan_terakhir", "belum_pernah_kunjungan",
            "lama_member_hari", "jumlah_perpanjangan", "nama_paket"]
    pre = ColumnTransformer([("n", StandardScaler(), lama[:-1]), ("k", OneHotEncoder(), ["nama_paket"])])
    m = Pipeline([("pre", pre), ("clf", LogisticRegression())]).fit(X[lama], y)
    simpan_model("logistic_regression", m, tmp_path)
    (tmp_path / "model_meta.json").write_text(json.dumps({"version": "lama", "jenis": "sklearn", "fitur": lama}))
    svc = load_model_service(tmp_path)
    assert svc.termuat and svc.fitur == lama
    assert np.allclose(svc.skor(X.head(3).to_dict("records")), m.predict_proba(X[lama].head(3))[:, 1])


def test_meta_dengan_fitur_tak_dikenal_jatuh_ke_dummy(tmp_path):
    X, y = data_sintetis()
    simpan_model("logistic_regression", buat_model("logistic_regression").fit(X, y), tmp_path)
    (tmp_path / "model_meta.json").write_text(
        json.dumps({"version": "x", "jenis": "sklearn", "fitur": SEMUA_FITUR + ["fitur_hilang"]})
    )
    assert load_model_service(tmp_path).version == "dummy-0"


def test_isolation_forest_pembanding():
    """Anomaly detection: tidak memakai label saat fit, ambang = proporsi label 1 data latih."""
    X, y = data_sintetis()
    m = buat_model("isolation_forest").fit(X, y)
    p = m.predict_proba(X)[:, 1]
    assert ((p >= 0) & (p <= 1)).all()
    assert abs((p >= 0.5).mean() - y.mean()) < 0.05  # proporsi yang ditandai ≈ proporsi label 1
    # Isolation Forest dilatih tanpa label: label diacak -> urutan skor sama persis
    y_acak = np.random.default_rng(1).permutation(y)
    p2 = buat_model("isolation_forest").fit(X, y_acak).predict_proba(X)[:, 1]
    assert (np.argsort(p) == np.argsort(p2)).all()


def _periode_split(tmp_path, label_uji_test=None):
    """Periode kecil + file split DS (separator ;) untuk tes pisah_uji_resmi."""
    periode = pd.DataFrame({"id_riwayat": [10, 11, 12, 13, 14], "label": [0, 1, 0, 1, 0]})
    latih = pd.DataFrame({"id_riwayat": [10, 13, 14], "label_churn": [0, 1, 0]})
    uji = pd.DataFrame({"id_riwayat": [11, 12], "label_churn": label_uji_test or [1, 0]})
    latih.to_csv(tmp_path / "train.csv", sep=";", index=False)
    uji.to_csv(tmp_path / "test.csv", sep=";", index=False)
    return periode


def test_split_resmi_ds_diikuti(tmp_path):
    periode = _periode_split(tmp_path)
    idx_latih, idx_uji = pisah_uji_resmi(periode, tmp_path)
    assert list(periode.iloc[idx_uji]["id_riwayat"]) == [11, 12]
    assert list(periode.iloc[idx_latih]["id_riwayat"]) == [10, 13, 14]


def test_split_resmi_ds_tolak_label_beda(tmp_path):
    periode = _periode_split(tmp_path, label_uji_test=[0, 0])
    with pytest.raises(ValueError, match="Label"):
        pisah_uji_resmi(periode, tmp_path)


def test_split_resmi_ds_tolak_baris_hilang(tmp_path):
    periode = _periode_split(tmp_path)
    periode = pd.concat([periode, pd.DataFrame({"id_riwayat": [99], "label": [1]})], ignore_index=True)
    with pytest.raises(ValueError, match="tidak cocok"):
        pisah_uji_resmi(periode, tmp_path)


def test_tanpa_file_split_pakai_sgkf(tmp_path):
    X, y = data_sintetis()
    grup = np.arange(len(y)) // 2
    periode = pd.DataFrame({"id_riwayat": range(len(y)), "label": y})
    idx_latih, idx_uji, sumber = pilih_split(periode, X, y, grup, 42, tmp_path / "tidak-ada")
    assert "StratifiedGroupKFold" in sumber
    assert not set(grup[idx_latih]) & set(grup[idx_uji])
