import pandas as pd
import numpy as np
from datetime import timedelta

def generate_synthetic_data(num_customers=5000, start_date='2022-01-01', end_date='2024-01-01', seed=42):
    np.random.seed(seed)
    
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)
    total_days = (end_dt - start_dt).days
    
    customers = pd.DataFrame({
        'customer_id': range(1, num_customers + 1),
        'signup_date': [start_dt + timedelta(days=np.random.randint(0, total_days)) for _ in range(num_customers)],
        'channel': np.random.choice(['organic', 'paid_search', 'social', 'email', 'referral'], num_customers, p=[0.3, 0.3, 0.2, 0.1, 0.1])
    })
    
    # Generate customer personas
    # 0: One-time buyer, 1: Lapsing, 2: Loyal
    personas = np.random.choice([0, 1, 2], num_customers, p=[0.4, 0.3, 0.3])
    
    transactions = []
    order_id_counter = 1
    
    for idx, row in customers.iterrows():
        cid = row['customer_id']
        signup = row['signup_date']
        persona = personas[idx]
        
        # Determine active period based on persona
        if persona == 0:
            # One-time buyer: 1-2 purchases right after signup
            active_days = np.random.randint(1, 14)
        elif persona == 1:
            # Lapsing: Active for a while, then stops
            max_days = max(31, min(365, (end_dt - signup).days + 1))
            active_days = np.random.randint(1, max_days)
        else:
            # Loyal: Active throughout the whole period
            active_days = (end_dt - signup).days
            
        if active_days <= 0:
            active_days = 1
            
        last_active_date = signup + timedelta(days=active_days)
        
        # Number of orders based on persona
        if persona == 0:
            num_orders = np.random.randint(1, 3)
        elif persona == 1:
            num_orders = np.random.randint(2, 10)
        else:
            num_orders = np.random.randint(5, 50)
            
        # Distribute orders between signup and last_active_date
        order_days_offset = np.random.randint(0, active_days, size=num_orders)
        order_days_offset.sort()
        
        for offset in order_days_offset:
            order_date = signup + timedelta(days=int(offset))
            if order_date > end_dt:
                continue
                
            order_value = np.random.lognormal(mean=4.0, sigma=0.8) # roughly 50-100 average
            product_category = np.random.choice(['electronics', 'apparel', 'home', 'beauty'])
            
            # Discount usage probability depends on persona
            discount_prob = 0.8 if persona == 1 else (0.2 if persona == 2 else 0.5)
            discount_used = np.random.rand() < discount_prob
            
            transactions.append({
                'customer_id': cid,
                'order_id': order_id_counter,
                'order_date': order_date,
                'order_value': round(order_value, 2),
                'product_category': product_category,
                'discount_used': discount_used,
                'channel': row['channel'],
                'signup_date': signup
            })
            order_id_counter += 1
            
    df_transactions = pd.DataFrame(transactions)
    return df_transactions

if __name__ == "__main__":
    import os
    os.makedirs(os.path.dirname(__file__), exist_ok=True)
    print("Generating synthetic data...")
    df = generate_synthetic_data()
    output_path = os.path.join(os.path.dirname(__file__), "transactions.csv")
    df.to_csv(output_path, index=False)
    print(f"Data saved to {output_path}. Shape: {df.shape}")
