# Menjalankan di lokal

[Kembali ke daftar dokumentasi](README.md)

Semua perintah untuk Windows PowerShell, dijalankan dari root repo. Butuh Python 3.12.

## 1. Virtual environment dan dependensi

```powershell
py -3.12 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

Untuk menjalankan server dan tes (tanpa TensorFlow):

```powershell
pip install -r requirements.txt
```

Untuk training semua model (serving + TensorFlow + imbalanced-learn):

```powershell
pip install -r requirements-train.txt
```

## 2. Konfigurasi

```powershell
Copy-Item .env.example .env
```

Lalu isi `.env`:

| Variabel | Wajib | Isi |
|---|---|---|
| `AI_SERVICE_API_KEY` | Ya | String acak panjang. Cara membuatnya ada di [06-deploy.md](06-deploy.md#membuat-ai_service_api_key) |
| `GEMINI_API_KEY` | Tidak | Key dari Google AI Studio. Jika kosong, draf pesan selalu memakai template |
| `GEMINI_MODEL`, `GEMINI_THINKING_LEVEL`, `GEMINI_TIMEOUT_DETIK`, `KODE_STATUS_VALIDASI` | Tidak | Biarkan default |

Isi nilai tanpa tanda petik. Jangan commit `.env`.

## 3. Data (hanya untuk training dan beberapa tes)

Menjalankan API tidak butuh data. Data hanya dipakai training, tes pipeline, dan `scripts/coba_reminder.py`. Data diambil dari repo tim DS https://github.com/Asah-A26-CS109/summit-gym-ds dan tidak di-commit (masuk `.gitignore`):

| File di repo DS | Isi | Ekstrak ke |
|---|---|---|
| `data_raw_v2/data.zip` | 9 file `*_clean.csv` (data V2) | `data/raw/` |
| `labeling_spliting/data.zip` | `train.csv` dan `test.csv` (split resmi DS: StratifiedGroupKFold 5-fold, seed 42, fold pertama sebagai uji) | `data/split/` |

Catatan:

- Jangan campur dengan file versi lama di `data/raw/`: `_clean.csv` dibaca lebih dulu daripada `_clean_v2.csv`.
- File dari repo DS diawali BOM (hasil ekspor Excel). Loader membacanya dengan `utf-8-sig`, jadi file tidak perlu diubah.
- Training memakai split resmi dan berhenti dengan error jika `id_riwayat` atau labelnya tidak cocok dengan label pipeline. Jika `data/split/` kosong, training membuat split sendiri dengan metode yang sama (hasil splitnya berbeda).

## 4. Menjalankan server

```powershell
uvicorn app.main:app --reload
```

Swagger ada di http://127.0.0.1:8000/docs. Koleksi Bruno di folder `bruno/` (buka sebagai collection, pilih environment `local`) berisi health, predict (valid, invalid, tanpa key), dan reminder (valid, invalid, tanpa key).

## 5. Tes

```powershell
python -m pytest -q
```

Client Gemini di-mock, jadi tes tidak memakai kuota. Tes yang butuh CSV dilewati jika `data/raw/` kosong. GitHub Actions (`.github/workflows/test.yml`) menjalankan tes ini di setiap push dan pull request dengan `requirements.txt` saja.

Uji akhir sesuai rencana pengujian project plan (model asli, input salah, kegagalan Gemini; tidak memakai kuota). Hasil di `reports/uji_akhir.md`:

```powershell
python -m scripts.uji_akhir
```

Uji draf pesan untuk 10 member ke Gemini asli. Memakai kuota Gemini dan butuh `GEMINI_API_KEY`. Hasil di `reports/coba_reminder.md`:

```powershell
python -m scripts.coba_reminder
```

## 6. Training

Melatih dan mengevaluasi semua model. Menghasilkan `models/model.pkl`, `models/model_meta.json`, `reports/comparison.csv`, dan `reports/comparison.md`:

```powershell
python -m training.train
```

Tanpa Neural Network (lebih cepat, tidak butuh TensorFlow):

```powershell
python -m training.train --tanpa-nn
```

Training menimpa model di `models/`. Setelah training ulang, periksa `reports/comparison.md` dan perbarui angka di [03-model-dan-evaluasi.md](03-model-dan-evaluasi.md).
