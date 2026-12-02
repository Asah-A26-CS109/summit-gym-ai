# Summit Gym AI — Handoff untuk Claude Code (v2)

Repo layanan AI (FastAPI) untuk capstone Asah 2026, tim A26-CS109, UMKM Summit Gym.
Penanggung jawab: Raffa Putra Nugroho (Next-Gen AI Engineer).
Bahasa komunikasi dan komentar kode: Bahasa Indonesia.

## Apa yang berubah dari v1 (ringkas)
1. **Temuan data dikoreksi** setelah dicek ulang pada `*_clean.csv` (2 Des 2026). Pada level periode, 70% berlabel
   "tidak memperpanjang" (bukan 42%). Periode kedua **selalu** berlabel 1 karena perpanjangan maksimal 1 kali. Akibatnya
   fitur `jumlah_perpanjangan` (dan `lama_member`) menjadi **artefak generator** yang terlihat seperti sinyal.
   Jadi kalimat "hasil = bukti data tidak punya sinyal" tidak otomatis benar; perlu ablation (lihat Tahap 4).
2. **Baseline mayoritas sudah memberi F1 ≈ 0,82** untuk kelas positif, karena kelas positif adalah mayoritas.
   F1 kelas 1 saja menyesatkan. Laporkan juga macro-F1, PR-AUC (baseline = prevalensi), ROC-AUC, dan baseline aturan.
3. **Split per member (group)**: satu member bisa punya 2 periode. Pakai `StratifiedGroupKFold` dengan
   `id_membership` supaya member yang sama tidak muncul di train dan test sekaligus.
4. **Fitur dihitung dengan satu fungsi yang sama** untuk training dan serving, untuk mencegah training–serving skew.
   Usulan: Express mengirim data mentah ringkas, FastAPI menghitung fitur sendiri.
5. **Deploy kerangka lebih awal** (Kamis), supaya tim FS bisa integrasi ke endpoint dummy sejak minggu 3.
6. **Requirements dipisah**: serving tanpa TensorFlow kalau model terpilih bukan NN, karena RAM free tier kecil.
7. **Keamanan**: `.env` backend berisi `SUPABASE_SERVICE_ROLE` ter-commit di repo publik. Harus segera ditangani Yusuf.
8. Ditambah: tes kualitas data, aturan memilih model lewat CV (bukan test set), metadata model, zona waktu WIB,
   pertahanan prompt injection lewat field nama, minimisasi data ke Gemini, dan pertanyaan untuk tim DS.

## Tujuan tahap ini
Bangun lima bagian sampai batas yang bisa dikerjakan dengan data sekarang. Catat setiap keputusan yang belum pasti
di `README.md` bagian "Pertanyaan untuk advisor":
1. Kerangka FastAPI dan deploy dummy
2. Prompt dan draf pesan pengingat (Gemini)
3. Pipeline preprocessing dan feature engineering
4. Kerangka training dan evaluasi model
5. Ringkasan hasil dan daftar pertanyaan advisor

## Batasan dari project plan (wajib dipatuhi)
- Model dilatih sendiri: tanpa model pretrained dan tanpa AutoML.
- Bandingkan Logistic Regression, Random Forest, dan Neural Network (TensorFlow/Keras) dengan metrik yang sama.
- Evaluasi pada data uji yang disisihkan (20%): F1, precision, recall.
- Endpoint: `/api/v1/predict-renewal-risk` dan `/api/v1/generate-reminder`, dipanggil oleh backend Express.
- Respons prediksi: label `Rendah` / `Sedang` / `Tinggi` dan skor 0–1. Input salah → HTTP 422, server tidak crash.
- Draf pesan: nama, paket, dan tanggal jatuh tempo sesuai data. Tidak boleh mengarang promo atau harga.
- Gemini gagal (key salah, timeout, kuota habis) → kembalikan template statis + pesan "layanan AI sedang tidak tersedia".
- API key Gemini hanya di environment variable (`.env`, masuk `.gitignore`).
- Hosting: Render atau Hugging Face Spaces (free tier, bisa sleep).
- Tambahan dari project plan: penanganan ketidakseimbangan kelas (class weight/SMOTE) dan tuning, dicatat di README.
  Model diunggah ke Google Drive yang bisa diakses akun capstone (minggu 4).

