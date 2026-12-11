"""Metrik, cross-validation berkelompok, dan penyusunan tabel perbandingan."""

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

# f1_weighted: saran advisor (F1 rata-rata berbobot sesuai proporsi kelas).
METRIK = ["precision_1", "recall_1", "f1_1", "f1_macro", "f1_weighted", "pr_auc", "roc_auc"]
SCORING_SKLEARN = {
    "f1_macro": "f1_macro",
    "f1_weighted": "f1_weighted",
    "f1_1": "f1",
    "recall_1": "recall",
    "precision_1": "precision",
    "pr_auc": "average_precision",
    "roc_auc": "roc_auc",
}


def hitung_metrik(y, proba, ambang: float = 0.5) -> dict:
    y = np.asarray(y)
    pred = (np.asarray(proba) >= ambang).astype(int)
    hasil = {
        "precision_1": precision_score(y, pred, zero_division=0),
        "recall_1": recall_score(y, pred, zero_division=0),
        "f1_1": f1_score(y, pred, zero_division=0),
        "f1_macro": f1_score(y, pred, average="macro", zero_division=0),
        "f1_weighted": f1_score(y, pred, average="weighted", zero_division=0),
        "pr_auc": average_precision_score(y, proba) if len(set(y)) > 1 else np.nan,
        "roc_auc": roc_auc_score(y, proba) if len(set(y)) > 1 else np.nan,
    }
    return {k: float(v) for k, v in hasil.items()}


def evaluasi_cv(model, X: pd.DataFrame, y, grup, splitter) -> dict:
    """Rata-rata dan simpangan baku metrik di setiap fold (model di-clone per fold)."""
    y = np.asarray(y)
    per_fold = []
    for idx_latih, idx_val in splitter.split(X, y, grup):
        m = clone(model).fit(X.iloc[idx_latih], y[idx_latih])
        proba = m.predict_proba(X.iloc[idx_val])[:, 1]
        per_fold.append(hitung_metrik(y[idx_val], proba))
    df = pd.DataFrame(per_fold)
    hasil = {f"{k}_mean": float(df[k].mean()) for k in METRIK}
    hasil.update({f"{k}_sd": float(df[k].std(ddof=1)) for k in METRIK})
    return hasil


def tabel_cv(hasil: dict[str, dict]) -> pd.DataFrame:
    """{model: hasil evaluasi_cv} -> tabel dengan sel 'mean ± sd'."""
    baris = []
    for nama, h in hasil.items():
        b = {"model": nama}
        for k in METRIK:
            b[k] = f"{h[f'{k}_mean']:.3f} ± {h[f'{k}_sd']:.3f}"
        baris.append(b)
    return pd.DataFrame(baris)


def tabel_uji(hasil: dict[str, dict]) -> pd.DataFrame:
    baris = [{"model": nama, **{k: round(v, 3) for k, v in h.items()}} for nama, h in hasil.items()]
    return pd.DataFrame(baris)


def ke_markdown(df: pd.DataFrame) -> str:
    kolom = list(df.columns)
    garis = ["| " + " | ".join(kolom) + " |", "|" + "---|" * len(kolom)]
    for _, row in df.iterrows():
        garis.append("| " + " | ".join(str(row[c]) for c in kolom) + " |")
    return "\n".join(garis)
