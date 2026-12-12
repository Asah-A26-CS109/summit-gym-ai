# Perbandingan model — 2026-12-12T20:45:47

> Data dummy. Angka di bawah adalah bukti proses dan keterbatasan data, bukan performa model pada data asli.

- Periode berlabel: **2902** (latih 2323, uji 579, dipisah per member)
- Pembagian latih/uji: split resmi DS (data/split)
- Proporsi label 1 (tidak memperpanjang): **0.346** -> baseline PR-AUC ≈ 0.346
- Akhir data: 2026-11-22 · hash data: `e20957210fceea82` · seed 42
- Metrik utama pemilihan: `f1_macro` (rata-rata 5-fold CV di data latih)
- **Model terpilih: `random_forest`** · parameter: `{'clf__max_depth': 4, 'clf__min_samples_leaf': 20}`
- Ambang klasifikasi 0,5; label risiko memakai ambang {'sedang': 0.4, 'tinggi': 0.7}
- `isolation_forest` adalah pembanding anomaly detection (dilatih tanpa label); dievaluasi, tetapi tidak ikut dipilih

## 1. Cross-validation 5-fold (data latih, StratifiedGroupKFold per member)
| model | precision_1 | recall_1 | f1_1 | f1_macro | f1_weighted | pr_auc | roc_auc |
|---|---|---|---|---|---|---|---|
| baseline_mayoritas | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.395 ± 0.004 | 0.517 ± 0.012 | 0.346 ± 0.010 | 0.500 ± 0.000 |
| baseline_aturan | 0.617 ± 0.044 | 0.536 ± 0.086 | 0.569 ± 0.047 | 0.681 ± 0.026 | 0.716 ± 0.022 | 0.606 ± 0.033 | 0.756 ± 0.029 |
| logistic_regression | 0.549 ± 0.022 | 0.715 ± 0.031 | 0.621 ± 0.023 | 0.685 ± 0.022 | 0.705 ± 0.023 | 0.650 ± 0.027 | 0.767 ± 0.026 |
| logistic_regression_smote | 0.547 ± 0.024 | 0.716 ± 0.034 | 0.620 ± 0.024 | 0.683 ± 0.023 | 0.702 ± 0.024 | 0.651 ± 0.032 | 0.767 ± 0.026 |
| random_forest | 0.570 ± 0.019 | 0.674 ± 0.052 | 0.618 ± 0.031 | 0.693 ± 0.022 | 0.716 ± 0.021 | 0.636 ± 0.045 | 0.759 ± 0.029 |
| neural_network | 0.532 ± 0.008 | 0.718 ± 0.069 | 0.610 ± 0.022 | 0.671 ± 0.008 | 0.690 ± 0.005 | 0.634 ± 0.023 | 0.758 ± 0.022 |
| isolation_forest | 0.328 ± 0.030 | 0.330 ± 0.029 | 0.327 ± 0.016 | 0.483 ± 0.025 | 0.531 ± 0.030 | 0.369 ± 0.026 | 0.474 ± 0.026 |

## 2. Data uji 20% (dievaluasi sekali, model dilatih ulang di seluruh data latih)
| model | precision_1 | recall_1 | f1_1 | f1_macro | f1_weighted | pr_auc | roc_auc |
|---|---|---|---|---|---|---|---|
| baseline_mayoritas | 0.0 | 0.0 | 0.0 | 0.395 | 0.516 | 0.347 | 0.5 |
| baseline_aturan | 0.603 | 0.657 | 0.629 | 0.709 | 0.733 | 0.619 | 0.778 |
| logistic_regression | 0.558 | 0.736 | 0.635 | 0.695 | 0.713 | 0.644 | 0.785 |
| logistic_regression_smote | 0.563 | 0.736 | 0.638 | 0.698 | 0.716 | 0.644 | 0.785 |
| random_forest | 0.573 | 0.701 | 0.631 | 0.699 | 0.72 | 0.644 | 0.784 |
| neural_network | 0.523 | 0.776 | 0.625 | 0.671 | 0.685 | 0.619 | 0.778 |
| isolation_forest | 0.291 | 0.323 | 0.307 | 0.453 | 0.498 | 0.34 | 0.441 |

