# Model dan evaluasi

[Kembali ke daftar dokumentasi](README.md)

Sumber angka: [`reports/comparison.md`](../reports/comparison.md) (dilatih 2026-12-12, seed 42, data V2 `*_clean_v2.csv`, hash `e20957210fceea82`). Semua angka berasal dari data dummy dan mencerminkan aturan pembuat data, bukan performa pada data asli Summit Gym.

## Data latih dan metrik

- 2.902 periode berlabel, dibagi memakai split resmi tim DS: latih 2.323, uji 579, dipisah per member sehingga tidak ada member yang muncul di keduanya.
- Proporsi label 1 (tidak memperpanjang) 0,346. Label pipeline identik dengan `label_churn` tim DS.
- Kelas positif adalah minoritas, jadi metrik yang dipakai:
  - **F1 macro**: metrik utama pemilihan model.
  - **F1 weighted**: saran advisor.
  - **PR-AUC**: baseline 0,346 (proporsi kelas positif).
  - **ROC-AUC**: baseline 0,5.
- Model dipilih dari cross-validation 5-fold di data latih (`StratifiedGroupKFold` per member). Data uji hanya dievaluasi sekali di akhir, supaya tetap bersih.

## Perbandingan model

Rata-rata cross-validation 5-fold di data latih:

| Model | F1 macro | PR-AUC | ROC-AUC |
|---|---|---|---|
| baseline_mayoritas | 0,395 | 0,346 | 0,500 |
| baseline_aturan (tingkat churn per jumlah kunjungan 30 hari) | 0,681 | 0,606 | 0,756 |
| logistic_regression | 0,685 | 0,650 | 0,767 |
| logistic_regression_smote | 0,683 | 0,651 | 0,767 |
| random_forest | 0,693 | 0,636 | 0,759 |
| neural_network (Keras) | 0,671 | 0,634 | 0,758 |
| isolation_forest (anomaly detection, pembanding, tanpa label) | 0,483 | 0,369 | 0,474 |
| **random_forest, data uji DS (dievaluasi sekali)** | **0,699** | **0,644** | **0,784** |

Pada data uji, random forest memberi precision kelas 1 sebesar 0,573, recall 0,701, dan F1 weighted 0,720 (CV: 0,716; baseline mayoritas 0,516).

## Model terpilih

**`random_forest`** (`max_depth=4`, `min_samples_leaf=20`, `class_weight="balanced"`), dipilih karena F1 macro rata-rata CV tertinggi. `models/model.pkl` adalah model ini (versi `random_forest-20261212`).

Di data uji, aturan satu fitur (`baseline_aturan`) sedikit lebih tinggi dari random forest pada F1 macro (0,709 vs 0,699), sedangkan ROC-AUC-nya lebih rendah (0,778 vs 0,784). Selisih ini masih di dalam simpangan antar-fold CV (±0,02), jadi keduanya praktis setara. Ini konsisten dengan temuan bahwa tingkat keaktifan adalah sinyal utama di data dummy.

Neural Network tidak dipilih: F1 macro-nya paling rendah di antara model ML, dan model ini butuh TensorFlow di server sehingga image deploy jauh lebih besar.

## Penanganan ketidakseimbangan kelas

Proporsi kelas: 34,6% tidak memperpanjang vs 65,4% memperpanjang (sekitar 1 : 2). Pengaruh tiap penanganan (CV 5-fold, data latih; `reports/comparison.md` bagian 4c):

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

## Tuning hyperparameter

`GridSearchCV` di dalam CV (data latih saja, metrik `f1_macro`):

| Model | Grid | Terbaik | Sebelum → sesudah (F1 macro / ROC-AUC) |
|---|---|---|---|
| Random Forest | `max_depth` ∈ {None, 4, 8}, `min_samples_leaf` ∈ {1, 5, 20} | `max_depth=4`, `min_samples_leaf=20` | 0,670 → 0,693 / 0,735 → 0,759 |
| Logistic Regression | `C` ∈ {0,01; 0,1; 1; 10} | `C=10` | 0,684 → 0,685 / 0,767 → 0,767 |

Pada Random Forest, membatasi kedalaman pohon mengurangi overfitting dan memberi kenaikan terbesar. Pada Logistic Regression, regularisasi hampir tidak berpengaruh karena modelnya sudah sederhana.

## Pembanding anomaly detection (saran advisor)

