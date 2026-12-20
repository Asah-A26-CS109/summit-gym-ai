# Summit Gym AI

Layanan AI berbasis FastAPI untuk capstone Asah 2026, tim A26-CS109, UMKM Summit Gym. Layanan ini dipanggil oleh backend Express, bukan langsung oleh frontend.

**Status:** sudah di-deploy di SnapDeploy dan sudah dipanggil oleh backend Express. Model dilatih pada data dummy, jadi angkanya bukan klaim performa pada data asli.

## Catatan penting

- **Server perlu dibangunkan dulu.** Layanan di SnapDeploy tidur setelah 15 menit tanpa trafik. Buka `/health` di browser dan tunggu 60-90 detik sebelum mencoba Swagger atau fitur AI di aplikasi.
- **Endpoint tidak terbuka untuk umum.** `/api/v1/*` memerlukan `X-API-Key` yang hanya dibagikan ke backend. `/health` dan `/docs` bisa dibuka tanpa key.
- **Label risiko hanya untuk member aktif.** Model memprediksi pada titik 7 hari sebelum masa aktif berakhir. Untuk member yang sudah kedaluwarsa, hasilnya sudah terjadi, jadi skornya tidak bermakna. Di aplikasi, backend memperbarui label setiap malam (cron), bukan setiap kali halaman dibuka.
- **Label bergantung pada data kunjungan.** Faktor terkuat adalah frekuensi kunjungan dalam 30 hari terakhir. Di data latih, member rata-rata datang sekitar 10 kali sebulan. Jika data kunjungan di database aplikasi sedikit atau tanggalnya di luar masa membership, hampir semua member akan berlabel Tinggi. Itu mencerminkan datanya, bukan kesalahan model.
- **Data dummy, angka terbatas.** Pada data uji, aturan sederhana berbasis kunjungan mendapat F1 macro setara Random Forest (selisih masih dalam variasi CV). Model dipakai karena memberi skor bertingkat dan siap dilatih ulang saat data asli tersedia. Lihat [docs/03-model-dan-evaluasi.md](docs/03-model-dan-evaluasi.md).
- **Draf pesan hanya draf.** Tidak ada pesan yang dikirim otomatis. Admin menyalin dan menyunting sendiri. Nomor telepon dan alamat tidak dikirim ke layanan AI maupun Gemini.

## Masalah dan fitur

Admin Summit Gym mengecek buku catatan secara manual untuk tahu member mana yang hampir jatuh tempo, lalu menebak siapa yang mungkin tidak memperpanjang. Layanan ini menyediakan dua fitur:

1. **Label risiko tidak memperpanjang** (Rendah/Sedang/Tinggi, skor 0-1), supaya admin tahu member mana yang perlu didahulukan.
2. **Draf pesan pengingat perpanjangan** dari Gemini, siap disalin admin. Isinya hanya nama, paket, dan tanggal jatuh tempo dari data.

```
React (frontend) -> Express (summit-gym-backend) -> FastAPI (repo ini) -> Gemini
```

## Endpoint

| Endpoint | Fungsi |
|---|---|
| `GET /health` | Status layanan, model, dan Gemini |
| `POST /api/v1/predict-renewal-risk` | Skor dan label risiko untuk 1-100 member aktif (`tanggal_akhir >= tanggal_acuan`) |
| `POST /api/v1/generate-reminder` | Draf pesan pengingat untuk satu member |

`/api/v1/*` wajib header `X-API-Key`. Swagger ada di `/docs`. Contoh request dan response: [docs/02-kontrak-api.md](docs/02-kontrak-api.md).

## Hasil model

Cross-validation 5-fold di data latih, lalu model terpilih dievaluasi sekali pada data uji resmi tim DS:

| Model | F1 macro | ROC-AUC |
|---|---|---|
| Baseline mayoritas | 0,395 | 0,500 |
| Logistic Regression | 0,685 | 0,767 |
| **Random Forest (terpilih)** | **0,693** | **0,759** |
| Neural Network (Keras) | 0,671 | 0,758 |
| Random Forest pada data uji | 0,699 | 0,784 |

**Alasan memilih Random Forest:** F1 macro rata-rata CV tertinggi. Neural Network tidak dipilih karena F1 macro-nya paling rendah di antara model ML dan butuh TensorFlow di server, sehingga image deploy jauh lebih besar. Pada data uji: precision kelas "tidak memperpanjang" 0,573, recall 0,701, F1 weighted 0,720.

**Ketidakseimbangan kelas** (34,6% tidak memperpanjang vs 65,4% memperpanjang):
- Tanpa penanganan, recall kelas berisiko hanya 0,46-0,48, jadi lebih dari separuh member yang akan berhenti terlewat.
- Dengan `class_weight="balanced"`, recall naik ke 0,60-0,72 dan F1 kelas berisiko naik sekitar 0,05-0,07. Precision turun, tetapi bagi admin melewatkan member berisiko lebih mahal daripada mengirim pengingat yang ternyata tidak perlu.
- SMOTE dicoba sebagai pembanding dan hasilnya hampir sama, jadi dipilih `class_weight` yang lebih sederhana.