## 3. Tes sanitas: label diacak (seharusnya turun ke level acak, ROC-AUC ≈ 0,5)
| model | precision_1 | recall_1 | f1_1 | f1_macro | f1_weighted | pr_auc | roc_auc |
|---|---|---|---|---|---|---|---|
| logistic_regression | 0.365 ± 0.029 | 0.504 ± 0.040 | 0.422 ± 0.023 | 0.507 ± 0.027 | 0.533 ± 0.033 | 0.370 ± 0.016 | 0.529 ± 0.015 |
| logistic_regression_smote | 0.363 ± 0.020 | 0.509 ± 0.057 | 0.423 ± 0.025 | 0.505 ± 0.013 | 0.531 ± 0.019 | 0.373 ± 0.023 | 0.527 ± 0.016 |
| random_forest | 0.350 ± 0.026 | 0.466 ± 0.040 | 0.399 ± 0.020 | 0.494 ± 0.029 | 0.524 ± 0.036 | 0.352 ± 0.026 | 0.506 ± 0.029 |
| neural_network | 0.353 ± 0.037 | 0.423 ± 0.066 | 0.383 ± 0.041 | 0.501 ± 0.036 | 0.537 ± 0.040 | 0.359 ± 0.008 | 0.513 ± 0.035 |
| isolation_forest | 0.354 ± 0.025 | 0.367 ± 0.053 | 0.359 ± 0.034 | 0.505 ± 0.012 | 0.550 ± 0.013 | 0.357 ± 0.015 | 0.502 ± 0.018 |

## 4. Ablation: tanpa jumlah_perpanjangan, lama_member_hari
Jika performa turun ke level baseline, berarti sinyal hanya berasal dari riwayat perpanjangan,
bukan dari perilaku kunjungan.

| model | precision_1 | recall_1 | f1_1 | f1_macro | f1_weighted | pr_auc | roc_auc |
|---|---|---|---|---|---|---|---|
| logistic_regression | 0.552 ± 0.036 | 0.705 ± 0.060 | 0.619 ± 0.040 | 0.685 ± 0.032 | 0.706 ± 0.031 | 0.643 ± 0.031 | 0.763 ± 0.028 |
| logistic_regression_smote | 0.549 ± 0.037 | 0.701 ± 0.058 | 0.615 ± 0.040 | 0.682 ± 0.033 | 0.703 ± 0.033 | 0.644 ± 0.032 | 0.762 ± 0.028 |
| random_forest | 0.569 ± 0.027 | 0.659 ± 0.054 | 0.611 ± 0.037 | 0.689 ± 0.027 | 0.714 ± 0.025 | 0.637 ± 0.034 | 0.757 ± 0.030 |
| neural_network | 0.550 ± 0.029 | 0.684 ± 0.061 | 0.609 ± 0.039 | 0.681 ± 0.029 | 0.703 ± 0.027 | 0.629 ± 0.034 | 0.759 ± 0.028 |
| isolation_forest | 0.379 ± 0.032 | 0.384 ± 0.031 | 0.380 ± 0.020 | 0.523 ± 0.019 | 0.567 ± 0.020 | 0.421 ± 0.022 | 0.542 ± 0.016 |

## 4b. Tanpa fitur tren (frekuensi_10h_terakhir, tren_kunjungan)
Bandingkan dengan bagian 1. Selisihnya adalah sumbangan fitur tren kunjungan.

