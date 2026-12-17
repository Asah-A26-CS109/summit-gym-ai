# Data, sumber, dan keterbatasan

[Kembali ke daftar dokumentasi](README.md)

## Sumber data

- **Dataset dummy (simulasi) buatan tim DS A26-CS109**, https://github.com/Asah-A26-CS109/summit-gym-ds.
  - Summit Gym hanya memberikan struktur kolom pencatatan member, tanpa isi data. Isinya dibuat oleh tim DS mengikuti struktur itu dan parameter V2 (`data_raw_v2/Data_Parameters_Summit_Gym_V2.txt` di repo DS).
  - Label `label_churn` dan split latih/uji juga dari tim DS.
  - Data ini bukan data asli UMKM.
- Tidak ada dataset publik atau model pretrained yang dipakai. Semua model dilatih sendiri dari data di atas.

Cara mengambil data ke repo ini ada di [05-menjalankan-lokal.md](05-menjalankan-lokal.md#3-data-hanya-untuk-training-dan-beberapa-tes).

## Layanan dan library

Versi lengkap ada di `requirements.txt` dan `requirements-train.txt`.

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

Data V2 lolos semua pengecekan otomatis dan sesuai dengan parameter V2 tim DS: jeda perpanjangan H+1-2 70% / H+3-7 30%, reaktivasi H+8-H+58 dengan sebaran 50/35/15, kolom `jenis_periode` konsisten, ganti paket 9,6%, satu transaksi lunas per periode. Data V1 tidak dipakai lagi.

Keterbatasan yang tersisa:

- **Angka model tidak berlaku untuk data asli.** Generator data menentukan peluang perpanjangan terutama dari tingkat keaktifan, sehingga model mempelajari aturan itu. Dengan data asli, model perlu dilatih dan dievaluasi ulang.
- Penurunan aktivitas menjelang jatuh tempo hanya faktor risiko sedang (churn 46,9% bila menurun vs 29,6% bila tidak), sehingga pembeda utama tetap tingkat keaktifan sejak awal periode. Ini disengaja tim DS agar penurunan tidak otomatis berarti churn.
- Hanya dua paket bulanan (Gym dan Gym+Treadmill), durasi periode 28-31 hari.
- Transaksi membership semuanya lunas dan bertanggal sama dengan `tanggal_mulai`, jadi status dan metode bayar belum informatif.
- `tren_kunjungan` untuk periode reaktivasi bisa tercampur jeda sebelum reaktivasi, karena API hanya menerima `tanggal_daftar` (211 dari 3.109 periode).
- Akhir data 22 Nov 2026; periode yang berakhir setelah 15 Nov 2026 belum punya label.
- Fitur opsional (durasi sesi, pembelian produk) belum dikerjakan.
