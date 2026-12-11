"""Definisi model pembanding: baseline, Logistic Regression, Random Forest, Neural Network (Keras),
serta Isolation Forest sebagai pembanding pendekatan anomaly detection (saran advisor)."""

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.utils.class_weight import compute_class_weight

from pipeline.features import build_preprocessor

SEED = 42


class BaselineAturan(BaseEstimator, ClassifierMixin):
    """Aturan satu fitur: skor = proporsi label 1 di data latih untuk kelompok kunjungan_30h yang sama.

    Ini setara dengan aturan admin "member yang jarang datang berisiko tidak memperpanjang".
    Model lain baru berarti jika lebih baik dari aturan ini.
    Kelompok yang tidak ada di data latih memakai proporsi label 1 keseluruhan.
    Menerima DataFrame mentah (tanpa preprocessor).
    """

    BATAS_KELOMPOK = (0, 2, 4, 6, 8, 10, 12, 15, 20)

    def _kelompok(self, X):
        nilai = X["kunjungan_30h"].fillna(0).to_numpy()
        return np.searchsorted(self.BATAS_KELOMPOK, nilai, side="right")

    def fit(self, X, y):
        y = np.asarray(y)
        k = self._kelompok(X)
        self.classes_ = np.array([0, 1])
        self.p_umum_ = float(y.mean())
        self.p_kelompok_ = {int(g): float(y[k == g].mean()) for g in np.unique(k)}
        return self

    def predict_proba(self, X):
        p = np.array([self.p_kelompok_.get(int(g), self.p_umum_) for g in self._kelompok(X)])
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)


class AnomaliIsolationForest(BaseEstimator, ClassifierMixin):
    """Pembanding anomaly detection: member yang tidak memperpanjang dianggap anomali.

    Isolation Forest dilatih TANPA label (unsupervised) pada semua periode latih.
    Label hanya dipakai untuk satu hal: ambang, yaitu proporsi periode yang ditandai berisiko
    = proporsi label 1 di data latih. Skor anomali diubah ke 0..1 dengan sigmoid di sekitar
    ambang; urutan skor tidak berubah, jadi ROC-AUC dan PR-AUC sama dengan skor mentahnya.
    """

    def __init__(self, n_estimators=300, random_state=SEED):
        self.n_estimators = n_estimators
        self.random_state = random_state

    def _skor(self, X):
        return -self.model_.score_samples(X)  # makin besar = makin anomali

    def fit(self, X, y):
        y = np.asarray(y)
        self.classes_ = np.array([0, 1])
        self.model_ = IsolationForest(
            n_estimators=self.n_estimators, random_state=self.random_state
        ).fit(X)
        s = self._skor(X)
        self.ambang_ = float(np.quantile(s, 1 - y.mean()))
        self.skala_ = float(s.std()) or 1.0
        return self

    def predict_proba(self, X):
        z = 4 * (self._skor(X) - self.ambang_) / self.skala_
        p = 1 / (1 + np.exp(-z))
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)


class KerasMLP(BaseEstimator, ClassifierMixin):
    """MLP kecil berbasis TensorFlow/Keras dengan antarmuka scikit-learn."""

    def __init__(self, unit=(16, 8), dropout=0.2, lr=1e-3, epochs=200, batch_size=32,
                 patience=20, class_weight="balanced", seed=SEED):
        self.unit = unit
        self.dropout = dropout
        self.lr = lr
        self.epochs = epochs
        self.batch_size = batch_size
        self.patience = patience
        self.class_weight = class_weight
        self.seed = seed

    def _bangun(self, n_fitur):
        import tensorflow as tf

        tf.keras.utils.set_random_seed(self.seed)
        lapisan = [tf.keras.Input(shape=(n_fitur,))]
        for u in self.unit:
            lapisan.append(tf.keras.layers.Dense(u, activation="relu"))
            if self.dropout:
                lapisan.append(tf.keras.layers.Dropout(self.dropout))
        lapisan.append(tf.keras.layers.Dense(1, activation="sigmoid"))
        model = tf.keras.Sequential(lapisan)
        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=self.lr),
            loss="binary_crossentropy",
            metrics=[tf.keras.metrics.AUC(name="auc")],
        )
        return model

    def fit(self, X, y):
        import tensorflow as tf

        X = np.asarray(X, dtype="float32")
        y = np.asarray(y).astype("float32")
        self.classes_ = np.array([0, 1])
        bobot = None
        if self.class_weight == "balanced":
            w = compute_class_weight("balanced", classes=np.array([0, 1]), y=y.astype(int))
            bobot = {0: float(w[0]), 1: float(w[1])}
        self.model_ = self._bangun(X.shape[1])
        self.model_.fit(
            X, y,
            epochs=self.epochs,
            batch_size=self.batch_size,
            validation_split=0.2,
            class_weight=bobot,
            callbacks=[tf.keras.callbacks.EarlyStopping(
                monitor="val_loss", patience=self.patience, restore_best_weights=True
            )],
            verbose=0,
        )
        return self

    def predict_proba(self, X):
        p = self.model_.predict(np.asarray(X, dtype="float32"), verbose=0).reshape(-1)
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)


def buat_model(nama: str, fitur_numerik=None, **param):
    """Pipeline lengkap (preprocessor + estimator) untuk nama model tertentu."""
    if nama == "baseline_mayoritas":
        return DummyClassifier(strategy="most_frequent")
    if nama == "baseline_aturan":
        return BaselineAturan()
    pre = build_preprocessor(fitur_numerik)
    if nama == "logistic_regression":
        est = LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)
    elif nama == "logistic_regression_smote":
        from imblearn.over_sampling import SMOTE
        from imblearn.pipeline import Pipeline as ImbPipeline

        return ImbPipeline([
            ("pre", pre),
            ("smote", SMOTE(random_state=SEED)),
            ("clf", LogisticRegression(max_iter=2000, random_state=SEED)),
        ]).set_params(**param)
    elif nama == "random_forest":
        est = RandomForestClassifier(
            n_estimators=300, class_weight="balanced", min_samples_leaf=5,
            random_state=SEED, n_jobs=-1,
        )
    elif nama == "neural_network":
        est = KerasMLP()
    elif nama == "isolation_forest":
        est = AnomaliIsolationForest()
    else:
        raise ValueError(f"Model tidak dikenal: {nama}")
    return Pipeline([("pre", pre), ("clf", est)]).set_params(**param)


GRID_TUNING = {
    "logistic_regression": {"clf__C": [0.01, 0.1, 1.0, 10.0]},
    "random_forest": {"clf__max_depth": [None, 4, 8], "clf__min_samples_leaf": [1, 5, 20]},
}