**Tuning hyperparameter** dengan `GridSearchCV` (`max_depth` ∈ {None, 4, 8}, `min_samples_leaf` ∈ {1, 5, 20}). Hasil terbaik `max_depth=4`, `min_samples_leaf=20` menaikkan F1 macro Random Forest dari 0,670 ke 0,693 dan ROC-AUC dari 0,735 ke 0,759.

Detail lengkap, termasuk pembanding anomaly detection: [docs/03-model-dan-evaluasi.md](docs/03-model-dan-evaluasi.md).

File model ada di [`models/`](models) dan di [Google Drive](https://drive.google.com/drive/folders/1a59am9bCVfURNbzt5m-uV2Xv1RnfDGUZ).

## Draf pesan (Gemini)

Gemini (`gemini-3.5-flash-lite`) menyusun pesan dari nama, paket, dan tanggal jatuh tempo, dengan prompt few-shot. Validator memastikan nama, paket, dan tanggal sesuai data, serta menolak promo, diskon, harga, dan tautan. Jika Gemini gagal (timeout, kuota habis, key salah) atau draf tidak lolos validator, layanan memakai template pesan standar. Diuji pada 10 member dengan Gemini asli: 10/10 lolos validator. Detail: [docs/04-draf-pesan-gemini.md](docs/04-draf-pesan-gemini.md).

## Sumber data dan library

- **Data:** dataset dummy (simulasi) buatan tim DS A26-CS109, [summit-gym-ds](https://github.com/Asah-A26-CS109/summit-gym-ds). Struktur kolom berasal dari Summit Gym; isinya bukan data asli UMKM. Label dan split latih/uji juga dari tim DS. Tidak ada dataset publik atau model pretrained yang dipakai.
- **Library dan layanan:** scikit-learn, imbalanced-learn, TensorFlow/Keras (pembanding), pandas, NumPy, joblib, FastAPI, Uvicorn, Pydantic, Google Gemini API (`google-genai`), pytest, SnapDeploy.

Tabel lengkap beserta tautan sumber dan keterbatasan data dummy: [docs/08-data-dan-sumber.md](docs/08-data-dan-sumber.md).

## Pengujian

Evaluasi pada data uji terpisah, uji input salah (422, server tidak crash), uji kegagalan Gemini (beralih ke template), uji di server deploy, dan 107 tes otomatis lulus. Detail: [docs/07-pengujian.md](docs/07-pengujian.md).

## Mulai cepat

Butuh Python 3.12. Dari root repo di PowerShell:

```powershell
py -3.12 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
pip install -r requirements.txt
```

```powershell
Copy-Item .env.example .env
```

Isi `AI_SERVICE_API_KEY` (dan `GEMINI_API_KEY` jika ingin draf dari Gemini) di `.env`, lalu jalankan:

```powershell
uvicorn app.main:app --reload
```

Swagger ada di http://127.0.0.1:8000/docs. Tes: `python -m pytest -q`. Data untuk training dan langkah lain ada di [docs/05-menjalankan-lokal.md](docs/05-menjalankan-lokal.md).

## Dokumentasi lengkap

| Topik | File |
|---|---|
| Masalah, arsitektur, definisi label, fitur | [docs/01-masalah-dan-definisi.md](docs/01-masalah-dan-definisi.md) |
| Kontrak API | [docs/02-kontrak-api.md](docs/02-kontrak-api.md) |
| Model, imbalance, tuning, temuan, file model | [docs/03-model-dan-evaluasi.md](docs/03-model-dan-evaluasi.md) |
| Draf pesan Gemini: prompt, validator, fallback | [docs/04-draf-pesan-gemini.md](docs/04-draf-pesan-gemini.md) |
| Menjalankan lokal, data, training | [docs/05-menjalankan-lokal.md](docs/05-menjalankan-lokal.md) |
| Deploy dan env var | [docs/06-deploy.md](docs/06-deploy.md) |
| Pengujian dan integrasi backend | [docs/07-pengujian.md](docs/07-pengujian.md) |
| Sumber data, library, keterbatasan data dummy | [docs/08-data-dan-sumber.md](docs/08-data-dan-sumber.md) |

## Struktur repo

```
summit-gym-ai/
├── app/          # FastAPI: endpoint, validasi, layanan model dan Gemini
├── pipeline/     # baca data, cek kualitas, label, fitur (dipakai training dan serving)
├── training/     # training dan evaluasi semua model
├── scripts/      # uji draf dengan Gemini asli, uji akhir
├── models/       # model.pkl + model_meta.json
├── reports/      # hasil perbandingan model dan hasil uji
├── docs/         # dokumentasi lengkap
├── tests/        # pytest
├── bruno/        # koleksi request untuk mencoba API
└── Dockerfile
```

.