Advisor menyarankan mencoba pendekatan anomaly detection: member yang tidak memperpanjang dianggap anomali.

- Isolation Forest dilatih tanpa label pada semua periode latih. Label hanya dipakai untuk menentukan ambang (proporsi yang ditandai = 34,6%).
- Hasilnya ROC-AUC 0,47 (CV) dan 0,44 (data uji), tidak lebih baik dari tebakan acak.
- Penyebabnya, pola yang "tidak biasa" di data justru milik member yang sangat aktif dan sudah lama berlangganan (kelompok yang memperpanjang), bukan member yang berhenti. Member yang berhenti juga tidak langka (sekitar 1 dari 3), jadi tidak cocok diperlakukan sebagai anomali.

Karena itu, model utama tetap supervised.

## Temuan utama

- **Ada sinyal perilaku.** Hanya periode pertama (semua member belum pernah memperpanjang): ROC-AUC 0,71-0,73 (data V1: 0,45-0,50).
- **Tidak ada kebocoran.** Tes label diacak: ROC-AUC turun ke 0,50-0,53.
- **Tidak bergantung pada artefak.** Tanpa `jumlah_perpanjangan` dan `lama_member_hari`, ROC-AUC tetap sekitar 0,76.
- **Tingkat keaktifan adalah sinyal utama.** Aturan satu fitur (jumlah kunjungan 30 hari) sudah memberi ROC-AUC 0,756 (CV); model ML hanya sedikit lebih baik, dan di data uji setara. Generator data menentukan peluang perpanjangan terutama dari tingkat keaktifan.
- **Fitur tren menyumbang kecil** (ROC-AUC CV +0,004, masih dalam simpangan antar-fold). Rata-rata `tren_kunjungan` hampir sama untuk kedua label (sekitar −0,2). Penurunan aktivitas di data V2 sengaja dibuat sebagai faktor risiko, bukan penentu: menurut tim DS, 911 periode mengalami penurunan 40-80% dari aktivitas normal masing-masing member, mulai H-21..H-14. Penurunan ada pada 39,2% churner dan 23,5% member yang memperpanjang, dan peluang churn naik dari 29,6% ke 46,9%.
- Churn turun seiring jumlah perpanjangan: 47,6% di periode pertama, 41% di periode kedua, sampai sekitar 18% setelah 5 kali.

Kesimpulan: pipeline dan model siap dipakai. Angka di atas mencerminkan aturan generator data dummy, bukan performa pada data asli.

## File model

Model terpilih ada di repo ([`models/`](../models)) dan salinannya di Google Drive: https://drive.google.com/drive/folders/1a59am9bCVfURNbzt5m-uV2Xv1RnfDGUZ

| File | Isi |
|---|---|
| `model.pkl` | `sklearn.Pipeline` (preprocessing + Random Forest), dimuat dengan `joblib.load`. Versi `random_forest-20261212`, 800.267 byte, SHA-256 `181fdf505a16455e1b000fd1a16d74081f77968ac9bcaeaa718b4cb17cd5ef18` |
| `model_meta.json` | Daftar fitur, ambang label, metrik CV dan data uji, tanggal latih, hash data |

Untuk memakai model dari Drive, unduh kedua file ke folder `models/`, lalu jalankan server seperti biasa (lihat [05-menjalankan-lokal.md](05-menjalankan-lokal.md)). Versi scikit-learn harus sama dengan `requirements.txt` (1.6.1), karena file pickle scikit-learn tidak dijamin bisa dibuka di versi lain.

Contoh memakai model langsung di Python:

```python
import joblib, json
import pandas as pd

model = joblib.load("models/model.pkl")
meta = json.load(open("models/model_meta.json", encoding="utf-8"))

x = pd.DataFrame([{
    "kunjungan_30h": 2, "hari_sejak_kunjungan_terakhir": 4, "belum_pernah_kunjungan": 0,
    "lama_member_hari": 84, "jumlah_perpanjangan": 2, "frekuensi_10h_terakhir": 1.4,
    "tren_kunjungan": 1.4, "nama_paket": "Gym+Treadmill",
}])[meta["fitur"]]
print(model.predict_proba(x)[:, 1])  # peluang tidak memperpanjang
```

Untuk membuat fitur dari data mentah (tanggal kunjungan dan sebagainya), pakai `build_features()` di `pipeline/features.py`, sama seperti yang dilakukan server.
