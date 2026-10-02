# D2C Customer Churn Predictor

An end-to-end production-grade machine learning system to predict customer churn in a D2C e-commerce setting.

## Project Structure
- `data/`: Contains the synthetic data generation script and generated datasets.
- `src/`: Core ML pipelines for feature engineering, training, and evaluation.
- `app/`: FastAPI service serving the predictions.
- `models/`: Serialized model artifacts, feature dictionary, and metadata.
- `tests/`: Pytest suite for pipelines and API.
- `MODEL_CARD.md`: Comprehensive model documentation for stakeholder review.

## Data Leakage Prevention
Data leakage is explicitly avoided in `src/feature_engineering.py`. We define a specific snapshot date. Features are computed strictly using data `< snapshot_date`. The churn label (0 or 1) is derived strictly from purchases `>= snapshot_date` and `<= snapshot_date + 90 days`.

## Setup & Run

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Generate Data & Run ML Pipeline
```bash
python data/generate_data.py
python src/feature_engineering.py
python src/train_model.py
python src/evaluate.py
```

### 3. Run FastAPI Service
```bash
uvicorn app.main:app --reload --port 8000
```

### 4. API Endpoints (cURL Examples)

**Health Check:**
```bash
curl -X GET http://localhost:8000/health
```

**Model Info:**
```bash
curl -X GET http://localhost:8000/model-info
```

**Predict:**
```bash
curl -X POST http://localhost:8000/predict \
     -H "Content-Type: application/json" \
     -d '{
       "customers": [
         {
           "customer_id": 1,
           "recency": 15.0,
           "freq_90d": 2,
           "freq_180d": 4,
           "freq_365d": 6,
           "total_spend": 350.50,
           "aov": 58.41,
           "spend_trend": -20.0,
           "interval_var": 5.2,
           "discount_dependency_ratio": 0.3,
           "category_diversity": 2,
           "tenure": 200.0,
           "recency_vs_avg_interval": 3.0,
           "channel": "organic"
         }
       ]
     }'
```

### 5. Run Tests
```bash
pytest tests/
```
