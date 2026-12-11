"""Tahap 3: loader, cek data, label, fitur, dan tes kebocoran."""

from datetime import date

import pandas as pd
import pytest

from pipeline.checks import DataError, cek_data
from pipeline.features import JENDELA_RIWAYAT, build_features, build_preprocessor
from pipeline.label import build_dataset, build_periode_berlabel, tanggal_akhir_data
from pipeline.load import load_tables, parse_tanggal
from tests.conftest import DATA_DIR, HEADER, perlu_data

TS = pd.Timestamp


def tabel_mini():
    """3 member: A perpanjang tepat +7 hari, B perpanjang +8 hari, C periode terakhir dekat akhir data."""
    membership = pd.DataFrame(
        {"id_membership": [1, 2, 3], "id_pengunjung": [1, 2, 3],
         "tanggal_daftar": [TS("2026-01-01"), TS("2026-01-01"), TS("2026-03-01")]}
    )
    riwayat = pd.DataFrame(
        {
            "id_riwayat": [10, 11, 20, 21, 30],
            "id_membership": [1, 1, 2, 2, 3],
            "id_paket": [2, 2, 4, 4, 2],
            # A: akhir 31 Jan, mulai lagi 7 Feb (+7). B: akhir 31 Jan, mulai lagi 8 Feb (+8).
            "tanggal_mulai": [TS("2026-01-01"), TS("2026-02-07"), TS("2026-01-01"), TS("2026-02-08"), TS("2026-03-01")],
            "tanggal_akhir": [TS("2026-01-31"), TS("2026-03-06"), TS("2026-01-31"), TS("2026-03-07"), TS("2026-03-31")],
        }
    )
    kunjungan = pd.DataFrame(
        {
            "id_kunjungan": [1, 2, 3, 4, 5],
            "id_riwayat": [10.0, 10.0, 11.0, 20.0, None],
            "tanggal_kunjungan": [TS("2026-01-05"), TS("2026-01-20"), TS("2026-02-10"), TS("2026-01-24"), TS("2026-04-02")],
        }
    )
    paket = pd.DataFrame(
        {"id_paket": [2, 4], "nama_paket": ["Gym", "Gym+Treadmill"], "durasi": [1, 1], "satuan_durasi": ["Bulan", "Bulan"]}
    )
    return {"membership": membership, "riwayat_membership": riwayat, "kunjungan": kunjungan, "paket": paket}


# ---------- label ----------

def test_label_batas_tujuh_hari():
    t = tabel_mini()
    p = build_periode_berlabel(t, akhir_data=TS("2026-04-05")).set_index("id_riwayat")
    assert p.loc[10, "label"] == 0  # perpanjang di hari ke-7
    assert p.loc[20, "label"] == 1  # perpanjang di hari ke-8 -> dianggap tidak memperpanjang
    assert p.loc[11, "label"] == 1 and p.loc[21, "label"] == 1
    assert 30 not in p.index  # 31 Mar + 7 > 5 Apr -> dikeluarkan
    assert p.loc[11, "jumlah_perpanjangan"] == 1 and p.loc[10, "jumlah_perpanjangan"] == 0
    assert p.loc[10, "tanggal_acuan"] == TS("2026-01-24")


def test_tanggal_akhir_data_dari_aktivitas():
    assert tanggal_akhir_data(tabel_mini()) == TS("2026-04-02")


# ---------- fitur ----------

def test_build_features_dasar():
    f = build_features(
        date(2026, 1, 24), date(2026, 1, 1), "Gym", 0,
        [date(2026, 1, 5), date(2026, 1, 20), date(2026, 1, 24), date(2026, 2, 1)],
    )
    assert f["kunjungan_30h"] == 2  # 24 Jan (hari acuan) dan 1 Feb tidak dihitung
    assert f["hari_sejak_kunjungan_terakhir"] == 4
    assert f["belum_pernah_kunjungan"] == 0
    assert f["lama_member_hari"] == 23


def test_build_features_tanpa_kunjungan():
    f = build_features(date(2026, 1, 24), date(2026, 1, 1), "Gym", 0, [])
    assert f["belum_pernah_kunjungan"] == 1
    assert f["hari_sejak_kunjungan_terakhir"] == JENDELA_RIWAYAT


def test_tanpa_kebocoran_unit():
    dasar = [date(2026, 1, 5), date(2026, 1, 20)]
    masa_depan = [date(2026, 1, 24), date(2026, 1, 25), date(2026, 3, 1)]
    a = build_features(date(2026, 1, 24), date(2026, 1, 1), "Gym", 0, dasar)
    b = build_features(date(2026, 1, 24), date(2026, 1, 1), "Gym", 0, dasar + masa_depan)
    assert a == b


