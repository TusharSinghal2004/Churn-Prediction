# Model Card: D2C Customer Churn Predictor

## 1. Model Details
- **Purpose**: To predict the probability that an existing customer will churn (make no purchases in the next 90 days) in order to support targeted retention campaigns.
- **Algorithm**: XGBoost Gradient Boosting Classifier
- **Version**: 1.0.0
- **Training Date**: 2026-09-26
- **Intended Use**: This model is a **retention triage support tool**. It is intended to score customers and segment them into risk tiers (low, medium, high) so marketing teams can allocate retention budgets effectively. **It is NOT an automated decision system**. 
- **Out-of-Scope Use**: This model should **NOT** be used for pricing discrimination (e.g., dynamic pricing based on churn risk), credit-adjacent decisions, or account restriction/banning. 

## 2. Training Data
- **Source**: Synthetic D2C customer transaction data spanning from Jan 2022 to Jan 2024.
- **Time Window**: Training data uses a snapshot date of April 1, 2023. Historical features are built using data prior to this date. Labels are determined by observing purchase behavior between April 1, 2023, and June 30, 2023 (90 days).
- **Size**: ~5,000 customers evaluated at the snapshot date.
- **Known Gaps**: The synthetic dataset may lack representation of sudden macroeconomic shifts or extreme seasonality (e.g., Black Friday anomalies). It assumes steady purchase patterns across three persona types (one-time, lapsing, loyal).

## 3. Features & Rationale
The model relies on Recency, Frequency, Monetary (RFM), and behavioral features:
- **RFM Core**: `recency`, `freq_90d`, `freq_180d`, `freq_365d`, `total_spend`, `aov`. These capture fundamental engagement levels.
- **Spend Trend**: `spend_trend` (last 90d vs prior 90d) captures acceleration or deceleration in purchasing.
- **Behavioral**: `interval_var` (regularity), `discount_dependency_ratio`, `category_diversity`, `tenure`, `recency_vs_avg_interval`, and `channel`.

**⚠️ Proxy Feature Warnings**: 
- `discount_dependency_ratio` may correlate with income or socio-economic status. Over-targeting these customers with discounts could inadvertently reinforce discounting behavior or result in disparate treatment across demographics.
- `category_diversity` may correlate with age/gender skew depending on the product catalog.

## 4. Metrics
Performance on a time-out validation set (snapshot: Oct 1, 2023).
- **Primary Metric**: PR-AUC (Precision-Recall Area Under Curve), chosen over ROC-AUC due to class imbalance (churn is often the majority or minority depending on the snapshot, but we care most about the precision of our "churn" predictions).
- **ROC-AUC**: 0.989
- **PR-AUC**: 0.995

*Disaggregated Evaluation Recommendation*: We recommend evaluating PR-AUC across acquisition channels (organic vs paid vs email) to ensure the model doesn't systematically underperform for specific cohorts.

## 5. Ethical Considerations
- **Self-fulfilling Prophecy (Neglect Effect)**: Aggressive outreach to "predicted loyal" customers while ignoring "predicted churners" (or vice versa) can cause churn. Always use a holdout/control group in campaigns to measure true causal lift.
- **Discriminatory Targeting Risk**: Proxy features (like discount usage) can lead to disparate treatment. A fairness audit (e.g., demographic parity or equal opportunity check) is recommended before deploying automated campaigns.
- **Manipulation / Dark Patterns**: Do not use these scores to exploit emotionally vulnerable customers (e.g., timing retention offers after poor customer service experiences). A clear use-policy boundary must be established.
- **Privacy**: The model uses derived RFM features, minimizing raw PII. The prediction API logs a hashed `customer_id` instead of raw PII. Ensure retention limits on logged predictions.
- **Human-in-the-Loop**: High-risk, high-value customers should trigger human outreach (e.g., a phone call) rather than purely automated emails. The model output should gate a tiered response.

## 6. Caveats & Recommendations
- **Concept Drift**: Churn behavior shifts dynamically (especially post-intervention). Scheduled retraining (e.g., quarterly) and drift monitoring (Population Stability Index on key features like `recency` and `discount_dependency`) are strictly recommended.
- **Limitations**: A sudden change in business strategy (e.g., terminating a product line, launching a subscription model) will break this model's assumptions.

## 7. Owners & Contact
- **Owner**: Data Science & ML Engineering Team
- **Contact**: ml-support@example.com


## Current per store training protocol

The metrics and static artifacts above describe the bundled synthetic-data model, not the current store training pipeline. New runs use separate chronological training, sigmoid-calibration, and untouched test periods, using regularized logistic regression as the store model. Recorded metrics include the split dates and scoring date. XGBoost remains in the legacy bundled artifact. Store explanations rank signed feature contributions to the uncalibrated logistic score relative to average training feature values.

Store artifacts are versioned under models/stores/<store_id>/ and referenced by ModelRun.artifact_path. The separate legacy /explain endpoint is not wired to these store artifacts. Customer detail pages use drivers persisted with the store prediction. Scores reflect the latest transaction in the uploaded dataset, rather than today's date when the dataset is historical. Synthetic benchmark figures must not be presented as measured production performance.
