# Masalah, arsitektur, dan definisi

[Kembali ke daftar dokumentasi](README.md)

## Masalah dan pengguna

Pengguna adalah admin Summit Gym. Cara lama: admin mengecek buku catatan secara manual untuk tahu member mana yang hampir jatuh tempo, lalu menebak siapa yang mungkin tidak memperpanjang.

Dua fitur yang dibuat:

1. **Label risiko tidak memperpanjang** (Rendah/Sedang/Tinggi) dengan skor 0-1, supaya admin tahu member mana yang perlu didahulukan.
2. **Draf pesan pengingat** (Gemini) yang siap disalin admin. Isi pesan hanya memakai nama, paket, dan tanggal jatuh tempo dari data.

## Arsitektur

```
React (frontend) -> Express (summit-gym-backend) -> FastAPI (repo ini) -> Gemini
```

- Express memanggil layanan ini dengan header `X-API-Key`. Nilainya sama dengan env `AI_SERVICE_API_KEY` di server ini.
- Express mengirim data mentah ringkas (tanggal daftar, tanggal akhir, jumlah perpanjangan, daftar tanggal kunjungan). Fitur dihitung di FastAPI.
- Gemini hanya dipanggil oleh endpoint `generate-reminder`. Nomor telepon dan alamat tidak dikirim ke Gemini.
- Tidak ada CORS karena panggilan antar-server.

## Definisi

- **Label 1 ("tidak memperpanjang")**: tidak ada periode baru dengan `tanggal_mulai <= tanggal_akhir + 7 hari`.
- **Titik prediksi**: H-7, yaitu `tanggal_akhir - 7 hari`. Fitur hanya memakai data dengan tanggal sebelum titik ini.
- **Akhir data**: maksimum dari `tanggal_kunjungan` dan `tanggal_transaksi` (22 Nov 2026 pada data V2). Periode dengan `tanggal_akhir + 7` melewati akhir data belum bisa diberi label dan dikeluarkan: dari 3.109 periode, 207 dikeluarkan dan 2.902 berlabel.
- **Unit baris**: satu baris per periode langganan. Kunci grup untuk split: `id_membership`.
- **Skor** = P(label 1), yaitu peluang tidak memperpanjang.
- **Ambang label** (dari `models/model_meta.json`): skor < 0,4 Rendah, 0,4 sampai 0,7 Sedang, di atas 0,7 Tinggi. Ambang ini belum ditentukan ulang dari distribusi skor.
- "Hari ini" di serving memakai zona waktu `Asia/Jakarta`, bukan UTC server.

Label yang dihasilkan pipeline ini identik dengan `label_churn` buatan tim DS pada ke-2.902 periode. Batas 7 hari masih bisa diubah jika data asli tersedia.

## Fitur

Tujuh fitur utama, ditambah satu flag:

| Fitur | Arti |
|---|---|
| `kunjungan_30h` | jumlah kunjungan di jendela 30 hari sebelum tanggal acuan |
| `hari_sejak_kunjungan_terakhir` | hari sejak kunjungan terakhir dalam jendela 60 hari; jika tidak ada, diisi 60 |
| `belum_pernah_kunjungan` | flag 1 jika tidak ada kunjungan dalam jendela 60 hari |
| `lama_member_hari` | `tanggal_acuan - tanggal_daftar` |
| `jumlah_perpanjangan` | jumlah periode sebelum periode yang diprediksi |
| `frekuensi_10h_terakhir` | kunjungan per minggu di 10 hari terakhir |
| `tren_kunjungan` | frekuensi 10 hari terakhir dikurangi 10 hari sebelumnya; negatif berarti makin jarang datang. Dihitung per hari keanggotaan; 0 jika jendela lama kurang dari 5 hari keanggotaan |
| `nama_paket` | Gym / Gym+Treadmill (one-hot, `handle_unknown="ignore"`) |

- Jendela: 30 hari untuk frekuensi, 60 hari untuk riwayat kunjungan (recency), 2 × 10 hari untuk tren. Express mengirim kunjungan 60 hari terakhir.
- Jendela tren 2 × 10 hari dipilih supaya di titik H-7 keduanya tetap di dalam periode aktif, tidak tercampur jeda antarperiode.
- Model menyimpan daftar fiturnya di `model_meta.json`; layanan memilih kolom sesuai daftar itu, sehingga model lama (tanpa fitur tren) tetap bisa dimuat.
- Semua fitur dihitung oleh satu fungsi `build_features()` di `pipeline/features.py`, dipakai oleh training dan serving, supaya tidak ada training-serving skew.
- Kunjungan pada atau setelah tanggal acuan diabaikan (anti-kebocoran).

## Preprocessing

Dalam satu `sklearn.Pipeline` yang ikut tersimpan di `model.pkl`:

- Numerik: `SimpleImputer` (nilai kosong) lalu `StandardScaler`.
- Kategori (`nama_paket`): `OneHotEncoder(handle_unknown="ignore")`.

Karena preprocessing ada di dalam pipeline model, serving tidak perlu mengulang langkah ini secara terpisah.
