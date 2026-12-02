"""Feature engineering: satu sumber kebenaran untuk training dan serving.

`build_features()` dipanggil per periode saat training (tanggal_acuan = H-7)
dan per member saat serving (tanggal_acuan = hari ini). Karena fungsinya sama,
fitur di kedua jalur dijamin identik (dicek oleh tests/test_features.py).

Aturan anti-kebocoran: hanya kunjungan dengan tanggal < tanggal_acuan yang dipakai.
"""

from collections.abc import Iterable
from datetime import date

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

HARI_SEBELUM_JATUH_TEMPO = 7  # titik prediksi H-7
JENDELA_FREKUENSI = 30  # frekuensi kunjungan 30 hari terakhir
JENDELA_RIWAYAT = 60  # riwayat kunjungan yang dikirim Express / dipakai untuk recency

FITUR_NUMERIK = [
    "kunjungan_30h",
    "hari_sejak_kunjungan_terakhir",
    "belum_pernah_kunjungan",
    "lama_member_hari",
    "jumlah_perpanjangan",
]
FITUR_KATEGORI = ["nama_paket"]
SEMUA_FITUR = FITUR_NUMERIK + FITUR_KATEGORI
PAKET_DIKENAL = ["Gym", "Gym+Treadmill"]


def build_features(
    tanggal_acuan: date,
    tanggal_daftar: date,
    nama_paket: str,
    jumlah_perpanjangan: int,
    tanggal_kunjungan: Iterable[date],
) -> dict:
    """Hitung fitur satu member/periode pada tanggal_acuan.

    - Kunjungan pada/setelah tanggal_acuan diabaikan.
    - Recency dibatasi JENDELA_RIWAYAT hari; tidak ada kunjungan dalam jendela itu
      -> hari_sejak = JENDELA_RIWAYAT dan belum_pernah_kunjungan = 1.
    """
    batas_bawah = pd.Timestamp(tanggal_acuan) - pd.Timedelta(days=JENDELA_RIWAYAT)
    acuan = pd.Timestamp(tanggal_acuan)
    kunjungan = [pd.Timestamp(t) for t in tanggal_kunjungan]
    kunjungan = [t for t in kunjungan if batas_bawah <= t < acuan]

    batas_30h = acuan - pd.Timedelta(days=JENDELA_FREKUENSI)
    kunjungan_30h = sum(1 for t in kunjungan if t >= batas_30h)

    if kunjungan:
        hari_sejak = (acuan - max(kunjungan)).days
        belum_pernah = 0
    else:
        hari_sejak = JENDELA_RIWAYAT
        belum_pernah = 1

    return {
        "kunjungan_30h": int(kunjungan_30h),
        "hari_sejak_kunjungan_terakhir": int(hari_sejak),
        "belum_pernah_kunjungan": int(belum_pernah),
        "lama_member_hari": int((acuan - pd.Timestamp(tanggal_daftar)).days),
        "jumlah_perpanjangan": int(jumlah_perpanjangan),
        "nama_paket": nama_paket,
    }


def build_preprocessor(fitur_numerik: list[str] | None = None) -> ColumnTransformer:
    """Imputasi + scaling untuk numerik, one-hot untuk paket."""
    fitur_numerik = list(FITUR_NUMERIK if fitur_numerik is None else fitur_numerik)
    numerik = Pipeline(
        [
            ("imputasi", SimpleImputer(strategy="median")),
            ("scaling", StandardScaler()),
        ]
    )
    kategori = Pipeline(
        [
            ("imputasi", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(categories=[PAKET_DIKENAL], handle_unknown="ignore")),
        ]
    )
    return ColumnTransformer(
        [("numerik", numerik, fitur_numerik), ("kategori", kategori, FITUR_KATEGORI)],
        remainder="drop",
    )


def build_feature_frame(periode: pd.DataFrame, kunjungan: pd.DataFrame) -> pd.DataFrame:
    """Bentuk tabel fitur untuk training dari tabel periode berlabel.

    periode: kolom id_riwayat, id_membership, tanggal_daftar, nama_paket,
             jumlah_perpanjangan, tanggal_acuan.
    kunjungan: kolom id_membership, tanggal_kunjungan (semua kunjungan member).
    """
    per_member = kunjungan.groupby("id_membership")["tanggal_kunjungan"].apply(list).to_dict()
    baris = []
    for row in periode.itertuples(index=False):
        fitur = build_features(
            tanggal_acuan=row.tanggal_acuan,
            tanggal_daftar=row.tanggal_daftar,
            nama_paket=row.nama_paket,
            jumlah_perpanjangan=row.jumlah_perpanjangan,
            tanggal_kunjungan=per_member.get(row.id_membership, []),
        )
        fitur["id_riwayat"] = row.id_riwayat
        baris.append(fitur)
    return pd.DataFrame(baris).set_index("id_riwayat").loc[periode["id_riwayat"]]
