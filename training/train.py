"""Satu perintah untuk melatih, mengevaluasi, dan menyimpan model.

    python -m training.train                 # semua model, termasuk NN
    python -m training.train --tanpa-nn      # lebih cepat, tanpa TensorFlow

Urutan kerja:
1. Muat data -> cek kualitas -> bentuk label dan fitur (cutoff H-7).
2. Pakai split resmi tim DS (data/split/train.csv dan test.csv, per member) bila tersedia;
   jika tidak ada, sisihkan 20% data uji per grup member (stratified). Semua SEBELUM fit apa pun.
3. Tuning grid kecil + 5-fold StratifiedGroupKFold di data latih saja.
4. Tes sanitas label diacak dan ablation fitur artefak.
5. Pilih model dari metrik utama CV; data uji dievaluasi sekali di akhir.
6. Simpan model + model_meta.json + reports/comparison.{csv,md}.
"""

import argparse
import hashlib
import json
import logging
import random
import warnings
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.pipeline import Pipeline

from app.services.model import AMBANG_DEFAULT, label_dari_skor
from pipeline.checks import cek_data
from pipeline.features import FITUR_NUMERIK, FITUR_TREN, SEMUA_FITUR
from pipeline.label import build_dataset, tanggal_akhir_data
from pipeline.load import load_tables
from training.evaluate import (
    SCORING_SKLEARN,
    evaluasi_cv,
    hitung_metrik,
    ke_markdown,
    tabel_cv,
    tabel_uji,
)
from training.models import GRID_TUNING, SEED, buat_model

logger = logging.getLogger("training")

FITUR_ARTEFAK = ["jumlah_perpanjangan", "lama_member_hari"]
BASELINE = ["baseline_mayoritas", "baseline_aturan"]
# Pembanding pendekatan lain (anomaly detection); dievaluasi tetapi tidak ikut dipilih.
PEMBANDING = ["isolation_forest"]


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)


