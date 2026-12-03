# Summit Gym AI

Layanan AI berbasis FastAPI untuk capstone Asah 2026, tim A26-CS109, UMKM Summit Gym. Layanan ini punya dua fungsi: memberi label risiko member tidak memperpanjang membership (Rendah/Sedang/Tinggi beserta skor 0-1), dan membuat draf pesan pengingat perpanjangan lewat Gemini yang siap disalin admin. Layanan ini dipanggil oleh backend Express, bukan langsung oleh frontend.

Status saat ini: kerangka, pipeline, training, dan draf pesan sudah jalan. Model dilatih pada data dummy, dan hasilnya belum bisa dipakai sebagai klaim performa (lihat bagian "Hasil sementara"). Belum di-deploy.

## Masalah dan pengguna

Pengguna adalah admin Summit Gym. Cara lama: admin mengecek buku catatan secara manual untuk tahu member mana yang hampir jatuh tempo, lalu menebak siapa yang mungkin tidak memperpanjang.

Dua fitur yang dibuat:

1. Label risiko tidak memperpanjang (Rendah/Sedang/Tinggi) dengan skor 0-1, supaya admin tahu member mana yang perlu didahulukan.
2. Draf pesan pengingat (Gemini) yang siap disalin admin. Isi pesan hanya memakai nama, paket, dan tanggal jatuh tempo dari data.

## Arsitektur singkat

```
React (frontend) -> Express (summit-gym-backend) -> FastAPI (repo ini) -> Gemini
```

- Express memanggil layanan ini dengan header `X-API-Key`. Nilainya sama dengan env `AI_SERVICE_API_KEY` di server ini.
- Express mengirim data mentah ringkas (tanggal daftar, tanggal akhir, jumlah perpanjangan, daftar tanggal kunjungan). Fitur dihitung di FastAPI.
- Gemini hanya dipanggil oleh endpoint `generate-reminder`. Nomor telepon dan alamat tidak dikirim ke Gemini.
- Tidak ada CORS karena panggilan antar-server.

## Definisi

Semua definisi ini sementara dan belum final (lihat pertanyaan untuk advisor).

- **Label 1 ("tidak memperpanjang")**: tidak ada periode baru dengan `tanggal_mulai <= tanggal_akhir + 7 hari`.
- **Titik prediksi**: H-7, yaitu `tanggal_akhir - 7 hari`. Fitur hanya memakai data dengan tanggal sebelum titik ini.
- **Akhir data**: maksimum dari `tanggal_kunjungan` dan `tanggal_transaksi` (22 Nov 2026 pada data sekarang). Periode dengan `tanggal_akhir + 7` melewati akhir data tidak bisa diberi label dan dikeluarkan (99 periode, sisa 1.301 periode berlabel).
- **Unit baris**: satu baris per periode langganan. Kunci grup untuk split: `id_membership`.
- **Skor** = P(label 1), yaitu peluang tidak memperpanjang.
- **Ambang label** (dari `models/model_meta.json`): skor < 0,4 Rendah, 0,4 sampai 0,7 Sedang, di atas 0,7 Tinggi. Ambang ini belum ditentukan ulang dari distribusi skor.
- "Hari ini" di serving memakai zona waktu `Asia/Jakarta`, bukan UTC server.

## Fitur

Lima fitur utama, ditambah satu flag:

| Fitur | Arti |
|---|---|
| `kunjungan_30h` | jumlah kunjungan di jendela 30 hari sebelum tanggal acuan |
| `hari_sejak_kunjungan_terakhir` | hari sejak kunjungan terakhir dalam jendela 60 hari; jika tidak ada, diisi 60 |
| `belum_pernah_kunjungan` | flag 1 jika tidak ada kunjungan dalam jendela 60 hari |
| `lama_member_hari` | `tanggal_acuan - tanggal_daftar` |
| `jumlah_perpanjangan` | jumlah periode sebelum periode yang diprediksi |
| `nama_paket` | Gym / Gym+Treadmill (one-hot, `handle_unknown="ignore"`) |

