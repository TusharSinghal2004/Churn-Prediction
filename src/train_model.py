import pandas as pd
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from lifetimes import BetaGeoFitter, GammaGammaFitter
from src.feature_engineering import compute_features_and_labels, derive_churn_window

def train_and_evaluate_store(df_orders: pd.DataFrame, store_id: int, churn_window_override: int = None):
    if len(df_orders) == 0:
        return {"error": "insufficient_data", "details": {"reason": "No orders provided"}}
        
    df = df_orders.copy()
    df['order_date'] = pd.to_datetime(df['order_date'])
    
    if churn_window_override is not None:
        churn_window_days = churn_window_override
    else:
        # Freeze the business horizon using only early history, before evaluation periods.
        initial_end = df['order_date'].min() + (df['order_date'].max() - df['order_date'].min()) / 4
        churn_window_days = derive_churn_window(df[df['order_date'] <= initial_end])
    
    max_date = df['order_date'].max()
    min_date = df['order_date'].min()
    
    train_snapshot = max_date - pd.Timedelta(days=3 * churn_window_days)
    calibration_snapshot = max_date - pd.Timedelta(days=2 * churn_window_days)
    val_snapshot = max_date - pd.Timedelta(days=churn_window_days)
    
    if train_snapshot <= min_date or (churn_window_override is None and train_snapshot < initial_end):
        return {
            "error": "insufficient_data",
            "details": {
                "required_days": (4 if churn_window_override is None else 3) * churn_window_days,
                "actual_days": (max_date - min_date).days
            }
        }
        
    df_train = compute_features_and_labels(df, train_snapshot, churn_window_days)
    df_cal = compute_features_and_labels(df, calibration_snapshot, churn_window_days)
    df_val = compute_features_and_labels(df, val_snapshot, churn_window_days)
    df_current = compute_features_and_labels(df, max_date + pd.Timedelta(microseconds=1), churn_window_days)
    
    df_train = pd.get_dummies(df_train, columns=['channel'], dummy_na=False)
    df_cal = pd.get_dummies(df_cal, columns=['channel'], dummy_na=False)
    df_val = pd.get_dummies(df_val, columns=['channel'], dummy_na=False)
    df_current = pd.get_dummies(df_current, columns=['channel'], dummy_na=False)
    
    features = [c for c in df_train.columns if c not in ['customer_id', 'is_churned']]
    for f in features:
        if f not in df_cal.columns: df_cal[f] = 0
        if f not in df_val.columns: df_val[f] = 0
        if f not in df_current.columns: df_current[f] = 0
        
    X_train, y_train = df_train[features], df_train['is_churned']
    X_cal, y_cal = df_cal[features], df_cal['is_churned']
    X_val, y_val = df_val[features], df_val['is_churned']
    
    if len(y_train) < 50 or any(y.value_counts().reindex([0, 1], fill_value=0).min() < 5 for y in [y_train, y_cal, y_val]):
        return {
            "error": "insufficient_data",
            "details": {
                "train_samples": len(y_train),
                "train_churns": int(y_train.sum()),
                "val_churns": int(y_val.sum()),
                "required_train_samples": 50,
                "required_churns": 5
            }
        }
        
    base_model = make_pipeline(
        StandardScaler(),
        LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42),
    )
    base_model.fit(X_train, y_train)
    calibrated_model = CalibratedClassifierCV(base_model, method='sigmoid', cv="prefit")
    calibrated_model.fit(X_cal, y_cal)
    
    preds_prob = calibrated_model.predict_proba(X_val)[:, 1]
    roc_auc = roc_auc_score(y_val, preds_prob)
    pr_auc = average_precision_score(y_val, preds_prob)
    brier = brier_score_loss(y_val, preds_prob)
    
    # Precision/Recall at top 10% risk
    val_results = pd.DataFrame({'prob': preds_prob, 'true': y_val})
    val_results = val_results.sort_values('prob', ascending=False)
    top_10_idx = int(len(val_results) * 0.10)
    top_10 = val_results.iloc[:top_10_idx]
    precision_top10 = top_10['true'].mean() if len(top_10) > 0 else 0
    recall_top10 = top_10['true'].sum() / y_val.sum() if y_val.sum() > 0 else 0
    
    # 10-bin reliability data
    bins = np.linspace(0, 1, 11)
    binned = pd.cut(preds_prob, bins=bins, labels=False, include_lowest=True)
    reliability = []
    for i in range(10):
        bin_mask = binned == i
        if bin_mask.sum() > 0:
            reliability.append({
                "mean_pred": float(preds_prob[bin_mask].mean()),
                "fraction_pos": float(y_val.iloc[np.where(bin_mask)[0]].mean()),
                "count": int(bin_mask.sum())
            })
    
    metrics = {
        "evaluation": "untouched temporal holdout",
        "model_type": "logistic_regression",
        "train_snapshot": train_snapshot.isoformat(),
        "calibration_snapshot": calibration_snapshot.isoformat(),
        "test_snapshot": val_snapshot.isoformat(),
        "scoring_as_of": max_date.isoformat(),
        "roc_auc": float(roc_auc),
        "pr_auc": float(pr_auc),
        "brier_score": float(brier),
        "precision_top10": float(precision_top10),
        "recall_top10": float(recall_top10),
        "class_balance": float(y_val.mean()),
        "reliability": reliability
    }
    
    X_current = df_current[features]
    scaler = base_model.named_steps["standardscaler"]
    coefficients = base_model.named_steps["logisticregression"].coef_[0]
    # Contributions to the uncalibrated log odds relative to average training features.
    contributions = scaler.transform(X_current) * coefficients
    current_probs = calibrated_model.predict_proba(X_current)[:, 1]
    
    try:
        from lifetimes.utils import summary_data_from_transaction_data
        rfm = summary_data_from_transaction_data(df, 'customer_id', 'order_date', monetary_value_col='order_value', observation_period_end=max_date)
        bgf = BetaGeoFitter(penalizer_coef=0.0)
        bgf.fit(rfm['frequency'], rfm['recency'], rfm['T'])
        
        returning_customers_summary = rfm[rfm['frequency'] > 0]
        ggf = GammaGammaFitter(penalizer_coef=0)
        ggf.fit(returning_customers_summary['frequency'], returning_customers_summary['monetary_value'])
        
        clv_preds = ggf.customer_lifetime_value(
            bgf, rfm['frequency'], rfm['recency'], rfm['T'], rfm['monetary_value'],
            time=1, discount_rate=0.01
        )
        clv_dict = clv_preds.to_dict()
        
        expected_purchases = bgf.conditional_expected_number_of_purchases_up_to_time(
            t=30, # expected in next 30 days
            frequency=rfm['frequency'],
            recency=rfm['recency'],
            T=rfm['T']
        )
        expected_purchases_dict = expected_purchases.to_dict()
    except Exception as e:
        clv_dict = {}
        expected_purchases_dict = {}

    predictions = []
    for i, row in df_current.iterrows():
        cid = row['customer_id']
        prob = float(current_probs[i])
        
        customer_contributions = contributions[i]
        top_indices = np.argsort(-np.abs(customer_contributions))[:3]
        top_features = [features[idx] for idx in top_indices]
        
        clv = clv_dict.get(cid)
        clv = float(clv) if clv is not None and np.isfinite(clv) else None
        expected_p = expected_purchases_dict.get(cid, 0.0)
        # simplistic expected next order date estimate
        if expected_p > 0:
            days_until = min(365, int(30 / expected_p))
            expected_date = (max_date + pd.Timedelta(days=days_until)).isoformat()
        else:
            expected_date = None
        
        predictions.append({
            "customer_id": cid,
            "churn_probability": prob,
            "predicted_clv": clv,
            "expected_next_order_date": expected_date,
            "top_features": top_features,
            "risk_drivers": [{"feature": features[idx], "contribution": float(customer_contributions[idx])} for idx in top_indices if customer_contributions[idx] > 0],
        })
        
    return {
        "_model": calibrated_model,
        "_features": features,
        "metrics": metrics,
        "churn_window_days": churn_window_days,
        "predictions": predictions,
        "n_customers": len(df_current),
        "churn_rate": float(y_val.mean())
    }
