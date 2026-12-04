"""SHAP-based per-customer churn driver extraction."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
import shap

MODEL_DIR = Path("models")


@lru_cache(maxsize=1)
def _load_artifacts():
    model = joblib.load(MODEL_DIR / "xgboost_churn_model.pkl")
    feature_list = joblib.load(MODEL_DIR / "feature_columns.pkl")
    with open(MODEL_DIR / "model_metadata.json") as f:
        metadata = json.load(f)
    return model, feature_list, metadata


def _vectorize(profile: Dict[str, Any], feature_list: List[str]) -> pd.DataFrame:
    """Align incoming profile to training feature order."""
    row: Dict[str, Any] = {}
    for key, val in profile.items():
        row[key] = val
    return pd.DataFrame([row])


def _preprocess(df: pd.DataFrame, feature_list: List[str]) -> pd.DataFrame:
    """Apply the same encoding used at training time."""
    if 'channel' in df.columns:
        df = pd.get_dummies(df, columns=['channel'], dummy_na=False)
    return df


def _align_columns(X: pd.DataFrame, feature_list: List[str]) -> pd.DataFrame:
    for col in feature_list:
        if col not in X.columns:
            X[col] = 0
    return X[feature_list]


def top_drivers(
    profile: Dict[str, Any],
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """Return top SHAP drivers for a single customer profile."""
    model, feature_list, _ = _load_artifacts()
    X_raw = _vectorize(profile, feature_list)
    X_enc = _preprocess(X_raw, feature_list)
    X = _align_columns(X_enc, feature_list)

    # Use shap.TreeExplainer (assuming model is XGBoost or similar tree-based)
    # If the loaded model is CalibratedClassifierCV, we might need to extract the base estimator
    # Let's handle it gracefully:
    try:
        explainer = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(X)
    except Exception:
        # fallback for calibrated models
        if hasattr(model, "calibrated_classifiers_"):
            # just use the first base estimator for SHAP
            explainer = shap.TreeExplainer(model.calibrated_classifiers_[0].estimator)
            shap_values = explainer.shap_values(X)
        else:
            # fallback kernel explainer
            explainer = shap.KernelExplainer(model.predict_proba, shap.sample(X, 10))
            shap_values = explainer.shap_values(X)[1] # class 1

    # Binary classifier: shap_values may be list [class0, class1]
    if isinstance(shap_values, list):
        shap_values = shap_values[1]
    shap_values = np.asarray(shap_values).reshape(-1)

    feature_names = X.columns.tolist()
    pairs = sorted(
        zip(feature_names, shap_values),
        key=lambda p: abs(p[1]),
        reverse=True,
    )[:top_k]

    return [
        {
            "feature": name,
            "shap_value": float(val),
            "feature_value": profile.get(name, X.iloc[0][name]),
        }
        for name, val in pairs
    ]

def predict_single(profile: Dict[str, Any]) -> float:
    """Call your existing predict pipeline for one customer."""
    model, feature_list, _ = _load_artifacts()
    X_raw = _vectorize(profile, feature_list)
    X_enc = _preprocess(X_raw, feature_list)
    X = _align_columns(X_enc, feature_list)

    prob = model.predict_proba(X)[0, 1]
    return float(prob)