- Jendela: 30 hari untuk frekuensi, 60 hari untuk riwayat kunjungan (recency). Express mengirim kunjungan 60 hari terakhir.
- Semua fitur dihitung oleh satu fungsi `build_features()` di `pipeline/features.py`, dipakai oleh training dan serving, supaya tidak ada training-serving skew.
- Kunjungan pada atau setelah tanggal acuan diabaikan (anti-kebocoran).
- Preprocessing: `SimpleImputer` lalu `StandardScaler` untuk numerik, `OneHotEncoder` untuk paket, dalam satu `sklearn.Pipeline`.

## Kontrak API

Semua respons memakai format backend Express: `{success, message, data}`. `success` berupa string `"true"` atau `"false"`, bukan boolean. Swagger interaktif ada di `/docs`.

Aturan umum:

- `/api/v1/*` wajib header `X-API-Key`. `/health` dan `/docs` tidak perlu.
- Tanpa key atau key salah: HTTP 401. Server tanpa `AI_SERVICE_API_KEY`: HTTP 503 (fail-closed).
- Input salah: HTTP 422 (bisa diganti lewat env `KODE_STATUS_VALIDASI`, misalnya 400 jika backend minta). `message` berisi field pertama yang salah, `data` berisi daftar `{field, pesan}`.
- Error tak terduga: HTTP 500 dengan pesan umum, detail hanya di log.

### GET /health

```json
{
  "success": "true",
  "message": "Layanan AI berjalan",
  "data": {
    "status": "ok",
    "model_version": "random_forest-20261203",
    "model_termuat": true,
    "gemini_terkonfigurasi": false
  }
}
```

### POST /api/v1/predict-renewal-risk

Menerima 1-100 member per panggilan. `tanggal_acuan` opsional (default hari ini WIB).

Request:

```json
{
  "tanggal_acuan": "2026-11-24",
  "members": [
    {
      "id_member": 12,
      "nama_paket": "Gym+Treadmill",
      "tanggal_daftar": "2026-09-01",
      "tanggal_akhir": "2026-12-01",
      "jumlah_perpanjangan": 2,
      "tanggal_kunjungan": ["2026-11-20", "2026-11-18"]
    }
  ]
}
```

Response (nilai skor di bawah hanya contoh bentuk):

```json
{
  "success": "true",
  "message": "Prediksi berhasil",
  "data": {
    "model_version": "random_forest-20261203",
    "tanggal_acuan": "2026-11-24",
    "hasil": [
      {
        "id_member": 12,
        "skor": 0.8,
        "label": "Tinggi",
        "fitur": {
          "kunjungan_30h": 2,
          "hari_sejak_kunjungan_terakhir": 4,
          "belum_pernah_kunjungan": 0,
          "lama_member_hari": 84,
          "jumlah_perpanjangan": 2,
          "nama_paket": "Gym+Treadmill"
        }
      }
    ]
  }
}
```

Validasi: `nama_paket` hanya `Gym` atau `Gym+Treadmill`; tanggal berformat `yyyy-mm-dd`; `tanggal_daftar <= tanggal_akhir`; `tanggal_daftar` dan tanggal kunjungan tidak setelah `tanggal_acuan`; `jumlah_perpanjangan >= 0`.

Contoh 422:

```json
{
  "success": "false",
  "message": "Input tidak valid: members.0.nama_paket - Input should be 'Gym' or 'Gym+Treadmill'",
  "data": [
    { "field": "members.0.nama_paket", "pesan": "Input should be 'Gym' or 'Gym+Treadmill'" }
  ]
}
```

### POST /api/v1/generate-reminder

Request:

```json
{
  "nama": "Budi Santoso",
  "nama_paket": "Gym",
  "tanggal_jatuh_tempo": "2026-12-01",
  "tanggal_acuan": "2026-11-24"
}
```