## Konvensi dari repo backend (summit-gym-backend, Express 5 + Joi + Supabase)
- Format respons: `{ "success": "true"|"false", "message": string, "data": any }`. `success` berupa **string**
  (lihat `src/utils/response.js`). Ikuti persis, termasuk untuk error:
  - handler `RequestValidationError` → 422, `message` = field pertama yang salah, `data` = daftar detail error;
  - handler `HTTPException` → status aslinya;
  - handler `Exception` → 500 dengan pesan umum (detail hanya di log).
- Backend memakai 400 untuk Joi, sedangkan project plan AI menulis 422. Default: **tetap 422** (sudah tertulis di
  rencana pengujian), kecuali Yusuf minta 400. Buat kodenya satu konstanta supaya mudah diganti.
- Tes API dengan Bruno (`bruno/`, `tests { expect(res.getStatus())... }`, environment `local.bru`). Buat koleksi
  `bruno/` dengan gaya yang sama: health, predict valid, predict invalid, predict tanpa API key, reminder valid,
  reminder invalid.
- Autentikasi Express → FastAPI: header `X-API-Key`, nilainya dari env `AI_SERVICE_API_KEY`, dibandingkan dengan
  `secrets.compare_digest`. `/health` dan `/docs` tidak perlu key. CORS tidak perlu (panggilan antar-server).

## Dataset
Sumber utama: https://github.com/Asah-A26-CS109/summit-gym-ds (file `*_clean.csv` di root repo).
- Pemisah `,`, tanggal ISO `yyyy-mm-dd`, nama Title Case, nomor telepon diawali `0` (baca sebagai string).
- Ada `Dictionary.docx`, `PDM.drawio`, `Data_Wrangling_Summit_Gym.ipynb`, `README_Dataset_Raw.md`.
- Versi mentah (`summit-gym-dataset`, `*_raw.csv`) hanya untuk referensi. Loader cukup mendukung format clean;
  dukungan pemisah campur bersifat opsional.
- Tabel yang dipakai model: `membership`, `riwayat_membership`, `kunjungan`, `paket`. `transaksi` opsional.

### Fakta data sekarang (dicek ulang 2 Des 2026)
| Hal | Nilai |
|---|---|
| Member / periode | 1.000 member, 1.400 periode (600 member 1 periode, 400 member 2 periode) |
| Paket periode | hanya id 2 (Gym, 1 bulan, 150.000) dan 4 (Gym+Treadmill, 1 bulan, 200.000) |
| Durasi periode | 28–31 hari (1 bulan kalender); `tanggal_akhir` **inklusif** (817 kunjungan jatuh tepat di hari itu) |
| Perpanjangan | periode baru selalu mulai `tanggal_akhir + 1` (artinya langsung tersambung, bukan terlambat 1 hari) |
| Akhir data | 22 Nov 2026 (max kunjungan dan transaksi). Ada 79 periode dengan `tanggal_akhir` setelah tanggal ini (sampai 22 Des 2026) |
| `tanggal_daftar` | selalu sama dengan `tanggal_mulai` periode pertama |
| Kunjungan | 21.689 kunjungan member (semua dalam masa aktif, `id_riwayat` terisi, `id_paket` **kosong**) dan 1.500 non-member |
| Kunjungan/periode | rata-rata 15,5 (sd 2,4, rentang 1–18) |
| Periode berlabel | 1.301 (99 dikeluarkan karena `tanggal_akhir + 7` melewati akhir data) |
| Proporsi label 1 | 69,9% (910 vs 391) |
| Periode ke-1 | 541 tidak memperpanjang vs 391 memperpanjang |
| Periode ke-2 | **369 dari 369 tidak memperpanjang** (artefak "maksimal 1 perpanjangan") |
| Kunjungan sebelum H-7 | label 0: 11,71; label 1: 11,73 (sama saja); recency 1,9 vs 1,8 hari |
| Transaksi membership | 1.400, semuanya `Lunas` dan tanggalnya = `tanggal_mulai`; status/metode bayar belum informatif |

Kesimpulan: perilaku kunjungan tidak membedakan label. Satu-satunya "sinyal" berasal dari aturan generator
(periode ke-2 pasti berhenti). Tim DS diminta membangkitkan ulang data (lihat "Pertanyaan untuk tim DS").
Kode harus tetap jalan saat data baru datang dengan skema yang sama, jadi jangan meng-hardcode angka di atas.