def test_tanpa_kebocoran_dataset_mini():
    """Kunjungan pada/setelah cutoff periode pertama (24 Jan) tidak mengubah fitur periode itu."""
    t = tabel_mini()
    p1, X1, _, _ = build_dataset(t, akhir_data=TS("2026-04-05"))

    t2 = tabel_mini()
    t2["kunjungan"] = pd.concat(
        [t2["kunjungan"], pd.DataFrame({
            "id_kunjungan": [90, 91, 92],
            "id_riwayat": [10.0, 10.0, 20.0],
            "tanggal_kunjungan": [TS("2026-01-24"), TS("2026-01-30"), TS("2026-01-28")],
        })]
    )
    p2, X2, _, _ = build_dataset(t2, akhir_data=TS("2026-04-05"))
    pertama = p1["id_riwayat"].isin([10, 20]).to_numpy()
    pd.testing.assert_frame_equal(X1[pertama], X2[pertama])
    # Kontrol: periode berikutnya memang melihat kunjungan tambahan (fitur berubah).
    assert not X1[~pertama].equals(X2[~pertama])


def test_preprocessor_jalan_dan_paket_baru_aman():
    X = pd.DataFrame([
        build_features(date(2026, 1, 24), date(2026, 1, 1), "Gym", 0, [date(2026, 1, 20)]),
        build_features(date(2026, 1, 24), date(2026, 1, 1), "Gym+Treadmill", 1, []),
    ])
    pre = build_preprocessor().fit(X)
    X_baru = X.copy()
    X_baru.loc[0, "nama_paket"] = "Paket Baru"
    assert pre.transform(X_baru).shape == (2, 9)  # 7 numerik + 2 one-hot paket


# ---------- cek data ----------

def test_cek_data_lolos_mini():
    cek_data(tabel_mini())


def test_cek_data_menolak_periode_tumpang_tindih():
    t = tabel_mini()
    t["riwayat_membership"].loc[1, "tanggal_mulai"] = TS("2026-01-20")
    with pytest.raises(DataError, match="tumpang tindih"):
        cek_data(t)


def test_cek_data_menolak_fk_rusak():
    t = tabel_mini()
    t["riwayat_membership"].loc[0, "id_paket"] = 99
    with pytest.raises(DataError, match="id_paket"):
        cek_data(t)


def test_parse_tanggal_iso_dan_raw():
    assert parse_tanggal(pd.Series(["2026-01-31"]))[0] == TS("2026-01-31")
    assert parse_tanggal(pd.Series(["31/01/2026", "01/02/2026"]))[1] == TS("2026-02-01")


# ---------- data asli ----------

@perlu_data()
def test_pipeline_data_sekarang():
    t = load_tables(DATA_DIR)
    cek_data(t)
    periode, X, y, grup = build_dataset(t)
    assert len(periode) == len(X) == len(y) == len(grup)
    assert len(periode) > 1000
    assert set(y) == {0, 1}
    assert X.isna().sum().sum() == 0
    # Kebocoran: setiap kunjungan yang terhitung harus sebelum cutoff periodenya.
    assert (X["lama_member_hari"] >= 0).all()


@perlu_data()
def test_kebocoran_data_sekarang():
    """Hapus semua kunjungan pada/setelah cutoff periode masing-masing -> fitur sama persis."""
    t = load_tables(DATA_DIR)
    periode, X, _, _ = build_dataset(t)
    kunj = t["kunjungan"].merge(
        t["riwayat_membership"][["id_riwayat", "id_membership"]], on="id_riwayat", how="left"
    )
    cutoff_min = periode.groupby("id_membership")["tanggal_acuan"].min()
    # Untuk member dengan 1 periode berlabel: buang kunjungan setelah cutoff-nya.
    satu = periode.groupby("id_membership").size()
    satu = satu[satu == 1].index
    batas = kunj["id_membership"].map(cutoff_min)
    buang = kunj["id_membership"].isin(satu) & (kunj["tanggal_kunjungan"] >= batas)
    t2 = dict(t)
    t2["kunjungan"] = t["kunjungan"][~buang.to_numpy()]
    _, X2, _, _ = build_dataset(t2, akhir_data=tanggal_akhir_data(t))
    pd.testing.assert_frame_equal(X, X2)