| model | precision_1 | recall_1 | f1_1 | f1_macro | f1_weighted | pr_auc | roc_auc |
|---|---|---|---|---|---|---|---|
| logistic_regression | 0.549 ± 0.026 | 0.708 ± 0.041 | 0.618 ± 0.025 | 0.683 ± 0.023 | 0.704 ± 0.024 | 0.648 ± 0.027 | 0.766 ± 0.027 |
| logistic_regression_smote | 0.545 ± 0.026 | 0.707 ± 0.044 | 0.615 ± 0.026 | 0.680 ± 0.024 | 0.700 ± 0.025 | 0.649 ± 0.030 | 0.765 ± 0.026 |
| random_forest | 0.568 ± 0.031 | 0.653 ± 0.037 | 0.607 ± 0.030 | 0.687 ± 0.026 | 0.711 ± 0.027 | 0.633 ± 0.046 | 0.755 ± 0.029 |
| neural_network | 0.539 ± 0.014 | 0.702 ± 0.064 | 0.608 ± 0.025 | 0.674 ± 0.015 | 0.695 ± 0.016 | 0.635 ± 0.030 | 0.760 ± 0.027 |
| isolation_forest | 0.356 ± 0.025 | 0.365 ± 0.049 | 0.358 ± 0.024 | 0.505 ± 0.016 | 0.550 ± 0.018 | 0.403 ± 0.029 | 0.515 ± 0.022 |

## 4c. Pengaruh penanganan ketidakseimbangan kelas dan tuning
Proporsi label 1 = 0.346 (tidak seimbang, sekitar 1 : 2). Dibandingkan: tanpa penanganan,
`class_weight="balanced"`, SMOTE (hanya di dalam fold latih), dan hasil tuning GridSearchCV.

| model | precision_1 | recall_1 | f1_1 | f1_macro | f1_weighted | pr_auc | roc_auc |
|---|---|---|---|---|---|---|---|
| lr_tanpa_penanganan (C=1) | 0.647 ± 0.036 | 0.476 ± 0.028 | 0.548 ± 0.026 | 0.677 ± 0.019 | 0.717 ± 0.019 | 0.649 ± 0.028 | 0.767 ± 0.026 |
| lr_class_weight (C=1) | 0.549 ± 0.022 | 0.715 ± 0.034 | 0.621 ± 0.024 | 0.684 ± 0.022 | 0.704 ± 0.023 | 0.651 ± 0.032 | 0.767 ± 0.026 |
| lr_smote (C=1) | 0.547 ± 0.024 | 0.716 ± 0.034 | 0.620 ± 0.024 | 0.683 ± 0.023 | 0.702 ± 0.024 | 0.651 ± 0.032 | 0.767 ± 0.026 |
| lr_class_weight + tuning | 0.549 ± 0.022 | 0.715 ± 0.031 | 0.621 ± 0.023 | 0.685 ± 0.022 | 0.705 ± 0.023 | 0.650 ± 0.027 | 0.767 ± 0.026 |
| rf_tanpa_penanganan (default) | 0.621 ± 0.060 | 0.461 ± 0.044 | 0.528 ± 0.047 | 0.662 ± 0.035 | 0.703 ± 0.033 | 0.608 ± 0.053 | 0.735 ± 0.034 |
| rf_class_weight (default) | 0.557 ± 0.027 | 0.604 ± 0.038 | 0.579 ± 0.025 | 0.670 ± 0.022 | 0.698 ± 0.024 | 0.608 ± 0.054 | 0.735 ± 0.033 |
| rf_class_weight + tuning | 0.570 ± 0.019 | 0.674 ± 0.052 | 0.618 ± 0.031 | 0.693 ± 0.022 | 0.716 ± 0.021 | 0.636 ± 0.045 | 0.759 ± 0.029 |

## 5. Hanya periode pertama (semua fitur) — uji penentu sinyal perilaku
Di periode pertama semua member punya riwayat yang sama (belum pernah memperpanjang), jadi
pembeda yang tersisa hanya perilaku kunjungan. Jika di subset ini ROC-AUC ≈ 0,5, berarti
perilaku kunjungan tidak membawa sinyal.

