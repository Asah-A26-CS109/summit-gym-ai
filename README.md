# Summit Gym AI

Layanan AI berbasis FastAPI untuk capstone Asah 2026, tim A26-CS109, UMKM Summit Gym. Layanan ini punya dua fungsi: memberi label risiko member tidak memperpanjang membership (Rendah/Sedang/Tinggi beserta skor 0-1), dan membuat draf pesan pengingat perpanjangan lewat Gemini yang siap disalin admin. Layanan ini dipanggil oleh backend Express, bukan langsung oleh frontend.

Status saat ini: kerangka, pipeline, training, dan draf pesan sudah jalan. Model dilatih pada data dummy, dan hasilnya belum bisa dipakai sebagai klaim performa (lihat bagian "Hasil sementara"). Sudah di-deploy di SnapDeploy (lihat bagian "Deploy").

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

Semua definisi ini sementara dan belum final.

- **Label 1 ("tidak memperpanjang")**: tidak ada periode baru dengan `tanggal_mulai <= tanggal_akhir + 7 hari`.
- **Titik prediksi**: H-7, yaitu `tanggal_akhir - 7 hari`. Fitur hanya memakai data dengan tanggal sebelum titik ini.
- **Akhir data**: maksimum dari `tanggal_kunjungan` dan `tanggal_transaksi` (22 Nov 2026 pada data sekarang). Periode dengan `tanggal_akhir + 7` melewati akhir data tidak bisa diberi label dan dikeluarkan (99 periode, sisa 1.301 periode berlabel).
- **Unit baris**: satu baris per periode langganan. Kunci grup untuk split: `id_membership`.
- **Skor** = P(label 1), yaitu peluang tidak memperpanjang.
- **Ambang label** (dari `models/model_meta.json`): skor < 0,4 Rendah, 0,4 sampai 0,7 Sedang, di atas 0,7 Tinggi. Ambang ini belum ditentukan ulang dari distribusi skor.
- "Hari ini" di serving memakai zona waktu `Asia/Jakarta`, bukan UTC server.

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
    "model_version": "random_forest-20261212",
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
    "model_version": "random_forest-20261212",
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
          "frekuensi_10h_terakhir": 0.7,
          "tren_kunjungan": -1.4,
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

Data diambil dari repo tim DS https://github.com/Asah-A26-CS109/summit-gym-ds (folder ini masuk `.gitignore`, tidak di-commit):

- `data_raw_v2/data.zip` berisi 9 file `*_clean.csv` (data V2). Ekstrak ke `data/raw/`. Jangan campur dengan file versi lama di folder yang sama: `_clean.csv` dibaca lebih dulu daripada `_clean_v2.csv`. File dari repo DS diawali BOM (hasil ekspor Excel); loader membacanya dengan `utf-8-sig`, jadi tidak perlu diubah.
- `labeling_spliting/data.zip` berisi `train.csv` dan `test.csv`, split resmi tim DS (StratifiedGroupKFold 5-fold, seed 42, fold pertama sebagai uji). Ekstrak keduanya ke `data/split/`. Training memakai split ini dan berhenti dengan error jika id_riwayat atau labelnya tidak cocok dengan label pipeline. Jika `data/split/` kosong, training membuat split sendiri dengan metode yang sama (urutan baris berbeda, jadi hasil splitnya juga berbeda).

Hanya training, tes pipeline, dan `scripts/coba_reminder.py` yang butuh data; menjalankan API tidak.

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

Uji akhir sesuai Rencana Pengujian project plan (model asli, input salah, kegagalan Gemini; tidak memakai kuota Gemini). Hasil disimpan di `reports/uji_akhir.md`:

```powershell
python -m scripts.uji_akhir
```

Koleksi Bruno ada di folder `bruno/` (buka sebagai collection di Bruno, pilih environment `local`). Isinya: health, predict (valid, invalid, tanpa key), reminder (valid, invalid, tanpa key).

GitHub Actions (`.github/workflows/test.yml`) menjalankan `pytest` di setiap push dan pull request, memakai `requirements.txt` saja.

## Deploy

