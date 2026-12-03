# Perbandingan model — 2026-12-03T00:10:24

> Data dummy. Angka di bawah adalah bukti proses dan keterbatasan data, bukan performa model pada data asli.

- Periode berlabel: **1301** (latih 1035, uji 266, dipisah per member)
- Proporsi label 1 (tidak memperpanjang): **0.699** -> baseline PR-AUC ≈ 0.699
- Akhir data: 2026-11-22 · hash data: `3351a46704ef30ca` · seed 42
- Metrik utama pemilihan: `f1_macro` (rata-rata 5-fold CV di data latih)
- **Model terpilih: `random_forest`** · parameter: `{'clf__max_depth': None, 'clf__min_samples_leaf': 5}`
- Ambang klasifikasi 0,5; label risiko memakai ambang {'sedang': 0.4, 'tinggi': 0.7}

## 1. Cross-validation 5-fold (data latih, StratifiedGroupKFold per member)
| model | precision_1 | recall_1 | f1_1 | f1_macro | pr_auc | roc_auc |
|---|---|---|---|---|---|---|
| baseline_mayoritas | 0.703 ± 0.021 | 1.000 ± 0.000 | 0.825 ± 0.014 | 0.413 ± 0.007 | 0.703 ± 0.021 | 0.500 ± 0.000 |
| baseline_aturan | 0.703 ± 0.021 | 1.000 ± 0.000 | 0.825 ± 0.014 | 0.413 ± 0.007 | 0.822 ± 0.003 | 0.700 ± 0.018 |
| logistic_regression | 1.000 ± 0.000 | 0.399 ± 0.037 | 0.570 ± 0.037 | 0.577 ± 0.038 | 0.875 ± 0.014 | 0.705 ± 0.040 |
| logistic_regression_smote | 1.000 ± 0.000 | 0.399 ± 0.037 | 0.570 ± 0.037 | 0.577 ± 0.038 | 0.869 ± 0.008 | 0.687 ± 0.029 |
| random_forest | 0.873 ± 0.018 | 0.543 ± 0.051 | 0.668 ± 0.037 | 0.614 ± 0.035 | 0.873 ± 0.010 | 0.695 ± 0.037 |
| neural_network | 1.000 ± 0.000 | 0.399 ± 0.037 | 0.570 ± 0.037 | 0.577 ± 0.038 | 0.877 ± 0.012 | 0.704 ± 0.032 |

## 2. Data uji 20% (dievaluasi sekali, model dilatih ulang di seluruh data latih)
| model | precision_1 | recall_1 | f1_1 | f1_macro | pr_auc | roc_auc |
|---|---|---|---|---|---|---|
| baseline_mayoritas | 0.688 | 1.0 | 0.815 | 0.408 | 0.688 | 0.5 |
| baseline_aturan | 0.688 | 1.0 | 0.815 | 0.408 | 0.823 | 0.716 |
| logistic_regression | 1.0 | 0.432 | 0.603 | 0.609 | 0.886 | 0.738 |
| logistic_regression_smote | 1.0 | 0.432 | 0.603 | 0.609 | 0.885 | 0.745 |
| random_forest | 0.847 | 0.514 | 0.639 | 0.597 | 0.88 | 0.724 |
| neural_network | 1.0 | 0.432 | 0.603 | 0.609 | 0.874 | 0.716 |

## 3. Tes sanitas: label diacak (seharusnya turun ke level acak, ROC-AUC ≈ 0,5)
| model | precision_1 | recall_1 | f1_1 | f1_macro | pr_auc | roc_auc |
|---|---|---|---|---|---|---|
| logistic_regression | 0.731 ± 0.042 | 0.571 ± 0.046 | 0.639 ± 0.025 | 0.517 ± 0.025 | 0.741 ± 0.060 | 0.545 ± 0.040 |
| logistic_regression_smote | 0.742 ± 0.039 | 0.567 ± 0.065 | 0.640 ± 0.036 | 0.526 ± 0.033 | 0.736 ± 0.058 | 0.548 ± 0.043 |
| random_forest | 0.694 ± 0.045 | 0.576 ± 0.094 | 0.626 ± 0.063 | 0.480 ± 0.030 | 0.705 ± 0.059 | 0.494 ± 0.039 |
| neural_network | 0.701 ± 0.036 | 0.640 ± 0.057 | 0.667 ± 0.017 | 0.490 ± 0.034 | 0.728 ± 0.058 | 0.518 ± 0.055 |