Response:

```json
{
  "success": "true",
  "message": "Draf pesan berhasil dibuat",
  "data": {
    "draf": "Halo Kak Budi Santoso! ... paket Gym ... 1 Desember 2026 ...",
    "sumber": "gemini",
    "sisa_hari": 7
  }
}
```

Fallback (Gemini gagal, timeout, kuota habis, key salah, atau draf tidak lolos validator) tetap HTTP 200 dengan `sumber: "template"`:

```json
{
  "success": "true",
  "message": "Layanan AI sedang tidak tersedia, memakai template standar",
  "data": { "draf": "Halo Kak Budi Santoso, kami dari Summit Gym ...", "sumber": "template", "sisa_hari": 7 }
}
```

Jika Gemini menjawab tetapi draf tidak lolos validator, `message` adalah "Draf AI tidak lolos validasi, memakai template standar".

`nama` hanya boleh huruf, spasi, titik, apostrof, tanda hubung, maksimal 100 karakter. `tanggal_jatuh_tempo` harus antara 30 hari lalu dan 60 hari ke depan dari `tanggal_acuan`.

## Cara menjalankan

Semua perintah untuk Windows PowerShell, dijalankan dari root repo. Butuh Python 3.12.

Buat dan aktifkan virtual environment:

```powershell
py -3.12 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

Pasang dependensi serving (tanpa TensorFlow):

```powershell
pip install -r requirements.txt
```

Atau dependensi training (serving + TensorFlow + imbalanced-learn):

```powershell
pip install -r requirements-train.txt
```

Salin file `*_clean.csv` dari https://github.com/Asah-A26-CS109/summit-gym-ds ke `data/raw/` (folder ini masuk `.gitignore`). Hanya training dan tes pipeline yang butuh data; menjalankan API tidak.

Salin contoh konfigurasi, lalu isi `AI_SERVICE_API_KEY` (dan `GEMINI_API_KEY` jika mau memakai Gemini asli):

```powershell
Copy-Item .env.example .env
```

Jalankan server (Swagger di http://127.0.0.1:8000/docs):

```powershell
uvicorn app.main:app --reload
```

Jalankan tes (client Gemini di-mock, tidak memakai kuota; tes yang butuh CSV dilewati jika `data/raw/` kosong):

```powershell
python -m pytest -q
```

Latih dan evaluasi semua model (menghasilkan `models/model.pkl`, `models/model_meta.json`, `reports/comparison.csv` dan `.md`):

```powershell
python -m training.train
```

Tanpa Neural Network (lebih cepat, tidak butuh TensorFlow):

```powershell
python -m training.train --tanpa-nn
```

Uji manual draf pesan untuk 10 member ke Gemini asli. Ini memakai kuota Gemini dan butuh `GEMINI_API_KEY` di `.env`. Hasil disimpan di `reports/coba_reminder.md`:

```powershell
python -m scripts.coba_reminder
```

Koleksi Bruno ada di folder `bruno/` (buka sebagai collection di Bruno, pilih environment `local`). Isinya: health, predict (valid, invalid, tanpa key), reminder (valid, invalid, tanpa key).

GitHub Actions (`.github/workflows/test.yml`) menjalankan `pytest` di setiap push dan pull request, memakai `requirements.txt` saja.

## Deploy

Status: **belum di-deploy.**

- `Dockerfile` ditujukan untuk Hugging Face Spaces (Docker, port 7860) atau Render (port dari env `PORT`; default 7860).
- Env var yang diset sebagai secret di platform: `AI_SERVICE_API_KEY`, `GEMINI_API_KEY`. Opsional: `GEMINI_MODEL` (default `gemini-2.5-flash`), `GEMINI_TIMEOUT_DETIK` (default 8), `KODE_STATUS_VALIDASI` (default 422). Jangan commit `.env`.
- Image serving tidak berisi TensorFlow. Karena model terpilih adalah Random Forest, ini cukup. Jika nanti Neural Network yang terpilih (`models/model.keras`), aktifkan baris `tensorflow-cpu` di `Dockerfile`.
- `models/` ikut disalin ke image, jadi model harus sudah ada di repo atau di-build sebelum deploy.
- Free tier bisa tidur saat tidak dipakai, sehingga request pertama lambat (bisa 30-60 detik). Panggil `/health` sebelum demo untuk membangunkan server.
- URL, contoh request, dan API key dikirim ke tim FS lewat jalur privat, bukan lewat repo.

## Hasil sementara

Sumber: `reports/comparison.md` (dilatih 2026-12-03, seed 42, hash data `3351a46704ef30ca`). Data dummy: 1.301 periode berlabel (latih 1.035, uji 266, dipisah per member), proporsi label 1 sebesar 0,699. Karena kelas positif adalah mayoritas, baseline mayoritas sudah memberi F1 kelas 1 sekitar 0,82, jadi metrik yang dipakai adalah F1 macro, PR-AUC (baseline = 0,699), dan ROC-AUC (baseline = 0,5).

Cross-validation 5-fold di data latih (`StratifiedGroupKFold` per member), rata-rata:

| Model | F1 macro | PR-AUC | ROC-AUC |
|---|---|---|---|
| baseline_mayoritas | 0,413 | 0,703 | 0,500 |
| baseline_aturan (`jumlah_perpanjangan >= 1` berarti tidak memperpanjang) | 0,413 | 0,822 | 0,700 |
| logistic_regression | 0,577 | 0,875 | 0,705 |
| random_forest | 0,614 | 0,873 | 0,695 |
| neural_network | 0,577 | 0,877 | 0,704 |
| **random_forest, data uji 20% (dievaluasi sekali)** | 0,597 | 0,880 | 0,724 |

Pada data uji, random forest memberi precision kelas 1 sebesar 0,847 dan recall 0,514.

**Model terpilih: `random_forest`** (`max_depth=None`, `min_samples_leaf=5`), dipilih dari F1 macro rata-rata CV. Data uji hanya dievaluasi sekali di akhir. `models/model.pkl` adalah random forest ini (versi `random_forest-20261203`). Penanganan ketidakseimbangan kelas: `class_weight="balanced"` pada random forest, dan varian SMOTE untuk LR (hasilnya hampir sama, ada di `reports/comparison.md`).

### Temuan utama

Model hanya mengalahkan baseline mayoritas karena artefak generator data, bukan karena membaca perilaku member.

- Di data dummy, member memperpanjang paling banyak satu kali. Akibatnya setiap periode ke-2 pasti berlabel 1 (369 dari 369). Periode ke-1: 58% berlabel 1 (932 baris).
- `jumlah_perpanjangan` dan `lama_member_hari` menjadi proxy untuk "ini periode ke berapa".
- `kunjungan_30h` juga menjadi proxy: jendela 30 hari periode pertama mencakup hari sebelum member mendaftar, sehingga rata-ratanya 11,7 (periode ke-1) lawan 15,2 (periode ke-2).
- Ablation tanpa `jumlah_perpanjangan` dan `lama_member_hari` masih memberi ROC-AUC sekitar 0,67-0,70 karena `kunjungan_30h`.
- Uji penentu, hanya periode pertama: ROC-AUC semua model sekitar 0,45-0,50 (baseline 0,5). Artinya tidak ada sinyal perilaku.
- Tes label diacak: ROC-AUC turun ke sekitar 0,5 (0,49-0,55), jadi pipeline tidak bocor.
- LR dan NN dengan precision 1,0 dan recall sekitar 0,40 praktis hanya menandai periode ke-2.

Kesimpulan: angka di atas adalah bukti tentang data, bukan performa model. Aturan pemilihan model (F1 macro CV, test set dipakai sekali) dan pipeline sudah siap dipakai ulang saat data hasil regenerasi datang. Model sekarang tidak boleh dianggap bisa memprediksi perilaku member.

## Draf pesan

Prompt (`app/services/prompt.py`):

- Tanggal diformat di Python ("1 Desember 2026") dan `sisa_hari` dihitung di server. Gemini tidak menghitung apa pun.
- Instruksi sistem: gaya sopan dan santai, 2-4 kalimat, sapaan "Kak" + nama lengkap; dilarang menyebut promo, diskon, harga, nominal, persentase, jam buka, alamat, nomor telepon, tautan; tidak boleh menulis angka selain tanggal dan sisa hari; hanya memakai isi blok DATA MEMBER. Ada beberapa contoh few-shot.
- Data member ada di blok terpisah dan diperlakukan sebagai data, bukan instruksi. Field `nama` divalidasi polanya untuk menahan prompt injection.
- Gemini: model dari env `GEMINI_MODEL`, timeout 8 detik (bisa diubah), satu kali coba ulang untuk timeout/error server, temperature 0,4.

Validator (`app/services/validator.py`) memeriksa:

- nama, frasa "paket <nama paket>", dan tanggal jatuh tempo terformat muncul persis (tidak peka huruf besar/kecil);
- paket Gym tidak menyebut treadmill;
- tidak ada kata terlarang (promo, diskon, gratis, potongan, cashback, harga, biaya, Rp, dan sejenisnya), persentase, atau tautan;
- tidak ada angka selain tanggal jatuh tempo dan sisa hari;
- panjang maksimal 500 karakter.

Fallback: template statis (`app/services/templates.py`) dipakai jika Gemini tidak dikonfigurasi, timeout, kuota habis (429), key salah (401/403), atau draf tidak lolos validator. Alasan dicatat di log tanpa data pribadi.

Hasil `scripts/coba_reminder.py` (`reports/coba_reminder.md`): 10 member, **10/10 lolos validator**. Perlu dicatat, run ini belum memakai Gemini asli: `GEMINI_API_KEY` belum diset, jadi semua 10 draf berasal dari template (`gemini_tidak_dikonfigurasi`). Uji dengan Gemini asli masih belum dilakukan.

## Keterbatasan data dummy

- Perpanjangan maksimal satu kali, sehingga periode ke-2 selalu berlabel 1 (369/369).
- Perilaku kunjungan tidak membedakan label pada periode pertama (rata-rata kunjungan 11,71 vs 11,77, recency 1,88 vs 1,75 hari).
- Hanya dua paket (Gym 1 bulan dan Gym+Treadmill 1 bulan), durasi periode selalu 28-31 hari.
- Perpanjangan selalu tersambung langsung (`tanggal_akhir + 1`), tidak ada yang terlambat atau kembali setelah berbulan-bulan, sehingga batas 7 hari belum bermakna.
- Transaksi membership semuanya `Lunas` dan bertanggal sama dengan `tanggal_mulai`; status dan metode bayar belum informatif.
- Jendela 30 hari periode pertama mencampur hari sebelum member mendaftar.
- Hanya 1.000 member dan 1.400 periode; akhir data 22 Nov 2026, 79 periode berakhir setelah tanggal itu.
- Fitur opsional (durasi sesi, tren kunjungan, pembelian produk) belum dikerjakan.

## Pertanyaan untuk advisor

Urut dari yang paling menghambat.

1. Data sekarang hanya punya sinyal dari artefak (periode ke-2 selalu berhenti). Apakah cukup melaporkan ablation dan menunggu data baru, atau perlu langkah lain? Kalau metrik tetap dekat baseline, apakah penilaian berfokus pada proses dan kejujuran evaluasi?
2. Fitur `kunjungan_30h` pada periode pertama tercampur hari sebelum daftar. Apakah dinormalisasi per hari aktif (kunjungan / hari aktif dalam 30 hari), dan apakah evaluasi utama sebaiknya per periode pertama saja sampai data baru datang?
3. Model dummy sekarang memberi skor Tinggi hampir pasti untuk member periode ke-2; apakah label risiko disembunyikan di UI sampai model dilatih ulang dengan data baru?
4. Metrik utama pemilihan model, jika kelas positif adalah mayoritas: F1 kelas 1, macro-F1, recall, atau PR-AUC?
5. Apakah label (7 hari) dan titik prediksi (H-7) sudah tepat? Di aplikasi, admin bisa membuka halaman kapan saja. Pilihannya: prediksi hanya ditampilkan di jendela H-7 sampai H-0, atau training memakai beberapa snapshot (misalnya H-14, H-7, H-3)?
6. Split per grup member (stratified) atau split waktu (latih sampai bulan X, uji setelahnya)?
7. Ambang skor untuk Rendah/Sedang/Tinggi: tetap, berdasarkan kuantil, atau berdasarkan kalibrasi?
8. Arsitektur NN yang cukup untuk data tabular kecil, dan seberapa jauh tuning pada data dummy.
9. Apakah boleh mengirim nama member ke Gemini free tier (data bisa dipakai Google) jika nanti memakai data asli?
10. Nada pesan dibedakan per tingkat risiko? Harga paket boleh disebut di pesan?

## Pertanyaan untuk tim FS

0. Koordinasi keamanan (mendesak): file `.env` backend ter-commit di repo publik `summit-gym-backend` dan memuat kredensial Supabase service role. Mohon rotasi service role key di Supabase, lalu hapus `.env` dari repo termasuk dari riwayat git (menghapus file saja tidak cukup), dan pastikan `.env` ada di `.gitignore`.
1. Setuju dengan kontrak di atas (Express mengirim data mentah ringkas dan daftar member)? Atau lebih suka kirim `id_member` saja?
2. Kode error untuk payload salah: 422 atau 400? Apakah `success` tetap string?
3. Mekanisme auth: `X-API-Key` dari env, setuju?
4. Timeout Express ke FastAPI: cold start free tier bisa 30-60 detik. Perlu indikator loading dan timeout yang cukup.
5. Kapan Express butuh endpoint online untuk integrasi? (Usulan: dummy online Jumat 4 Des.)

## Pertanyaan untuk tim DS

1. Untuk data hasil regenerasi: izinkan lebih dari satu perpanjangan, dan buat peluang perpanjangan bergantung pada tingkat keaktifan (kunjungan menurun sebelum berhenti, jeda kunjungan lebih panjang, dan sebagainya).
2. Tambahkan variasi jeda perpanjangan (terlambat beberapa hari, kembali setelah berbulan-bulan) supaya batas 7 hari bermakna.
3. Apakah `tanggal_akhir` memang inklusif dan `id_paket` di `kunjungan` memang kosong untuk member?
4. Perkiraan tanggal data baru siap, dan apakah skemanya tetap sama.

## Struktur repo

```
summit-gym-ai/
├── app/
│   ├── main.py            # FastAPI, exception handler, /health
│   ├── config.py          # pengaturan dari env, zona waktu WIB
│   ├── deps.py            # cek X-API-Key, dependency model dan Gemini
│   ├── responses.py       # format {success, message, data}
│   ├── schemas.py         # skema request/response
│   ├── routers/           # predict.py, reminder.py
│   └── services/          # gemini, prompt, validator, templates, model
├── pipeline/              # load, checks, label, features (build_features)
├── training/              # train, models, evaluate
├── scripts/coba_reminder.py
├── models/                # model.pkl + model_meta.json
├── reports/               # comparison.csv/.md, coba_reminder.md
├── tests/
├── bruno/
├── data/raw/              # CSV (tidak di-commit)
├── .github/workflows/test.yml
├── Dockerfile
├── .env.example
├── requirements.txt       # serving
├── requirements-train.txt # training (+ TensorFlow)
└── PLAN.md
```