Status: **sudah di-deploy di [SnapDeploy](https://snapdeploy.dev)** (17 Des 2026, branch `main`). URL dan API key dikirim ke tim FS lewat jalur privat, bukan lewat repo.

Pengecekan setelah deploy: `/health` mengembalikan `"model_termuat": true` dan `"gemini_terkonfigurasi": true`, `/docs` bisa dibuka, request tanpa `X-API-Key` ditolak 401, `predict-renewal-risk` memberi hasil yang sama dengan lokal, dan `generate-reminder` menghasilkan draf dengan `"sumber": "gemini"`.

Kenapa SnapDeploy: Render sekarang meminta kartu kredit, dan Docker di Hugging Face Spaces berbayar. Free tier SnapDeploy tidak meminta kartu: 512 MB RAM, 0,25 vCPU, 100 jam aktif per bulan. `render.yaml` tetap disimpan sebagai alternatif.

Langkah deploy (atau deploy ulang di akun lain):

1. Login ke SnapDeploy dengan **Sign in with GitHub**, lalu **Deploy → Connect GitHub** dan pilih repo ini, branch `main`. Repo milik organisasi baru muncul setelah admin organisasi menyetujui aplikasi SnapDeploy di **Settings → Third-party access**; alternatifnya, deploy dari fork pribadi.
2. Di **Advanced options**, biarkan Root Directory, Dockerfile Path, Build Context, dan Start Command kosong (SnapDeploy mem-build `Dockerfile` apa adanya). Isi **Port** dengan `7860`, sama dengan `EXPOSE` di `Dockerfile`. Tanpa ini SnapDeploy mengira FastAPI berjalan di port 8000.
3. Di **Environment Variables**, isi `AI_SERVICE_API_KEY` (string acak panjang, sama dengan yang disimpan Express) dan `GEMINI_API_KEY` (dari Google AI Studio). Isi nilainya tanpa tanda petik.
4. Tunggu build selesai (sekitar 2-4 menit), lalu buka `https://<nama-container>.containers.snapdeploy.app/health`. Respons harus `"model_termuat": true` dan `"gemini_terkonfigurasi": true`. Alamat `/` memang mengembalikan 404 karena tidak ada halaman di sana.
5. Kirim URL dan `AI_SERVICE_API_KEY` ke tim FS lewat jalur privat. Swagger UI ada di `/docs`.

Setiap push ke `main` otomatis di-deploy ulang. Batas free tier 5 deploy per 12 jam, dan build yang gagal ikut dihitung.

Membuat `AI_SERVICE_API_KEY` di PowerShell:

```powershell
$b = New-Object byte[] 32; [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); ($b | ForEach-Object { $_.ToString('x2') }) -join ''
```

Catatan:

- **Container tidur setelah 15 menit tanpa trafik, dan hanya bangun lewat kunjungan browser (sekitar 60-90 detik).** Request dari Express tidak membangunkannya. Buka `/health` di browser sebelum demo atau sebelum admin memakai fitur AI. Express sebaiknya menampilkan pesan yang jelas jika layanan AI tidak merespons.
- Env var opsional: `GEMINI_MODEL` (default `gemini-3.5-flash-lite`; model 2.5 hanya tersedia untuk akun yang pernah memakainya), `GEMINI_THINKING_LEVEL` (default `low`; kosongkan untuk model 2.x), `GEMINI_TIMEOUT_DETIK` (default 10, minimal 10 karena Gemini menolak batas waktu lebih pendek), `KODE_STATUS_VALIDASI` (default 422). Jangan commit `.env`.
- `Dockerfile` membaca port dari env `PORT` (default 7860), jadi bisa dipakai juga di Render atau platform Docker lain.
- Image serving tidak berisi TensorFlow. Karena model terpilih adalah Random Forest, ini cukup. Jika nanti Neural Network yang terpilih (`models/model.keras`), aktifkan baris `tensorflow-cpu` di `Dockerfile`.
- `models/` ikut disalin ke image, jadi model harus sudah ada di repo sebelum deploy.

## Hasil sementara

Sumber: `reports/comparison.md` (dilatih 2026-12-12, seed 42, data V2 `*_clean_v2.csv`, hash `e20957210fceea82`). Data dummy: 2.902 periode berlabel, dibagi memakai split resmi tim DS (latih 2.323, uji 579, per member, tanpa member yang tumpang tindih). Label pipeline ini identik dengan `label_churn` tim DS pada ke-2.902 periode, proporsi label 1 (tidak memperpanjang) 0,346. Kelas positif adalah minoritas, jadi metrik yang dipakai: F1 macro (pemilihan model), F1 weighted (saran advisor), PR-AUC (baseline = 0,346), dan ROC-AUC (baseline = 0,5).

Cross-validation 5-fold di data latih (`StratifiedGroupKFold` per member), rata-rata:

| Model | F1 macro | PR-AUC | ROC-AUC |
|---|---|---|---|
| baseline_mayoritas | 0,395 | 0,346 | 0,500 |
| baseline_aturan (tingkat churn per jumlah kunjungan 30 hari) | 0,681 | 0,606 | 0,756 |
| logistic_regression | 0,685 | 0,650 | 0,767 |
| logistic_regression_smote | 0,683 | 0,651 | 0,767 |
| random_forest | 0,693 | 0,636 | 0,759 |
| neural_network | 0,671 | 0,634 | 0,758 |
| isolation_forest (anomaly detection, pembanding, tanpa label) | 0,483 | 0,369 | 0,474 |
| **random_forest, data uji DS (dievaluasi sekali)** | 0,699 | 0,644 | 0,784 |

Pada data uji, random forest memberi precision kelas 1 sebesar 0,573, recall 0,701, dan F1 weighted 0,720 (CV: 0,716; baseline mayoritas 0,516).

Di data uji, aturan satu fitur (`baseline_aturan`) sedikit lebih tinggi dari random forest pada F1 macro (0,709 vs 0,699), sedangkan ROC-AUC-nya lebih rendah (0,778 vs 0,784). Selisih ini masih di dalam simpangan antar-fold CV (±0,02), jadi kedua model praktis setara. Ini konsisten dengan temuan bahwa tingkat keaktifan adalah sinyal utama di data dummy. Model dipilih dari CV, bukan dari data uji, supaya data uji tetap bersih.

**Model terpilih: `random_forest`** (`max_depth=4`, `min_samples_leaf=20`), dipilih dari F1 macro rata-rata CV. Data uji hanya dievaluasi sekali di akhir. `models/model.pkl` adalah random forest ini (versi `random_forest-20261212`). Ketidakseimbangan kelas ditangani dengan `class_weight="balanced"`; varian SMOTE untuk LR hasilnya hampir sama, sesuai saran advisor bahwa oversampling belum tentu membantu.

### File model

Model terpilih ada di repo (`models/model.pkl` dan `models/model_meta.json`) dan salinannya di Google Drive: https://drive.google.com/drive/folders/1a59am9bCVfURNbzt5m-uV2Xv1RnfDGUZ

- `model.pkl`: `sklearn.Pipeline` (preprocessing + Random Forest), dimuat dengan `joblib.load`. Versi `random_forest-20261212`, 800.267 byte, SHA-256 `181fdf505a16455e1b000fd1a16d74081f77968ac9bcaeaa718b4cb17cd5ef18`.
- `model_meta.json`: daftar fitur, ambang label, metrik CV dan data uji, tanggal latih.
- Untuk memakai model dari Drive, unduh kedua file ke folder `models/` lalu jalankan server seperti biasa. Versi scikit-learn harus sama dengan `requirements.txt` (1.6.1).

### Penanganan ketidakseimbangan kelas

Proporsi kelas: 34,6% tidak memperpanjang vs 65,4% memperpanjang (sekitar 1 : 2), jadi data tidak seimbang. Pengaruh tiap penanganan (CV 5-fold, data latih; `reports/comparison.md` bagian 4c):

| Konfigurasi | Precision 1 | Recall 1 | F1 kelas 1 | F1 macro | F1 weighted | ROC-AUC |
|---|---|---|---|---|---|---|
| LR tanpa penanganan | 0,647 | 0,476 | 0,548 | 0,677 | 0,717 | 0,767 |
| LR `class_weight="balanced"` | 0,549 | 0,715 | 0,621 | 0,684 | 0,704 | 0,767 |
| LR SMOTE (di dalam fold latih) | 0,547 | 0,716 | 0,620 | 0,683 | 0,702 | 0,767 |
| RF tanpa penanganan | 0,621 | 0,461 | 0,528 | 0,662 | 0,703 | 0,735 |
| RF `class_weight="balanced"` | 0,557 | 0,604 | 0,579 | 0,670 | 0,698 | 0,735 |

- Tanpa penanganan, model lebih jarang menandai member berisiko: recall kelas 1 hanya 0,46-0,48, jadi lebih dari separuh member yang akan berhenti terlewat.
- `class_weight="balanced"` menaikkan recall ke 0,60-0,72 dan F1 kelas 1 naik sekitar 0,05-0,07. Precision turun, tetapi bagi admin, melewatkan member berisiko lebih mahal daripada mengirim pengingat yang ternyata tidak perlu.
- SMOTE memberi hasil hampir sama dengan `class_weight`, sesuai catatan advisor bahwa oversampling belum tentu membantu. Karena lebih sederhana, model final memakai `class_weight`.
- ROC-AUC dan PR-AUC tidak berubah, karena penanganan ini hanya menggeser ambang keputusan, bukan urutan skor.

### Tuning hyperparameter

`GridSearchCV` di dalam CV (data latih saja, metrik `f1_macro`):

| Model | Grid | Terbaik | Sebelum → sesudah (F1 macro / ROC-AUC) |
|---|---|---|---|
| Random Forest | `max_depth` ∈ {None, 4, 8}, `min_samples_leaf` ∈ {1, 5, 20} | `max_depth=4`, `min_samples_leaf=20` | 0,670 → 0,693 / 0,735 → 0,759 |
| Logistic Regression | `C` ∈ {0,01; 0,1; 1; 10} | `C=10` | 0,684 → 0,685 / 0,767 → 0,767 |

Pada Random Forest, membatasi kedalaman pohon mengurangi overfitting dan memberi kenaikan terbesar. Pada Logistic Regression, regularisasi hampir tidak berpengaruh karena modelnya sudah sederhana.

### Pembanding anomaly detection (saran advisor)

Advisor menyarankan mencoba pendekatan anomaly detection: member yang tidak memperpanjang dianggap anomali. Isolation Forest dilatih tanpa label pada semua periode latih, dan label hanya dipakai untuk menentukan ambang (proporsi yang ditandai = 34,6%). Hasilnya ROC-AUC 0,47 (CV) dan 0,44 (data uji), tidak lebih baik dari tebakan acak. Penyebabnya, pola yang "tidak biasa" di data justru milik member yang sangat aktif dan sudah lama berlangganan (kelompok yang memperpanjang), bukan member yang berhenti. Member yang berhenti tidak langka (sekitar 1 dari 3), jadi tidak cocok diperlakukan sebagai anomali. Karena itu, model utama tetap supervised.

### Temuan utama

- **Ada sinyal perilaku.** Hanya periode pertama (semua member belum pernah memperpanjang): ROC-AUC 0,71-0,73 (data V1: 0,45-0,50).
- **Tidak ada kebocoran.** Tes label diacak: ROC-AUC turun ke 0,50-0,53.
- **Tidak bergantung pada artefak.** Tanpa `jumlah_perpanjangan` dan `lama_member_hari`, ROC-AUC tetap sekitar 0,76.
- **Tingkat keaktifan adalah sinyal utama.** Aturan satu fitur (jumlah kunjungan 30 hari) sudah memberi ROC-AUC 0,756 (CV); model ML hanya sedikit lebih baik, dan di data uji setara. Generator data menentukan peluang perpanjangan terutama dari tingkat keaktifan.
- **Fitur tren menyumbang kecil** (ROC-AUC CV +0,004, masih dalam simpangan antar-fold). Rata-rata `tren_kunjungan` hampir sama untuk kedua label (sekitar −0,2). Penyebabnya, penurunan aktivitas di data V2 sengaja dibuat sebagai faktor risiko, bukan penentu: menurut tim DS, 911 periode mengalami penurunan 40-80% dari aktivitas normal masing-masing member, mulai H-21..H-14. Penurunan ada pada 39,2% churner dan 23,5% member yang memperpanjang, dan peluang churn naik dari 29,6% ke 46,9%. Selisih sebesar itu hanya memberi sinyal tambahan yang kecil.
- Churn turun seiring jumlah perpanjangan: 47,6% di periode pertama, 41% di periode kedua, sampai sekitar 18% setelah 5 kali.

Kesimpulan: pipeline dan model siap dipakai. Angka di atas mencerminkan aturan generator data dummy, bukan performa pada data asli.

## Draf pesan

Prompt (`app/services/prompt.py`):

- Tanggal diformat di Python ("1 Desember 2026") dan `sisa_hari` dihitung di server. Gemini tidak menghitung apa pun.
- Instruksi sistem: gaya sopan dan santai, 2-4 kalimat, sapaan "Kak" + nama lengkap; dilarang menyebut promo, diskon, harga, nominal, persentase, jam buka, alamat, nomor telepon, tautan; tidak boleh menulis angka selain tanggal dan sisa hari; hanya memakai isi blok DATA MEMBER. Ada beberapa contoh few-shot.
- Data member ada di blok terpisah dan diperlakukan sebagai data, bukan instruksi. Field `nama` divalidasi polanya untuk menahan prompt injection.
- Gemini: model dari env `GEMINI_MODEL` (default `gemini-3.5-flash-lite`), `thinking_level` rendah, timeout 10 detik (bisa dinaikkan; nilai di bawah 10 otomatis dinaikkan ke 10 karena Gemini menolaknya dengan HTTP 400), retry bawaan SDK dimatikan dan diganti satu kali coba ulang untuk timeout/error server (kuota habis langsung ke template), temperature 0,4, `max_output_tokens` 1024 karena token thinking ikut terhitung.

Validator (`app/services/validator.py`) memeriksa:

- nama, frasa "paket <nama paket>", dan tanggal jatuh tempo terformat muncul persis (tidak peka huruf besar/kecil);
- paket Gym tidak menyebut treadmill;
- tidak ada kata terlarang (promo, diskon, gratis, potongan, cashback, harga, biaya, Rp, dan sejenisnya), persentase, atau tautan;
- tidak ada angka selain tanggal jatuh tempo dan sisa hari;
- panjang maksimal 500 karakter.

Fallback: template statis (`app/services/templates.py`) dipakai jika Gemini tidak dikonfigurasi, timeout, kuota habis (429), key salah (401/403), atau draf tidak lolos validator. Alasan dicatat di log tanpa data pribadi.

Hasil `scripts/coba_reminder.py` (`reports/coba_reminder.md`, dijalankan 17 Des 2026 setelah perbaikan timeout): 10 member dummy dengan paket, tanggal jatuh tempo, dan sisa hari (0, 1, 3, 5, 7) berbeda. **10/10 draf dibuat oleh Gemini asli (`gemini-3.5-flash-lite`) dan 10/10 lolos validator**: nama, paket, dan tanggal sesuai data, tanpa promo, harga, atau tautan. `generate-reminder` di server SnapDeploy juga sudah diuji dan menghasilkan draf dari Gemini. Draf memakai emoji (💪, 😊), yang diizinkan validator.

## Pengujian

Ringkasan hasil uji sesuai Rencana Pengujian di project plan:

| Fitur yang diuji | Cara menguji | Hasil |
|---|---|---|
| Evaluasi model | Model terpilih dievaluasi sekali pada data uji resmi DS (20%, 579 periode) | F1 macro 0,699, precision kelas 1 0,573, recall kelas 1 0,701, F1 weighted 0,720 (lihat "Hasil sementara") |
| Prediksi risiko, input valid | `scripts/uji_akhir.py`: 2 member (aktif dan tanpa kunjungan) | HTTP 200, skor 0-1 dan label Rendah/Sedang/Tinggi |
| Prediksi risiko, input salah | Field wajib hilang, nilai negatif, tipe salah, paket di luar pilihan, format tanggal salah, tanpa API key | HTTP 422 dengan nama field yang salah (401 tanpa key); `/health` tetap 200 |
| Draf pesan pengingat | `scripts/coba_reminder.py`: 10 member dummy, Gemini asli | 10/10 dari Gemini, 10/10 lolos validator |
| Kegagalan Gemini | `scripts/uji_akhir.py`: API key salah (panggilan asli), timeout, kuota habis, draf mengarang diskon dan harga (disimulasikan) | HTTP 200 dengan `sumber: "template"` dan pesan "Layanan AI sedang tidak tersedia" atau "Draf AI tidak lolos validasi" |
| Deploy | `/health`, `/docs`, kedua endpoint di server SnapDeploy | Model termuat, Gemini terkonfigurasi, tanpa key 401, hasil sama dengan lokal |
| Unit dan integrasi | `pytest` (juga di GitHub Actions) | 107 tes lulus dengan data DS; 104 lulus dan 3 dilewati tanpa data |

Hasil lengkap: `reports/uji_akhir.md`, `reports/coba_reminder.md`, `reports/comparison.md`.

Integrasi dengan backend: repo `summit-gym-backend` memanggil kedua endpoint dari `src/services/ai/controllers/ai-controllers.js` (env `AI_SERVICE_URL` dan `AI_SERVICE_KEY`, timeout 30 detik). Hasil prediksi disimpan di kolom `risiko_ai` tabel `membership`. Isi `AI_SERVICE_KEY` di backend harus sama dengan `AI_SERVICE_API_KEY` di layanan ini.

## Sumber data dan library

Data:

- **Dataset dummy (simulasi) buatan tim DS A26-CS109**, https://github.com/Asah-A26-CS109/summit-gym-ds. Summit Gym hanya memberikan struktur kolom pencatatan member, tanpa isi data, sehingga isinya dibuat oleh tim DS mengikuti struktur itu dan parameter V2 (`data_raw_v2/Data_Parameters_Summit_Gym_V2.txt`). Label `label_churn` dan split latih/uji juga dari tim DS. Data ini bukan data asli UMKM; lihat "Keterbatasan data dummy".
- Tidak ada dataset publik atau model pretrained yang dipakai. Semua model dilatih sendiri dari data di atas.

Layanan dan library (versi di `requirements.txt` dan `requirements-train.txt`):

| Nama | Dipakai untuk | Sumber |
|---|---|---|
| Google Gemini API (`google-genai`, model `gemini-3.5-flash-lite`) | Draf pesan pengingat | https://ai.google.dev |
| FastAPI, Uvicorn, Pydantic, pydantic-settings | REST API, validasi input, konfigurasi | https://fastapi.tiangolo.com |
| scikit-learn | Preprocessing, Logistic Regression, Random Forest, Isolation Forest, evaluasi, GridSearchCV | https://scikit-learn.org |
| imbalanced-learn | SMOTE (pembanding) | https://imbalanced-learn.org |
| TensorFlow / Keras | Neural Network pembanding | https://www.tensorflow.org |
| pandas, NumPy | Pengolahan data dan fitur | https://pandas.pydata.org, https://numpy.org |
| joblib | Menyimpan dan memuat model | https://joblib.readthedocs.io |
| pytest, httpx | Pengujian | https://pytest.org |
| SnapDeploy | Hosting layanan AI (free tier) | https://snapdeploy.dev |

## Keterbatasan data dummy

Data V2 (`*_clean_v2.csv`) lolos semua pengecekan otomatis dan sesuai dengan parameter V2 tim DS: jeda perpanjangan H+1-2 70% / H+3-7 30%, reaktivasi H+8-H+58 dengan sebaran 50/35/15, kolom `jenis_periode` konsisten, ganti paket 9,6%, satu transaksi lunas per periode. Data V1 tidak dipakai lagi. Keterbatasan yang tersisa:

- Penurunan aktivitas menjelang jatuh tempo hanya faktor risiko sedang (churn 46,9% bila menurun vs 29,6% bila tidak), sehingga pembeda utama tetap tingkat keaktifan sejak awal periode. Ini disengaja tim DS agar penurunan tidak otomatis berarti churn.
- Hanya dua paket bulanan (Gym dan Gym+Treadmill), durasi periode 28-31 hari.
- Transaksi membership semuanya lunas dan bertanggal sama dengan `tanggal_mulai`, jadi status dan metode bayar belum informatif.
- `tren_kunjungan` untuk periode reaktivasi bisa tercampur jeda sebelum reaktivasi, karena API hanya menerima `tanggal_daftar` (211 dari 3.109 periode).
- Akhir data 22 Nov 2026; periode yang berakhir setelah 15 Nov 2026 belum punya label.
- Fitur opsional (durasi sesi, pembelian produk) belum dikerjakan.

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
├── scripts/             # coba_reminder.py, uji_akhir.py
├── models/                # model.pkl + model_meta.json
├── reports/               # comparison.csv/.md, coba_reminder.md, uji_akhir.md
├── tests/
├── bruno/
├── data/raw/              # CSV clean V2 dari tim DS (tidak di-commit)
├── data/split/            # train.csv/test.csv split resmi DS (tidak di-commit)
├── .github/workflows/test.yml
├── Dockerfile
├── .env.example
├── requirements.txt       # serving
└── requirements-train.txt # training (+ TensorFlow)
```
