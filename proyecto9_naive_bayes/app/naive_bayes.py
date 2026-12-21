"""Clasificador Naïve Bayes Gaussiano implementado desde cero con NumPy.

Teorema de Bayes con independencia condicional de las variables:

    P(clase | x)  ∝  P(clase) · Π_j  N(x_j ; μ_{clase,j}, σ²_{clase,j})

Se trabaja con logaritmos para evitar desbordamiento numérico (underflow).
"""
from typing import Dict, List, Optional, Tuple

import numpy as np


class GaussianNB:
    def __init__(self, var_smoothing: float = 1e-9):
        self.var_smoothing = var_smoothing

    # ------------------------------------------------------------------ ajuste
    def fit(self, X: np.ndarray, y: np.ndarray) -> "GaussianNB":
        self.classes_ = np.array(sorted(set(y.tolist())))
        n_clases, n_vars = len(self.classes_), X.shape[1]
        self.priors_ = np.zeros(n_clases)
        self.medias_ = np.zeros((n_clases, n_vars))
        self.varianzas_ = np.zeros((n_clases, n_vars))
        self.conteos_ = np.zeros(n_clases, dtype=int)

        # Épsilon de estabilidad: fracción de la mayor varianza global (igual que scikit-learn)
        epsilon = max(self.var_smoothing * np.var(X, axis=0).max(), 1e-12)

        for i, c in enumerate(self.classes_):
            Xc = X[y == c]
            self.conteos_[i] = len(Xc)
            self.priors_[i] = len(Xc) / len(X)
            self.medias_[i] = Xc.mean(axis=0)
            self.varianzas_[i] = Xc.var(axis=0) + epsilon  # varianza poblacional (ddof=0)
        return self

    # --------------------------------------------------------------- predicción
    def _log_posterior_no_normalizado(self, X: np.ndarray) -> np.ndarray:
        jll = []
        for i in range(len(self.classes_)):
            log_prior = np.log(self.priors_[i])
            log_verosim = -0.5 * np.sum(np.log(2.0 * np.pi * self.varianzas_[i]))
            log_verosim = log_verosim - 0.5 * np.sum(
                ((X - self.medias_[i]) ** 2) / self.varianzas_[i], axis=1
            )
            jll.append(log_prior + log_verosim)
        return np.array(jll).T  # (n_obs, n_clases)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        jll = self._log_posterior_no_normalizado(X)
        m = jll.max(axis=1, keepdims=True)
        log_norm = m + np.log(np.exp(jll - m).sum(axis=1, keepdims=True))  # log-sum-exp
        return np.exp(jll - log_norm)

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.classes_[np.argmax(self._log_posterior_no_normalizado(X), axis=1)]


# --------------------------------------------------------------------- métricas
def calcular_metricas(y_real: np.ndarray, y_pred: np.ndarray, clases: List[str]) -> Dict:
    idx = {c: i for i, c in enumerate(clases)}
    k = len(clases)
    cm = np.zeros((k, k), dtype=int)
    for real, pred in zip(y_real, y_pred):
        cm[idx[real], idx[pred]] += 1

    por_clase = {}
    for c, i in idx.items():
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        por_clase[c] = {
            "precision": round(float(precision), 6),
            "recall": round(float(recall), 6),
            "f1": round(float(f1), 6),
            "soporte": int(cm[i, :].sum()),
        }
    macro = {
        m: round(float(np.mean([v[m] for v in por_clase.values()])), 6)
        for m in ("precision", "recall", "f1")
    }
    return {
        "exactitud": round(float(np.trace(cm) / cm.sum()), 6),
        "matriz_confusion": {"etiquetas": clases, "valores": cm.tolist()},
        "metricas_por_clase": por_clase,
        "promedio_macro": macro,
    }


# -------------------------------------------------------------- partición train/test
def particion_estratificada(
    y: np.ndarray, proporcion_prueba: float, semilla: Optional[int]
) -> Tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(semilla)
    train_idx, test_idx = [], []
    for c in sorted(set(y.tolist())):
        idx = np.where(y == c)[0]
        rng.shuffle(idx)
        n_test = int(round(len(idx) * proporcion_prueba))
        n_test = min(n_test, len(idx) - 2)  # cada clase conserva >= 2 obs. para entrenar
        n_test = max(n_test, 0)
        test_idx.extend(idx[:n_test])
        train_idx.extend(idx[n_test:])
    return np.array(sorted(train_idx)), np.array(sorted(test_idx))


# ---------------------------------------------------------------- servicio principal
def ejecutar_analisis(
    caracteristicas: List[List[float]],
    etiquetas: List[str],
    nombres_variables: List[str],
    nuevas_observaciones: Optional[List[List[float]]],
    suavizado: float,
    proporcion_prueba: float,
    semilla: Optional[int],
) -> Dict:
    X = np.asarray(caracteristicas, dtype=float)
    y = np.asarray(etiquetas)
    clases = sorted(set(etiquetas))

    if proporcion_prueba > 0:
        tr, te = particion_estratificada(y, proporcion_prueba, semilla)
        if len(te) == 0:
            raise ValueError("La proporción de prueba es demasiado pequeña para el tamaño de los datos")
        X_tr, y_tr, X_te, y_te = X[tr], y[tr], X[te], y[te]
        conjunto_eval = "prueba"
    else:
        X_tr, y_tr = X, y
        X_te, y_te = X, y
        conjunto_eval = "entrenamiento"

    modelo = GaussianNB(var_smoothing=suavizado).fit(X_tr, y_tr)
    clases_modelo = [str(c) for c in modelo.classes_]

    pred = modelo.predict(X_te)
    proba = modelo.predict_proba(X_te)
    evaluacion = calcular_metricas(y_te, pred, clases_modelo)
    evaluacion["conjunto"] = conjunto_eval
    evaluacion["n_observaciones"] = int(len(y_te))
    evaluacion["predicciones"] = [
        {
            "real": str(r),
            "predicha": str(p),
            "probabilidad": round(float(pr.max()), 6),
            "acierto": bool(r == p),
        }
        for r, p, pr in zip(y_te, pred, proba)
    ][:300]

    resultado = {
        "resumen": {
            "n_observaciones_total": int(len(y)),
            "n_entrenamiento": int(len(y_tr)),
            "n_prueba": int(len(y_te)) if proporcion_prueba > 0 else 0,
            "n_variables": int(X.shape[1]),
            "clases": clases_modelo,
        },
        "modelo": {
            "tipo": "Naive Bayes Gaussiano",
            "variables": nombres_variables,
            "probabilidades_a_priori": {
                c: round(float(p), 6) for c, p in zip(clases_modelo, modelo.priors_)
            },
            "medias": {
                c: {v: round(float(m), 6) for v, m in zip(nombres_variables, fila)}
                for c, fila in zip(clases_modelo, modelo.medias_)
            },
            "varianzas": {
                c: {v: round(float(m), 6) for v, m in zip(nombres_variables, fila)}
                for c, fila in zip(clases_modelo, modelo.varianzas_)
            },
        },
        "evaluacion": evaluacion,
        "predicciones_nuevas": [],
    }

    if nuevas_observaciones:
        Xn = np.asarray(nuevas_observaciones, dtype=float)
        pn = modelo.predict_proba(Xn)
        resultado["predicciones_nuevas"] = [
            {
                "observacion": fila,
                "clase_predicha": clases_modelo[int(np.argmax(p))],
                "probabilidades": {c: round(float(v), 6) for c, v in zip(clases_modelo, p)},
            }
            for fila, p in zip(nuevas_observaciones, pn)
        ]
    return resultado