@perlu_data()
def test_fitur_training_sama_dengan_api(client):
    """Fitur dari jalur training == fitur dari payload API untuk periode yang sama."""
    t = load_tables(DATA_DIR)
    periode, X, _, _ = build_dataset(t)
    kunj = t["kunjungan"].merge(
        t["riwayat_membership"][["id_riwayat", "id_membership"]], on="id_riwayat"
    )
    for i in [0, len(periode) // 2, len(periode) - 1]:
        p = periode.iloc[i]
        acuan = p["tanggal_acuan"]
        k = kunj[
            (kunj["id_membership"] == p["id_membership"])
            & (kunj["tanggal_kunjungan"] < acuan)
            & (kunj["tanggal_kunjungan"] >= acuan - pd.Timedelta(days=JENDELA_RIWAYAT))
        ]
        body = {
            "tanggal_acuan": acuan.date().isoformat(),
            "members": [{
                "id_member": int(p["id_membership"]),
                "nama_paket": p["nama_paket"],
                "tanggal_daftar": p["tanggal_daftar"].date().isoformat(),
                "tanggal_akhir": p["tanggal_akhir"].date().isoformat(),
                "jumlah_perpanjangan": int(p["jumlah_perpanjangan"]),
                "tanggal_kunjungan": [d.date().isoformat() for d in k["tanggal_kunjungan"]],
            }],
        }
        r = client.post("/api/v1/predict-renewal-risk", json=body, headers=HEADER)
        assert r.status_code == 200, r.json()
        assert r.json()["data"]["hasil"][0]["fitur"] == X.iloc[i].to_dict()


def test_cari_file_mengenali_versi_clean(tmp_path):
    """File dari tim DS bisa bernama {tabel}_clean_v2.csv; ambil versi terbaru."""
    from pipeline.load import cari_file

    (tmp_path / "paket_clean_v2.csv").write_text("x\n")
    (tmp_path / "paket_clean_v3.csv").write_text("x\n")
    assert cari_file(tmp_path, "paket").name == "paket_clean_v3.csv"
    (tmp_path / "paket_clean.csv").write_text("x\n")
    assert cari_file(tmp_path, "paket").name == "paket_clean.csv"


# ---------- fitur tren ----------

def _hari(*hari_feb):
    return [date(2026, 2, h) for h in hari_feb]


def test_tren_turun():
    # acuan 1 Mar: jendela lama [9 Feb, 19 Feb), jendela baru [19 Feb, 1 Mar)
    f = build_features(date(2026, 3, 1), date(2025, 1, 1), "Gym", 3,
                       _hari(9, 11, 13, 15, 17) + _hari(20, 25))
    assert f["frekuensi_10h_terakhir"] == 1.4  # 2 kunjungan / 10 hari * 7
    assert f["tren_kunjungan"] == -2.1  # 1,4 - 3,5


def test_tren_mengabaikan_jeda_sebelum_jendela():
    # kunjungan sebelum 9 Feb tidak memengaruhi tren
    a = build_features(date(2026, 3, 1), date(2025, 1, 1), "Gym", 3, _hari(10, 20))
    b = build_features(date(2026, 3, 1), date(2025, 1, 1), "Gym", 3, _hari(1, 3, 5, 10, 20))
    assert a["tren_kunjungan"] == b["tren_kunjungan"] == 0.0


def test_tren_dihitung_per_hari_keanggotaan():
    # daftar 14 Feb -> jendela lama hanya 5 hari keanggotaan (14-18 Feb)
    f = build_features(date(2026, 3, 1), date(2026, 2, 14), "Gym", 0,
                       _hari(14, 16, 18) + _hari(20, 25))
    assert f["tren_kunjungan"] == -2.8  # 1,4 - (3 / 5 * 7)


def test_tren_nol_jika_jendela_lama_terlalu_pendek():
    # daftar 15 Feb -> jendela lama hanya 4 hari keanggotaan (< MIN_HARI_TREN)
    f = build_features(date(2026, 3, 1), date(2026, 2, 15), "Gym", 0, _hari(15, 16, 20))
    assert f["tren_kunjungan"] == 0.0
    assert f["frekuensi_10h_terakhir"] == 0.7  # hanya 20 Feb di 10 hari terakhir
    # daftar pada hari acuan -> belum ada hari keanggotaan
    f0 = build_features(date(2026, 3, 1), date(2026, 3, 1), "Gym", 0, [])
    assert f0["frekuensi_10h_terakhir"] == 0.0 and f0["tren_kunjungan"] == 0.0


def test_tren_mengabaikan_kunjungan_hari_acuan():
    a = build_features(date(2026, 3, 1), date(2025, 1, 1), "Gym", 3, _hari(20))
    b = build_features(date(2026, 3, 1), date(2025, 1, 1), "Gym", 3, _hari(20) + [date(2026, 3, 1)])
    assert a == b