## Definisi (sementara, belum final)
- **Akhir data** (`TANGGAL_AKHIR_DATA`): max(`tanggal_kunjungan`, `tanggal_transaksi`), bisa di-override lewat config.
  Jangan memakai max `tanggal_akhir` riwayat.
- **Label 1 (tidak memperpanjang):** tidak ada periode baru dengan `tanggal_mulai ≤ tanggal_akhir + 7 hari`.
- Periode dengan `tanggal_akhir + 7 > TANGGAL_AKHIR_DATA` dikeluarkan dari data berlabel.
- **Titik prediksi (training):** `cutoff = tanggal_akhir − 7 hari`. Fitur hanya memakai data dengan tanggal `< cutoff`.
- **Skor** = P(label 1). Label risiko dari ambang di `model_meta.json` (sementara: <0,4 Rendah, 0,4–0,7 Sedang,
  >0,7 Tinggi; ditentukan ulang setelah melihat distribusi skor, lihat pertanyaan advisor).
- Unit baris: satu baris per periode langganan. Kunci grup: `id_membership`.
- "Hari ini" di serving memakai zona waktu `Asia/Jakarta`, bukan UTC server.

## Fitur
Utama (dihitung oleh satu fungsi `build_features(record, tanggal_acuan)` yang dipakai training dan serving):
1. `kunjungan_30h`: jumlah kunjungan di `[tanggal_acuan − 30, tanggal_acuan)`
2. `hari_sejak_kunjungan_terakhir`: kosong jika belum pernah berkunjung → imputasi + flag `belum_pernah_kunjungan`
3. `lama_member_hari`: `tanggal_acuan − tanggal_daftar`
4. `jumlah_perpanjangan`: jumlah periode sebelum periode yang diprediksi
5. `paket`: Gym / Gym+Treadmill (one-hot, `handle_unknown="ignore"`)

Opsional (belum dikerjakan): durasi rata-rata sesi (`waktu_check_out − waktu_check_in`), tren kunjungan
(14 hari terakhir dibanding 14 hari sebelumnya), jumlah pembelian produk, metode/status pembayaran.

Preprocessing dalam `sklearn.Pipeline` + `ColumnTransformer`: `SimpleImputer` → `StandardScaler` untuk numerik,
`OneHotEncoder` untuk paket. Pipeline yang sama dipakai LR, RF, dan NN (NN menerima output transformer).

## Kontrak API (usulan, untuk disepakati dengan Yusuf)
Semua respons memakai format backend di atas. Contoh berikut hanya isi `data`.

`POST /api/v1/predict-renewal-risk`, header `X-API-Key`. Body menerima **daftar** (1–100 member) supaya halaman
daftar member cukup satu panggilan:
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
- `tanggal_acuan` opsional (default hari ini WIB). `tanggal_kunjungan` berisi kunjungan 60 hari terakhir.
- Validasi: `tanggal_daftar ≤ tanggal_acuan`, `tanggal_daftar ≤ tanggal_akhir`, `jumlah_perpanjangan ≥ 0`,
  tanggal kunjungan tidak setelah `tanggal_acuan`, `nama_paket` termasuk enum yang dikenal.
- Respons `data`: `{ "model_version", "tanggal_acuan", "hasil": [{ "id_member", "skor", "label", "fitur": {...} }] }`.
  `fitur` ikut dikirim agar bisa dijelaskan ke admin dan memudahkan debug.

`POST /api/v1/generate-reminder`, header `X-API-Key`:
```json
{ "nama": "Budi Santoso", "nama_paket": "Gym", "tanggal_jatuh_tempo": "2026-12-01", "tanggal_acuan": "2026-11-24" }
```
- Respons `data`: `{ "draf": "...", "sumber": "gemini" | "template", "sisa_hari": 7 }`.
- Fallback tetap HTTP 200 dengan `sumber: "template"` dan `message: "Layanan AI sedang tidak tersedia, memakai template standar"`.
- Tidak menerima nomor telepon atau alamat (minimisasi data ke Gemini).