## 4. Ablation: tanpa jumlah_perpanjangan, lama_member_hari
Jika performa turun ke level baseline, berarti sinyal hanya berasal dari artefak data
(perpanjangan maksimal 1 kali di data dummy).

| model | precision_1 | recall_1 | f1_1 | f1_macro | pr_auc | roc_auc |
|---|---|---|---|---|---|---|
| logistic_regression | 0.829 ± 0.032 | 0.570 ± 0.054 | 0.674 ± 0.039 | 0.600 ± 0.043 | 0.866 ± 0.018 | 0.697 ± 0.046 |
| logistic_regression_smote | 0.829 ± 0.033 | 0.567 ± 0.055 | 0.672 ± 0.039 | 0.598 ± 0.044 | 0.866 ± 0.018 | 0.694 ± 0.045 |
| random_forest | 0.852 ± 0.028 | 0.510 ± 0.051 | 0.637 ± 0.038 | 0.586 ± 0.036 | 0.853 ± 0.012 | 0.669 ± 0.023 |
| neural_network | 0.915 ± 0.057 | 0.421 ± 0.051 | 0.574 ± 0.042 | 0.562 ± 0.037 | 0.858 ± 0.011 | 0.674 ± 0.032 |

## 5. Hanya periode pertama (semua fitur) — uji penentu sinyal perilaku
Periode ke-2 selalu berlabel 1, dan jendela 30 hari periode pertama mencakup hari sebelum
mendaftar, sehingga `kunjungan_30h` ikut membedakan periode ke-1 dan ke-2. Jika di subset ini
ROC-AUC ≈ 0,5, berarti perilaku kunjungan tidak membawa sinyal sama sekali.

| model | precision_1 | recall_1 | f1_1 | f1_macro | pr_auc | roc_auc |
|---|---|---|---|---|---|---|
| baseline_mayoritas | 0.587 ± 0.044 | 1.000 ± 0.000 | 0.739 ± 0.035 | 0.369 ± 0.018 | 0.587 ± 0.044 | 0.500 ± 0.000 |
| logistic_regression | 0.560 ± 0.048 | 0.559 ± 0.097 | 0.554 ± 0.048 | 0.462 ± 0.051 | 0.574 ± 0.053 | 0.477 ± 0.036 |
| logistic_regression_smote | 0.536 ± 0.048 | 0.503 ± 0.122 | 0.512 ± 0.071 | 0.439 ± 0.051 | 0.561 ± 0.049 | 0.451 ± 0.055 |
| random_forest | 0.587 ± 0.033 | 0.512 ± 0.028 | 0.546 ± 0.027 | 0.496 ± 0.020 | 0.606 ± 0.069 | 0.502 ± 0.029 |
| neural_network | 0.568 ± 0.086 | 0.626 ± 0.075 | 0.593 ± 0.071 | 0.469 ± 0.070 | 0.563 ± 0.074 | 0.456 ± 0.065 |

## 6. Label per jumlah perpanjangan sebelumnya
| jumlah_perpanjangan | n | proporsi_label_1 |
|---|---|---|
| 0.0 | 932.0 | 0.58 |
| 1.0 | 369.0 | 1.0 |

## 7. Rata-rata fitur per periode ke- dan label
| periode_ke | label | kunjungan_30h | hari_sejak_kunjungan_terakhir | lama_member_hari |
|---|---|---|---|---|
| 1.0 | 0.0 | 11.71 | 1.88 | 23.36 |
| 1.0 | 1.0 | 11.77 | 1.75 | 23.39 |
| 2.0 | 1.0 | 15.16 | 1.8 | 54.81 |

## 8. Parameter hasil tuning
| model | parameter |
|---|---|
| baseline_mayoritas | {} |
| baseline_aturan | {} |
| logistic_regression | {'clf__C': 0.1} |
| logistic_regression_smote | {} |
| random_forest | {'clf__max_depth': None, 'clf__min_samples_leaf': 5} |
| neural_network | {} |
