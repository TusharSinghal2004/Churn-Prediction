import pandas as pd
import pytest
from src.feature_engineering import compute_features_and_labels

def test_no_data_leakage():
    data = {
        'customer_id': ['C1', 'C1', 'C1', 'C2', 'C2'],
        'order_date': ['2023-01-01', '2023-02-01', '2023-04-01', '2023-01-15', '2023-05-01'],
        'order_value': [100.0, 150.0, 200.0, 50.0, 120.0],
        'discount_used': [0, 1, 0, 0, 1],
        'product_category': ['A', 'B', 'A', 'C', 'B'],
        'signup_date': ['2023-01-01', '2023-01-01', '2023-01-01', '2023-01-15', '2023-01-15'],
        'channel': ['Web', 'Web', 'Web', 'App', 'App']
    }
    df = pd.DataFrame(data)
    df['order_date'] = pd.to_datetime(df['order_date'])
    df['signup_date'] = pd.to_datetime(df['signup_date'])
    
    df_features_full = compute_features_and_labels(df, '2023-03-01', churn_window_days=90)
    
    df_history = df[df['order_date'] < '2023-03-01']
    df_features_history = compute_features_and_labels(df_history, '2023-03-01', churn_window_days=90)
    
    features = [c for c in df_features_full.columns if c not in ['customer_id', 'is_churned']]
    
    pd.testing.assert_frame_equal(
        df_features_full[features].sort_index(axis=1),
        df_features_history[features].sort_index(axis=1)
    )
    
    c1_churn = df_features_full[df_features_full['customer_id'] == 'C1']['is_churned'].iloc[0]
    c2_churn = df_features_full[df_features_full['customer_id'] == 'C2']['is_churned'].iloc[0]
    
    assert c1_churn == 0
    assert c2_churn == 0