`GET /health` → status, `model_version`, apakah model termuat. Dipakai juga untuk membangunkan server sebelum demo.

## Struktur repo
```
summit-gym-ai/
├── app/
│   ├── main.py            # FastAPI, router, exception handler, /health
│   ├── config.py          # pydantic-settings: API key, GEMINI_MODEL, timeout, path model
│   ├── deps.py            # cek X-API-Key, dependency Gemini client (agar mudah di-mock)
│   ├── responses.py       # helper format {success, message, data}
│   ├── schemas.py         # Pydantic request/response
│   ├── routers/
│   │   ├── predict.py
│   │   └── reminder.py
│   └── services/
│       ├── gemini.py      # panggil Gemini (SDK google-genai), timeout, fallback
│       ├── prompt.py      # template + few-shot
│       ├── validator.py   # cek output draf
│       ├── templates.py   # template statis cadangan
│       └── model.py       # load model + meta; dummy jika file belum ada
├── pipeline/
│   ├── load.py            # baca CSV, parse tanggal, tipe kolom
│   ├── checks.py          # cek kualitas/skema data (gagal keras jika data baru rusak)
│   ├── label.py           # bentuk label + tanggal akhir data
│   └── features.py        # build_features() satu sumber kebenaran, cutoff H-7
├── training/
│   ├── train.py           # entry point: python -m training.train
│   ├── models.py          # definisi baseline, LR, RF, NN
│   └── evaluate.py        # metrik, CV, label diacak, ablation, tabel
├── scripts/
│   └── coba_reminder.py   # uji manual 10 member ke Gemini asli (bukan bagian pytest)
├── models/                # model.pkl / model.keras + model_meta.json
├── reports/               # comparison.csv, comparison.md, hasil coba_reminder
├── tests/
├── bruno/
├── data/raw/              # salinan CSV (masuk .gitignore)
├── .github/workflows/test.yml  # pytest otomatis di setiap push
├── .env.example
├── requirements.txt       # serving (tanpa TF jika model terpilih bukan NN)
├── requirements-train.txt # + tensorflow, imbalanced-learn
└── README.md
```
Python 3.12, versi library dipin. `random_state=42` di semua tempat, dan seed TF diset.

## Tugas dan kriteria selesai

### Tahap 1 — Kerangka FastAPI + deploy dummy
- Endpoint `/health`, `/api/v1/predict-renewal-risk`, `/api/v1/generate-reminder` dengan skema final di atas.
- Prediksi sementara mengembalikan skor dummy (deterministik, misalnya dari fitur sederhana) dengan format final.
- Exception handler seragam, auth `X-API-Key`, Swagger aktif di `/docs` dengan contoh request.
- Deploy ke Hugging Face Spaces (Docker) atau Render. Kirim URL, contoh request, dan API key ke Yusuf lewat jalur privat.
- Koleksi Bruno untuk semua endpoint.
- ✅ Selesai: Swagger bisa dicoba (lokal dan online); input salah → 422 dengan format seragam; tanpa key → 401;
  pytest mencakup ketiganya; GitHub Actions hijau.

### Tahap 2 — Prompt dan draf pesan
- Tanggal diformat di Python ("1 Desember 2026") dan `sisa_hari` dihitung di server. Model tidak menghitung apa pun.
- Template prompt: input nama, paket, tanggal jatuh tempo, sisa hari. 2–3 contoh few-shot dengan gaya Summit Gym
  yang sopan dan santai. Larangan eksplisit mengarang promo, harga, diskon, jam buka, atau info yang tidak dikirim.
- Data member diletakkan di blok terpisah dan diperlakukan sebagai data, bukan instruksi. `nama` divalidasi
  (huruf, spasi, `.'-`, maksimal 100 karakter) untuk menahan prompt injection.
- Validator: nama (tidak peka huruf besar/kecil), nama paket, dan tanggal terformat muncul persis; tidak ada `Rp`,
  angka selain tanggal/sisa hari, `%`, URL, nomor telepon, atau kata promo/diskon/gratis/potongan/cashback;
  panjang maksimal sekitar 500 karakter.
- Gemini: nama model dari env `GEMINI_MODEL`, timeout sekitar 10 detik, maksimal 1 kali coba ulang, temperature rendah.
- Fallback template statis saat Gemini gagal, timeout, kuota habis, atau output tidak lolos validasi. Alasan
  fallback dicatat di log tanpa data pribadi.