def hash_data(data_dir: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(Path(data_dir).glob("*.csv")):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def pisah_uji(X, y, grup, seed):
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    idx_latih, idx_uji = next(sgkf.split(X, y, grup))
    return idx_latih, idx_uji


def pisah_uji_resmi(periode: pd.DataFrame, split_dir: Path) -> tuple[np.ndarray, np.ndarray]:
    """Bagi latih/uji mengikuti file split resmi tim DS (dicocokkan lewat id_riwayat).

    Gagal keras bila isi file tidak sama dengan periode berlabel di sini (jumlah baris atau label
    berbeda), supaya model tidak diam-diam dievaluasi pada split yang lain.
    """
    def baca(nama: str) -> pd.DataFrame:
        return pd.read_csv(split_dir / nama, sep=";", usecols=["id_riwayat", "label_churn"])

    resmi = pd.concat(
        [baca("train.csv").assign(uji=False), baca("test.csv").assign(uji=True)], ignore_index=True
    )
    if resmi["id_riwayat"].duplicated().any():
        raise ValueError("id_riwayat ganda di file split DS")

    gabung = periode[["id_riwayat", "label"]].merge(resmi, on="id_riwayat", how="outer", indicator=True)
    if (gabung["_merge"] != "both").any():
        n_kiri = int((gabung["_merge"] == "left_only").sum())
        n_kanan = int((gabung["_merge"] == "right_only").sum())
        raise ValueError(
            f"Split DS tidak cocok dengan periode berlabel: {n_kiri} hanya di pipeline, "
            f"{n_kanan} hanya di file split"
        )
    beda = int((gabung["label"] != gabung["label_churn"]).sum())
    if beda:
        raise ValueError(f"Label di file split DS berbeda dengan label pipeline pada {beda} periode")

    ke_uji = periode["id_riwayat"].map(dict(zip(resmi["id_riwayat"], resmi["uji"]))).to_numpy(dtype=bool)
    return np.flatnonzero(~ke_uji), np.flatnonzero(ke_uji)


def pilih_split(periode, X, y, grup, seed, split_dir: Path | None) -> tuple[np.ndarray, np.ndarray, str]:
    """Split resmi DS bila filenya ada; jika tidak, StratifiedGroupKFold sendiri."""
    if split_dir is not None and (split_dir / "train.csv").exists() and (split_dir / "test.csv").exists():
        idx_latih, idx_uji = pisah_uji_resmi(periode, split_dir)
        return idx_latih, idx_uji, f"split resmi DS ({split_dir.as_posix()})"
    logger.warning("File split DS tidak ditemukan di %s; memakai StratifiedGroupKFold sendiri", split_dir)
    idx_latih, idx_uji = pisah_uji(X, y, grup, seed)
    return idx_latih, idx_uji, f"StratifiedGroupKFold 5-fold sendiri (seed {seed})"


def tuning(nama, model, X, y, grup, cv, scoring):
    grid = GRID_TUNING.get(nama)
    if not grid:
        return model, {}
    gs = GridSearchCV(model, grid, scoring=scoring, cv=cv, n_jobs=1, refit=False)
    gs.fit(X, y, groups=grup)
    logger.info("Tuning %s: %s (skor %.3f)", nama, gs.best_params_, gs.best_score_)
    return clone(model).set_params(**gs.best_params_), gs.best_params_


def simpan_model(nama, model, out_dir: Path) -> str:
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in ["model.pkl", "model.keras", "preprocessor.pkl"]:
        (out_dir / f).unlink(missing_ok=True)
    if nama == "neural_network":
        joblib.dump(model.named_steps["pre"], out_dir / "preprocessor.pkl")
        model.named_steps["clf"].model_.save(out_dir / "model.keras")
        return "keras"
    if nama == "logistic_regression_smote":
        # SMOTE hanya dipakai saat fit; serving cukup preprocessor + classifier (tanpa imblearn).
        model = Pipeline([("pre", model.named_steps["pre"]), ("clf", model.named_steps["clf"])])
    joblib.dump(model, out_dir / "model.pkl")
    return "sklearn"


def jalankan(data_dir: Path, model_dir: Path, report_dir: Path, pakai_nn: bool,
             metrik_utama: str, seed: int, split_dir: Path | None = None) -> dict:
    set_seed(seed)
    t = load_tables(data_dir)
    cek_data(t)
    akhir = tanggal_akhir_data(t)
    periode, X, y, grup = build_dataset(t, akhir)
    X = X[SEMUA_FITUR]
    logger.info("Periode berlabel: %d, proporsi label 1: %.3f", len(y), y.mean())

    idx_latih, idx_uji, sumber_split = pilih_split(periode, X, y, grup, seed, split_dir)
    logger.info("Pembagian latih/uji: %s (latih %d, uji %d)", sumber_split, len(idx_latih), len(idx_uji))
    X_latih, y_latih, g_latih = X.iloc[idx_latih], y[idx_latih], grup[idx_latih]
    X_uji, y_uji = X.iloc[idx_uji], y[idx_uji]
    assert not set(g_latih) & set(grup[idx_uji]), "member bocor antara latih dan uji"

    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    scoring = SCORING_SKLEARN[metrik_utama]

    nama_model = BASELINE + ["logistic_regression", "logistic_regression_smote", "random_forest"]
    if pakai_nn:
        nama_model.append("neural_network")
    nama_model += PEMBANDING

    # 1) Tuning + CV utama (hanya data latih)
    model_final, param_terbaik, hasil_cv = {}, {}, {}
    for nama in nama_model:
        m, param = tuning(nama, buat_model(nama), X_latih, y_latih, g_latih, cv, scoring)
        model_final[nama], param_terbaik[nama] = m, param
        logger.info("CV %s ...", nama)
        hasil_cv[nama] = evaluasi_cv(m, X_latih, y_latih, g_latih, cv)

    # 2) Tes sanitas: label diacak
    rng = np.random.default_rng(seed)
    y_acak = rng.permutation(y_latih)
    hasil_acak = {}
    for nama in nama_model:
        if nama in BASELINE:
            continue
        logger.info("Label acak %s ...", nama)
        hasil_acak[nama] = evaluasi_cv(model_final[nama], X_latih, y_acak, g_latih, cv)

    # 3) Ablation: tanpa fitur artefak
    fitur_ablation = [f for f in FITUR_NUMERIK if f not in FITUR_ARTEFAK]
    hasil_ablation = {}
    for nama in nama_model:
        if nama in BASELINE:
            continue
        logger.info("Ablation %s ...", nama)
        m = buat_model(nama, fitur_numerik=fitur_ablation).set_params(**param_terbaik[nama])
        hasil_ablation[nama] = evaluasi_cv(m, X_latih, y_latih, g_latih, cv)

    # 3a) Ablation: tanpa fitur tren -> seberapa besar sumbangan fitur tren
    fitur_tanpa_tren = [f for f in FITUR_NUMERIK if f not in FITUR_TREN]
    hasil_tanpa_tren = {}
    for nama in nama_model:
        if nama in BASELINE:
            continue
        logger.info("Tanpa tren %s ...", nama)
        m = buat_model(nama, fitur_numerik=fitur_tanpa_tren).set_params(**param_terbaik[nama])
        hasil_tanpa_tren[nama] = evaluasi_cv(m, X_latih, y_latih, g_latih, cv)

    # 3b) Pengaruh penanganan ketidakseimbangan kelas dan tuning (CV, data latih)
    varian = {
        "lr_tanpa_penanganan (C=1)": buat_model("logistic_regression", clf__class_weight=None),
        "lr_class_weight (C=1)": buat_model("logistic_regression"),
        "lr_smote (C=1)": buat_model("logistic_regression_smote"),
        "lr_class_weight + tuning": model_final["logistic_regression"],
        "rf_tanpa_penanganan (default)": buat_model("random_forest", clf__class_weight=None),
        "rf_class_weight (default)": buat_model("random_forest"),
        "rf_class_weight + tuning": model_final["random_forest"],
    }
    hasil_imbalance = {}
    for nama, m in varian.items():
        logger.info("Imbalance/tuning %s ...", nama)
        hasil_imbalance[nama] = evaluasi_cv(m, X_latih, y_latih, g_latih, cv)

    # 3c) Hanya periode pertama (jumlah_perpanjangan == 0), semua fitur.
    # Di data dummy, periode ke-2 selalu berlabel 1 dan jendela 30 hari periode pertama
    # mencakup hari sebelum daftar, sehingga kunjungan_30h ikut menjadi proksi "periode ke berapa".
    # Subset ini menguji apakah ada sinyal PERILAKU yang tersisa.
    pertama = (X_latih["jumlah_perpanjangan"] == 0).to_numpy()
    hasil_pertama = {}
    for nama in nama_model:
        logger.info("Periode pertama %s ...", nama)
        hasil_pertama[nama] = evaluasi_cv(
            model_final[nama], X_latih[pertama], y_latih[pertama], g_latih[pertama], cv
        )

    # 4) Pemilihan model dari CV (bukan data uji)
    kandidat = [n for n in nama_model if n not in BASELINE + PEMBANDING]
    terpilih = max(kandidat, key=lambda n: hasil_cv[n][f"{metrik_utama}_mean"])
    logger.info("Model terpilih (CV %s): %s", metrik_utama, terpilih)

    # 5) Evaluasi data uji sekali di akhir
    hasil_uji, model_latih = {}, {}
    for nama in nama_model:
        m = clone(model_final[nama]).fit(X_latih, y_latih)
        model_latih[nama] = m
        hasil_uji[nama] = hitung_metrik(y_uji, m.predict_proba(X_uji)[:, 1])

    # 6) Simpan model terpilih + metadata
    jenis = simpan_model(terpilih, model_latih[terpilih], model_dir)
    skor_uji = model_latih[terpilih].predict_proba(X_uji)[:, 1]
    sebaran_label = pd.Series([label_dari_skor(s, AMBANG_DEFAULT) for s in skor_uji]).value_counts()
    meta = {
        "version": f"{terpilih}-{datetime.now():%Y%m%d}",
        "jenis": jenis,
        "model": terpilih,
        "parameter": {k: (list(v) if isinstance(v, tuple) else v) for k, v in param_terbaik[terpilih].items()},
        "fitur": SEMUA_FITUR,
        "ambang": AMBANG_DEFAULT,
        "metrik_utama": metrik_utama,
        "metrik_cv": hasil_cv[terpilih],
        "metrik_uji": hasil_uji[terpilih],
        "sebaran_label_uji": sebaran_label.to_dict(),
        "n_latih": int(len(y_latih)),
        "n_uji": int(len(y_uji)),
        "proporsi_label_1": float(y.mean()),
        "akhir_data": akhir.date().isoformat(),
        "hash_data": hash_data(data_dir),
        "split": sumber_split,
        "tanggal_latih": datetime.now().isoformat(timespec="seconds"),
        "seed": seed,
        "catatan": "Dilatih pada data dummy; metrik bukan klaim performa pada data asli.",
    }
    (model_dir / "model_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    # 7) Laporan
    tulis_laporan(report_dir, meta, hasil_cv, hasil_acak, hasil_ablation, hasil_tanpa_tren,
                  hasil_imbalance, hasil_pertama, hasil_uji, param_terbaik, len(y), float(y.mean()),
                  periode, X)
    return meta


def tulis_laporan(report_dir: Path, meta, hasil_cv, hasil_acak, hasil_ablation, hasil_tanpa_tren,
                  hasil_imbalance, hasil_pertama, hasil_uji, param_terbaik, n, prevalensi, periode, X):
    report_dir.mkdir(parents=True, exist_ok=True)
    df_cv, df_acak, df_abl, df_pertama, df_uji = (
        tabel_cv(hasil_cv), tabel_cv(hasil_acak), tabel_cv(hasil_ablation),
        tabel_cv(hasil_pertama), tabel_uji(hasil_uji),
    )
    df_tren = tabel_cv(hasil_tanpa_tren)
    df_imb = tabel_cv(hasil_imbalance)
    gabung = pd.concat(
        [df_cv.assign(bagian="cv_latih"), df_acak.assign(bagian="cv_label_acak"),
         df_abl.assign(bagian="cv_ablation"), df_tren.assign(bagian="cv_tanpa_tren"),
         df_imb.assign(bagian="cv_imbalance_tuning"),
         df_pertama.assign(bagian="cv_periode_pertama"),
         df_uji.astype(str).assign(bagian="uji_20persen")],
        ignore_index=True,
    )
    rata_fitur = (
        X.assign(label=periode["label"].to_numpy(), periode_ke=periode["jumlah_perpanjangan"].to_numpy() + 1)
        .groupby(["periode_ke", "label"])[["kunjungan_30h", "hari_sejak_kunjungan_terakhir", "frekuensi_10h_terakhir",
                                          "tren_kunjungan", "lama_member_hari"]]
        .mean().round(2).reset_index()
    )
    gabung[["bagian"] + [c for c in gabung.columns if c != "bagian"]].to_csv(
        report_dir / "comparison.csv", index=False
    )

    per_urutan = periode.groupby("jumlah_perpanjangan")["label"].agg(["size", "mean"]).round(3)
    teks = f"""# Perbandingan model — {meta['tanggal_latih']}

> Data dummy. Angka di bawah adalah bukti proses dan keterbatasan data, bukan performa model pada data asli.

- Periode berlabel: **{n}** (latih {meta['n_latih']}, uji {meta['n_uji']}, dipisah per member)
- Pembagian latih/uji: {meta['split']}
- Proporsi label 1 (tidak memperpanjang): **{prevalensi:.3f}** -> baseline PR-AUC ≈ {prevalensi:.3f}
- Akhir data: {meta['akhir_data']} · hash data: `{meta['hash_data']}` · seed {meta['seed']}
- Metrik utama pemilihan: `{meta['metrik_utama']}` (rata-rata 5-fold CV di data latih)
- **Model terpilih: `{meta['model']}`** · parameter: `{meta['parameter']}`
- Ambang klasifikasi 0,5; label risiko memakai ambang {meta['ambang']}
- `isolation_forest` adalah pembanding anomaly detection (dilatih tanpa label); dievaluasi, tetapi tidak ikut dipilih

## 1. Cross-validation 5-fold (data latih, StratifiedGroupKFold per member)
{ke_markdown(df_cv)}

## 2. Data uji 20% (dievaluasi sekali, model dilatih ulang di seluruh data latih)
{ke_markdown(df_uji)}

## 3. Tes sanitas: label diacak (seharusnya turun ke level acak, ROC-AUC ≈ 0,5)
{ke_markdown(df_acak)}

## 4. Ablation: tanpa {', '.join(FITUR_ARTEFAK)}
Jika performa turun ke level baseline, berarti sinyal hanya berasal dari riwayat perpanjangan,
bukan dari perilaku kunjungan.

{ke_markdown(df_abl)}

## 4b. Tanpa fitur tren ({', '.join(FITUR_TREN)})
Bandingkan dengan bagian 1. Selisihnya adalah sumbangan fitur tren kunjungan.

{ke_markdown(df_tren)}

## 4c. Pengaruh penanganan ketidakseimbangan kelas dan tuning
Proporsi label 1 = {prevalensi:.3f} (tidak seimbang, sekitar 1 : 2). Dibandingkan: tanpa penanganan,
`class_weight="balanced"`, SMOTE (hanya di dalam fold latih), dan hasil tuning GridSearchCV.

{ke_markdown(df_imb)}

## 5. Hanya periode pertama (semua fitur) — uji penentu sinyal perilaku
Di periode pertama semua member punya riwayat yang sama (belum pernah memperpanjang), jadi
pembeda yang tersisa hanya perilaku kunjungan. Jika di subset ini ROC-AUC ≈ 0,5, berarti
perilaku kunjungan tidak membawa sinyal.

{ke_markdown(df_pertama)}

## 6. Label per jumlah perpanjangan sebelumnya
{ke_markdown(per_urutan.reset_index().rename(columns={'size': 'n', 'mean': 'proporsi_label_1'}))}

## 7. Rata-rata fitur per periode ke- dan label
{ke_markdown(rata_fitur)}

## 8. Parameter hasil tuning
{ke_markdown(pd.DataFrame([{'model': k, 'parameter': str(v)} for k, v in param_terbaik.items()]))}
"""
    (report_dir / "comparison.md").write_text(teks, encoding="utf-8")


def main(argv=None):
    from app.config import get_settings

    s = get_settings()
    ap = argparse.ArgumentParser(description="Latih dan evaluasi model risiko perpanjangan")
    ap.add_argument("--data-dir", type=Path, default=s.data_dir)
    ap.add_argument("--model-dir", type=Path, default=s.model_dir)
    ap.add_argument("--report-dir", type=Path, default=Path("reports"))
    ap.add_argument("--tanpa-nn", action="store_true", help="lewati Neural Network (tanpa TensorFlow)")
    ap.add_argument("--metrik-utama", default="f1_macro", choices=sorted(SCORING_SKLEARN))
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--split-dir", type=Path, default=Path("data/split"),
                    help="folder train.csv/test.csv dari tim DS; jika tidak ada, split dibuat sendiri")
    a = ap.parse_args(argv)
    # Peringatan kosmetik kombinasi scikit-learn 1.6 + SciPy baru (opsi solver 'iprint').
    warnings.filterwarnings("ignore", message="Unknown solver options: iprint")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    meta = jalankan(a.data_dir, a.model_dir, a.report_dir, not a.tanpa_nn, a.metrik_utama, a.seed, a.split_dir)
    print(json.dumps({k: meta[k] for k in ["version", "model", "metrik_cv", "metrik_uji"]}, indent=2))


if __name__ == "__main__":
    main()
