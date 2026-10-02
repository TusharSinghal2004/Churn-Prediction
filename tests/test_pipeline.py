import pandas as pd
import numpy as np
from src.feature_engineering import compute_features_and_labels

def test_feature_engineering_no_leakage():
    # Create small mock dataset
    df = pd.DataFrame({
        'customer_id': [1, 1, 2],
        'order_id': [101, 102, 103],
        'order_date': pd.to_datetime(['2023-01-01', '2023-05-01', '2023-02-01']),
        'order_value': [50.0, 100.0, 20.0],
        'product_category': ['A', 'B', 'A'],
        'discount_used': [False, True, False],
        'channel': ['organic', 'organic', 'email'],
        'signup_date': pd.to_datetime(['2022-12-01', '2022-12-01', '2023-01-15'])
    })
    
    # Snapshot date is 2023-03-01
    # Customer 1 history: order on 2023-01-01. Future order: 2023-05-01 (within 90 days? 2023-03-01 + 90 days = 2023-05-30. Yes)
    # Customer 2 history: order on 2023-02-01. Future order: none
    
    features_labels_df = compute_features_and_labels(df, '2023-03-01')
    
    assert len(features_labels_df) == 2
    
    c1 = features_labels_df[features_labels_df['customer_id'] == 1].iloc[0]
    c2 = features_labels_df[features_labels_df['customer_id'] == 2].iloc[0]
    
    # C1 should NOT be churned (has future order)
    assert c1['is_churned'] == 0
    # C1 total spend in history should be 50.0 (the 100.0 is in future) -> NO LEAKAGE
    assert c1['total_spend'] == 50.0
    
    # C2 should be churned
    assert c2['is_churned'] == 1
    assert c2['total_spend'] == 20.0