- ✅ Selesai: pytest dengan client Gemini yang di-mock (lewat dependency override) mencakup sukses, timeout,
  error 429/401, dan output berisi promo. `scripts/coba_reminder.py` dijalankan manual untuk 10 member dari data
  sekarang, dan semuanya lolos validator (hasil disimpan di `reports/`).

### Tahap 3 — Pipeline
- Loader untuk format clean, dengan parse tanggal dan `no_telp` sebagai string.
- `checks.py`: FK valid, periode per member tidak tumpang tindih, `tanggal_akhir ≥ tanggal_mulai`, kunjungan member
  berada di dalam periodenya. Jika gagal, tampilkan pesan yang jelas.
- Pembentuk label sesuai definisi, dengan `TANGGAL_AKHIR_DATA` dari data.
- `build_features()` dengan cutoff H-7 dan transformer scikit-learn.
- ✅ Selesai: pipeline jalan di data sekarang dan menghasilkan 1.301 baris berlabel. Tes kebocoran: menambah atau
  mengubah kunjungan/periode setelah cutoff tidak mengubah fitur sama sekali. Tes kesamaan: fitur dari jalur
  training sama dengan fitur dari payload API untuk member yang sama.

### Tahap 4 — Kerangka training dan evaluasi
- Split: 20% uji disisihkan di awal per grup `id_membership` (stratified), sebelum transformer apa pun di-fit.
- 5-fold `StratifiedGroupKFold` pada data latih (rata-rata ± sd). Tuning (grid kecil) hanya di dalam CV.
- Model pembanding:
  - baseline mayoritas (`DummyClassifier`);
  - baseline aturan "`jumlah_perpanjangan ≥ 1` → tidak memperpanjang" untuk memperlihatkan artefak data;
  - Logistic Regression, Random Forest (`class_weight="balanced"`);
  - NN Keras kecil (misalnya Dense 16 → 8, dropout, early stopping memakai validation split dari fold latih).
  - SMOTE opsional, hanya di dalam pipeline `imblearn`, tidak boleh sebelum split.
- Metrik: precision, recall, dan F1 kelas 1; macro-F1; PR-AUC; ROC-AUC. Semua dibandingkan dengan baseline.
- Tes sanitas: label diacak → semua model turun ke level baseline.
- Ablation: tanpa `jumlah_perpanjangan` dan `lama_member_hari`. Jika performa jatuh ke baseline, berarti sinyal
  hanya berasal dari artefak.
- Pemilihan model memakai metrik utama pada **CV**. Test set hanya dievaluasi sekali di akhir untuk model terpilih
  dan pembanding.
- Output: `reports/comparison.csv` + `.md`, `models/model.pkl` atau `.keras`, `models/model_meta.json`
  (versi, daftar fitur, ambang label, metrik, tanggal latih, hash data).
- ✅ Selesai: `python -m training.train` menjalankan semuanya dan menghasilkan tabel. Ini dicatat sebagai
  bukti keterbatasan data, bukan performa model.
  - Hasil nyata (3 Des): ablation tanpa `jumlah_perpanjangan` dan `lama_member_hari` masih memberi ROC-AUC
    ≈ 0,67–0,70. Penyebabnya, `kunjungan_30h` periode pertama ikut menghitung hari sebelum daftar
    (rata-rata 11,7 dibanding 15,2 di periode ke-2), sehingga fitur ini juga menjadi proksi "periode ke berapa".
  - Uji penentu ditambahkan: evaluasi khusus periode pertama memberi ROC-AUC ≈ 0,45–0,50 untuk semua model.

### Tahap 5 — Ringkasan untuk advisor
- README berisi masalah, pengguna (admin), cara lama (cek manual di buku), definisi label, titik prediksi, fitur,
  kontrak API, cara menjalankan (lokal, tes, training, deploy), hasil sementara + ablation, keterbatasan data dummy,
  serta privasi (data yang dikirim ke Gemini).
- Bagian "Pertanyaan untuk advisor", diurutkan dari yang paling menghambat.