| model | precision_1 | recall_1 | f1_1 | f1_macro | f1_weighted | pr_auc | roc_auc |
|---|---|---|---|---|---|---|---|
| baseline_mayoritas | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.342 ± 0.016 | 0.356 ± 0.044 | 0.480 ± 0.038 | 0.500 ± 0.000 |
| baseline_aturan | 0.631 ± 0.032 | 0.670 ± 0.108 | 0.647 ± 0.065 | 0.652 ± 0.048 | 0.654 ± 0.049 | 0.680 ± 0.035 | 0.713 ± 0.043 |
| logistic_regression | 0.659 ± 0.029 | 0.647 ± 0.096 | 0.650 ± 0.056 | 0.667 ± 0.033 | 0.669 ± 0.033 | 0.723 ± 0.050 | 0.727 ± 0.041 |
| logistic_regression_smote | 0.648 ± 0.021 | 0.643 ± 0.099 | 0.643 ± 0.057 | 0.659 ± 0.029 | 0.661 ± 0.028 | 0.725 ± 0.048 | 0.727 ± 0.040 |
| random_forest | 0.655 ± 0.020 | 0.663 ± 0.105 | 0.656 ± 0.061 | 0.668 ± 0.037 | 0.670 ± 0.037 | 0.719 ± 0.049 | 0.726 ± 0.045 |
| neural_network | 0.634 ± 0.018 | 0.707 ± 0.095 | 0.667 ± 0.051 | 0.661 ± 0.041 | 0.663 ± 0.042 | 0.712 ± 0.048 | 0.721 ± 0.052 |
| isolation_forest | 0.490 ± 0.045 | 0.522 ± 0.059 | 0.504 ± 0.040 | 0.509 ± 0.038 | 0.509 ± 0.037 | 0.543 ± 0.041 | 0.526 ± 0.024 |

## 6. Label per jumlah perpanjangan sebelumnya
| jumlah_perpanjangan | n | proporsi_label_1 |
|---|---|---|
| 0.0 | 932.0 | 0.476 |
| 1.0 | 547.0 | 0.411 |
| 2.0 | 350.0 | 0.303 |
| 3.0 | 259.0 | 0.278 |
| 4.0 | 189.0 | 0.233 |
| 5.0 | 150.0 | 0.213 |
| 6.0 | 115.0 | 0.13 |
| 7.0 | 93.0 | 0.151 |
| 8.0 | 74.0 | 0.23 |
| 9.0 | 53.0 | 0.189 |
| 10.0 | 41.0 | 0.195 |
| 11.0 | 33.0 | 0.182 |
| 12.0 | 26.0 | 0.269 |
| 13.0 | 15.0 | 0.133 |
| 14.0 | 10.0 | 0.0 |
| 15.0 | 8.0 | 0.125 |
| 16.0 | 3.0 | 0.333 |
| 17.0 | 2.0 | 0.0 |
| 18.0 | 1.0 | 0.0 |
| 19.0 | 1.0 | 0.0 |

