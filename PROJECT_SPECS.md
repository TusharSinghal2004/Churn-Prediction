# Churn Analytics Platform: Project Specifications

## 1. Project Overview
An end-to-end, AI-powered customer retention platform. It securely ingests raw e-commerce transaction data, automatically engineers behavioral features, trains a dynamic Machine Learning model (XGBoost), and provides interpretable, actionable retention strategies using Explainable AI (SHAP).

## 2. Technology Stack
*   **Frontend**: React (Vite), JavaScript, CSS (Custom SaaS Light Theme)
*   **Backend API**: Python, FastAPI, Uvicorn
*   **Machine Learning**: XGBoost (Gradient Boosting), SHAP (SHapley Additive exPlanations), Pandas, Scikit-Learn
*   **Integrations**: REST API standard for Shopify & WooCommerce

## 3. Core Functionalities

### 3.1. E-Commerce Integrations (One-Click Sync)
*   **Shopify Sync**: Connects directly to the Shopify Admin API using an Access Token. Pulls historical orders securely without requiring manual CSV exports.
*   **WooCommerce Sync**: Connects via WooCommerce REST API using Consumer Key & Secret.
*   **Fallback Mechanism**: Built-in mock data generation if API credentials fail or are invalid, allowing the UI to remain functional for demonstrations.

### 3.2. Dynamic CSV Mapping Engine
*   If users prefer manual uploads, they can upload raw transaction CSVs of arbitrary schemas.
*   **Column Discovery**: The backend reads the CSV headers dynamically.
*   **Visual Mapping UI**: Users visually map their custom CSV columns (e.g., "Amount" or "Client ID") to the platform's required fields (`order_value`, `customer_id`, `order_date`).

### 3.3. Automated Feature Engineering
The pipeline automatically converts raw transactional rows into aggregated behavioral features per customer. Features include:
*   **RFM Metrics**: Recency, Frequency (90d, 180d, 365d), and Monetary Value (Total Spend, AOV).
*   **Behavioral Trends**: `spend_trend` (last 90d vs prior 90d), `interval_var` (erratic purchase behavior).
*   **Dependency Ratios**: `discount_dependency_ratio` (reliance on coupons).

### 3.4. Dynamic Model Training (XGBoost)
*   Unlike static models, this platform dynamically computes a historical snapshot (e.g., 90 days ago) to figure out who *actually* churned.
*   It trains a lightweight, highly accurate XGBoost Classifier *on the fly* specific to that store's unique data distribution.
*   Handles severe class imbalances automatically using dynamic `scale_pos_weight`.

### 3.5. Explainable AI & Actionable Insights
*   **SHAP Analysis**: The platform doesn't just predict *if* a customer will churn (Probability %), it explains *why* using SHAP values to extract the top 3 driving features per customer.
*   **Recommendation Engine**: Maps the driving features to automated marketing actions (e.g., if a customer is flagged due to `discount_dependency_ratio`, the recommendation is to trigger a personalized promotion; if flagged for `recency`, trigger a "we miss you" drip campaign).

## 4. API Architecture

*   `POST /get-columns`: Parses the first 5 rows of an uploaded CSV to return headers for the frontend mapping UI.
*   `POST /map-and-train`: Accepts an uploaded CSV and a JSON mapping dictionary. Renames columns, handles missing optional fields, engineers features, trains the model, and returns predictions.
*   `POST /sync-store`: Accepts E-commerce API credentials. Fetches live raw orders over HTTPS, parses them into a standard schema, and triggers the `process_and_train` pipeline.
*   `POST /predict`: Standard inference endpoint for evaluating a batch of customers against a pre-trained model on disk.
*   `GET /health` & `GET /model-info`: Service status and ML metadata observability endpoints.