## Pertanyaan untuk advisor (urut dari yang paling menghambat)
1. Data sekarang hanya punya sinyal dari artefak (periode ke-2 selalu berhenti). Apakah cukup melaporkan ablation
   dan menunggu data baru, atau perlu langkah lain? Kalau metrik tetap dekat baseline, apakah penilaian berfokus
   pada proses dan kejujuran evaluasi?
2. Metrik utama pemilihan model, jika kelas positif adalah mayoritas: F1 kelas 1, macro-F1, recall, atau PR-AUC?
3. Apakah label (≤7 hari) dan titik prediksi (H-7) sudah tepat? Di aplikasi, admin bisa membuka halaman kapan saja.
   Pilihannya: prediksi hanya ditampilkan di jendela H-7 s.d. H-0, atau training memakai beberapa snapshot
   (misalnya H-14, H-7, H-3)?
4. Split per grup member (stratified) atau split waktu (latih sampai bulan X, uji setelahnya)?
5. Ambang skor untuk Rendah / Sedang / Tinggi: tetap, berdasarkan kuantil, atau berdasarkan kalibrasi?
6. Arsitektur NN yang cukup untuk data tabular kecil, dan seberapa jauh tuning pada data dummy.
7. Apakah boleh mengirim nama member ke Gemini free tier (data bisa dipakai Google) jika nanti memakai data asli?
8. Nada pesan dibedakan per tingkat risiko? Harga paket boleh disebut di pesan?

## Pertanyaan untuk tim FS (Yusuf)
0. **Mendesak:** `.env` berisi `SUPABASE_SERVICE_ROLE` ter-commit di repo publik `summit-gym-backend`. Rotasi key di
   Supabase, hapus `.env` dari repo, dan tambahkan ke `.gitignore`. Menghapus file saja tidak cukup karena key tetap
   ada di riwayat git.
1. Setuju dengan kontrak di atas (Express mengirim data mentah ringkas dan daftar member)? Atau lebih suka kirim
   `id_member` saja?
2. Kode error untuk payload salah: 422 atau 400? Apakah `success` tetap string?
3. Mekanisme auth: `X-API-Key` dari env, setuju?
4. Timeout Express ke FastAPI: cold start free tier bisa 30–60 detik. Perlu indikator loading dan timeout yang cukup.
5. Kapan Express butuh endpoint online untuk integrasi? (Usulan: dummy online Jumat 4 Des.)

## Pertanyaan untuk tim DS (Meliyana, Cindy)
1. Untuk data hasil regenerasi: izinkan lebih dari 1 perpanjangan, dan buat peluang perpanjangan bergantung pada
   tingkat keaktifan (kunjungan menurun sebelum berhenti, jeda kunjungan lebih panjang, dan sebagainya).
2. Tambahkan variasi jeda perpanjangan (terlambat beberapa hari, kembali setelah berbulan-bulan) supaya batas
   7 hari bermakna.
3. Apakah `tanggal_akhir` memang inklusif dan `id_paket` di `kunjungan` memang kosong untuk member?
4. Perkiraan tanggal data baru siap, dan apakah skemanya tetap sama.

## Jadwal
| Hari | Pekerjaan |
|---|---|
| Rabu 2 Des (malam) | Kirim pertanyaan FS (terutama soal `.env`) dan DS |
| Kamis 3 Des | Tahap 1 (kerangka + tes) |
| Jumat 4 Des | Deploy dummy + kirim kontrak ke Yusuf; Tahap 2 |
| Sabtu 5 Des | Tahap 3 |
| Minggu 6 Des | Tahap 4 |
| Senin 7 Des | Tahap 5, kirim ke advisor |
| 8–13 Des (minggu 3) | Model asli di endpoint, integrasi Express, uji end-to-end bersama FS; latih ulang jika data baru datang |
| 14–20 Des (minggu 4) | Uji menyeluruh, perbaikan bug, README final, unggah model ke Google Drive, bantu demo |

## Cara kerja yang diharapkan
- Kerjakan per tahap, jalankan tes sebelum lanjut, dan commit per tahap.
- Jangan memanggil Gemini asli di pytest; pakai mock lewat dependency override.
- Jangan pernah menulis key atau data pribadi ke log, commit, atau README.
- Setiap asumsi baru yang belum pasti → tambahkan ke "Pertanyaan untuk advisor" (atau FS/DS jika relevan).