## 7. Rata-rata fitur per periode ke- dan label
| periode_ke | label | kunjungan_30h | hari_sejak_kunjungan_terakhir | frekuensi_10h_terakhir | tren_kunjungan | lama_member_hari |
|---|---|---|---|---|---|---|
| 1.0 | 0.0 | 8.91 | 4.06 | 2.55 | -0.17 | 23.34 |
| 1.0 | 1.0 | 5.26 | 10.7 | 1.43 | -0.23 | 23.42 |
| 2.0 | 0.0 | 12.06 | 3.25 | 2.99 | -0.18 | 57.95 |
| 2.0 | 1.0 | 7.07 | 7.29 | 1.66 | -0.15 | 59.85 |
| 3.0 | 0.0 | 12.73 | 3.22 | 3.0 | -0.33 | 92.18 |
| 3.0 | 1.0 | 7.84 | 6.66 | 1.7 | -0.48 | 96.23 |
| 4.0 | 0.0 | 13.23 | 2.72 | 3.17 | -0.21 | 127.05 |
| 4.0 | 1.0 | 8.56 | 5.78 | 1.8 | -0.55 | 129.5 |
| 5.0 | 0.0 | 13.77 | 3.23 | 3.28 | -0.18 | 161.27 |
| 5.0 | 1.0 | 8.43 | 6.52 | 1.58 | -0.73 | 161.57 |
| 6.0 | 0.0 | 13.51 | 3.12 | 3.11 | -0.4 | 193.3 |
| 6.0 | 1.0 | 8.59 | 6.53 | 1.82 | -0.52 | 199.44 |
| 7.0 | 0.0 | 13.91 | 3.09 | 3.32 | -0.24 | 226.76 |
| 7.0 | 1.0 | 8.53 | 9.0 | 2.43 | 0.37 | 235.8 |
| 8.0 | 0.0 | 14.13 | 2.71 | 3.34 | -0.35 | 260.97 |
| 8.0 | 1.0 | 6.14 | 9.5 | 1.15 | -0.5 | 264.14 |
| 9.0 | 0.0 | 15.42 | 2.54 | 3.66 | -0.37 | 294.07 |
| 9.0 | 1.0 | 12.35 | 2.88 | 2.8 | -0.29 | 293.94 |
| 10.0 | 0.0 | 14.81 | 2.77 | 3.43 | -0.63 | 327.19 |
| 10.0 | 1.0 | 11.1 | 4.7 | 2.17 | -0.49 | 332.4 |
| 11.0 | 0.0 | 14.55 | 2.82 | 3.31 | -0.45 | 362.09 |
| 11.0 | 1.0 | 11.12 | 4.25 | 2.1 | -0.7 | 362.0 |
| 12.0 | 0.0 | 15.26 | 2.7 | 3.66 | -0.18 | 394.67 |
| 12.0 | 1.0 | 9.83 | 11.33 | 1.87 | -0.58 | 404.5 |
| 13.0 | 0.0 | 15.05 | 2.89 | 3.98 | 0.48 | 428.05 |
| 13.0 | 1.0 | 9.86 | 4.29 | 2.2 | -0.2 | 431.0 |
| 14.0 | 0.0 | 15.23 | 3.15 | 3.28 | -0.48 | 466.31 |
| 14.0 | 1.0 | 4.5 | 1.5 | 1.75 | 0.7 | 447.0 |
| 15.0 | 0.0 | 16.6 | 2.4 | 4.13 | 0.0 | 492.2 |
| 16.0 | 0.0 | 15.43 | 2.0 | 3.9 | 0.3 | 531.0 |
| 16.0 | 1.0 | 7.0 | 2.0 | 0.7 | -0.7 | 506.0 |
| 17.0 | 0.0 | 14.0 | 1.5 | 3.5 | 0.0 | 575.5 |
| 17.0 | 1.0 | 11.0 | 6.0 | 2.1 | -0.7 | 585.0 |
| 18.0 | 0.0 | 19.0 | 1.0 | 4.55 | 0.0 | 608.5 |
| 19.0 | 0.0 | 14.0 | 1.0 | 2.1 | -1.4 | 630.0 |
| 20.0 | 0.0 | 15.0 | 3.0 | 2.8 | -1.4 | 662.0 |

## 8. Parameter hasil tuning
| model | parameter |
|---|---|
| baseline_mayoritas | {} |
| baseline_aturan | {} |
| logistic_regression | {'clf__C': 10.0} |
| logistic_regression_smote | {} |
| random_forest | {'clf__max_depth': 4, 'clf__min_samples_leaf': 20} |
| neural_network | {} |
| isolation_forest | {} |
