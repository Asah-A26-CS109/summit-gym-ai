# Summit Gym AI

Layanan AI berbasis FastAPI untuk capstone Asah 2026, tim A26-CS109, UMKM Summit Gym. Layanan ini dipanggil oleh backend Express, bukan langsung oleh frontend.

**Status:** sudah di-deploy di SnapDeploy dan sudah dipanggil oleh backend Express. Model dilatih pada data dummy, jadi angkanya bukan klaim performa pada data asli.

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
| `POST /api/v1/predict-renewal-risk` | Skor dan label risiko untuk 1-100 member |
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

Ketidakseimbangan kelas (34,6% vs 65,4%) ditangani dengan `class_weight="balanced"`, dan hyperparameter dipilih dengan `GridSearchCV`. Draf pesan diuji pada 10 member dengan Gemini asli: 10/10 lolos validator. Jika Gemini gagal, layanan memakai template pesan standar.

File model ada di [`models/`](models) dan di [Google Drive](https://drive.google.com/drive/folders/1a59am9bCVfURNbzt5m-uV2Xv1RnfDGUZ).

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
