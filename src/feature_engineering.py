import pandas as pd
import numpy as np
import os
import json

def derive_churn_window(df: pd.DataFrame) -> int:
    # Derive churn window = clamp(2.0 * median_interval, 30, 365)
    df = df.sort_values(['customer_id', 'order_date'])
    # Only keep customers with > 1 order to find intervals
    order_dates = df.drop_duplicates(['customer_id', 'order_date'])
    if len(order_dates) == 0:
        return 90
    intervals = order_dates.groupby('customer_id')['order_date'].diff().dt.total_seconds().div(86400).dropna()
    intervals = intervals[intervals > 0]
    if len(intervals) == 0:
        return 90
    
    median_interval = intervals.median()
    window = int(round(2.0 * median_interval))
    return max(30, min(window, 365))

def compute_features_and_labels(df, snapshot_date_str, churn_window_days=90):
    snapshot_date = pd.to_datetime(snapshot_date_str)
    churn_horizon = snapshot_date + pd.Timedelta(days=churn_window_days)
    
    # 1. Filter out data to avoid data leakage
    # History for features: < snapshot_date
    df_history = df[df['order_date'] < snapshot_date]
    
    # Future for labels: >= snapshot_date and <= churn_horizon
    df_future = df[(df['order_date'] >= snapshot_date) & (df['order_date'] <= churn_horizon)]
    
    # Customers to score: must exist in history
    customers = df_history['customer_id'].unique()
    
    # Target: 1 if NO purchase in the 90 days following observation cutoff date
    future_purchasers = df_future['customer_id'].unique()
    labels = pd.DataFrame({'customer_id': customers})
    labels['is_churned'] = ~labels['customer_id'].isin(future_purchasers)
    labels['is_churned'] = labels['is_churned'].astype(int)
    
    # --- Feature Engineering ---
    features_list = []
    
    for cid, group in df_history.groupby('customer_id'):
        group = group.sort_values('order_date')
        
        last_order_date = group['order_date'].max()
        recency = (snapshot_date - last_order_date).days
        
        # Frequencies
        freq_90d = len(group[group['order_date'] >= (snapshot_date - pd.Timedelta(days=90))])
        freq_180d = len(group[group['order_date'] >= (snapshot_date - pd.Timedelta(days=180))])
        freq_365d = len(group[group['order_date'] >= (snapshot_date - pd.Timedelta(days=365))])
        
        # Monetary
        total_spend = group['order_value'].sum()
        aov = group['order_value'].mean()
        
        spend_90d = group[group['order_date'] >= (snapshot_date - pd.Timedelta(days=90))]['order_value'].sum()
        spend_prior_90d = group[(group['order_date'] >= (snapshot_date - pd.Timedelta(days=180))) & 
                                (group['order_date'] < (snapshot_date - pd.Timedelta(days=90)))]['order_value'].sum()
        spend_trend = spend_90d - spend_prior_90d
        
        # Behavioral
        # Order interval variance
        order_dates = group['order_date'].drop_duplicates().sort_values()
        if len(order_dates) > 1:
            intervals = order_dates.diff().dt.days.dropna()
            interval_var = intervals.var() if len(intervals) > 1 else 0
            interval_mean = intervals.mean()
        else:
            interval_var = 0
            interval_mean = 0
            
        discount_dependency_ratio = group['discount_used'].mean()
        category_diversity = group['product_category'].nunique()
        
        signup_date = group['signup_date'].min()
        tenure = (snapshot_date - signup_date).days
        
        # Trend of recency over time
        # E.g., is the current recency larger than average interval?
        recency_vs_avg_interval = recency - interval_mean if interval_mean > 0 else 0
        
        # Static
        channel = group['channel'].iloc[0]
        
        features_list.append({
            'customer_id': cid,
            'recency': recency,
            'freq_90d': freq_90d,
            'freq_180d': freq_180d,
            'freq_365d': freq_365d,
            'total_spend': total_spend,
            'aov': aov,
            'spend_trend': spend_trend,
            'interval_var': interval_var,
            'discount_dependency_ratio': discount_dependency_ratio,
            'category_diversity': category_diversity,
            'tenure': tenure,
            'recency_vs_avg_interval': recency_vs_avg_interval,
            'channel': channel
        })
        
    df_features = pd.DataFrame(features_list) if features_list else pd.DataFrame(columns=['customer_id'])
    df_merged = pd.merge(df_features, labels, on='customer_id')
    return df_merged

def create_datasets(data_path, output_dir):
    df = pd.read_csv(data_path)
    df['order_date'] = pd.to_datetime(df['order_date'])
    df['signup_date'] = pd.to_datetime(df['signup_date'])
    
    # Using Time-based splits
    # Train snapshot: 2023-04-01 (Labels 2023-04-01 to 2023-06-30)
    # Test snapshot: 2023-10-01 (Labels 2023-10-01 to 2023-12-30)
    
    print("Generating train set (Snapshot: 2023-04-01)...")
    train_df = compute_features_and_labels(df, '2023-04-01')
    
    print("Generating test set (Snapshot: 2023-10-01)...")
    test_df = compute_features_and_labels(df, '2023-10-01')
    
    train_df.to_csv(os.path.join(output_dir, 'train.csv'), index=False)
    test_df.to_csv(os.path.join(output_dir, 'test.csv'), index=False)
    
    # Save Feature Dictionary
    feature_dict = {
        "recency": "Days since last order as of snapshot date",
        "freq_90d": "Number of orders in trailing 90-day window",
        "freq_180d": "Number of orders in trailing 180-day window",
        "freq_365d": "Number of orders in trailing 365-day window",
        "total_spend": "Total spend across all historical orders",
        "aov": "Average order value",
        "spend_trend": "Difference between spend in last 90d vs prior 90d",
        "interval_var": "Variance of days between consecutive orders",
        "discount_dependency_ratio": "Proportion of orders where a discount was used",
        "category_diversity": "Number of distinct product categories purchased",
        "tenure": "Days since signup date as of snapshot date",
        "recency_vs_avg_interval": "Difference between current recency and historical average order interval",
        "channel": "Acquisition channel"
    }
    
    with open(os.path.join(output_dir, 'feature_dict.json'), 'w') as f:
        json.dump(feature_dict, f, indent=4)
        
    print("Feature engineering complete. Train/Test datasets and feature dictionary saved.")

if __name__ == "__main__":
    create_datasets(
        data_path=os.path.join(os.path.dirname(__file__), "..", "data", "transactions.csv"),
        output_dir=os.path.join(os.path.dirname(__file__), "..", "data")
    )
