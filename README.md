# Churn Copilot

Churn Copilot is a customer retention application for ecommerce stores. It learns from past purchases, ranks customers by the chance that they go 90 days without another order, and explains which purchase patterns influenced the result.

## Run locally

Requires Python 3.12 and Node.js 22.12 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build:copilot
.\.venv\Scripts\python -m churn_copilot
```

Open http://127.0.0.1:8000. The application runs on your machine and keeps the latest trained model in memory. It needs no database, Docker, or API key for CSV training and scoring.

To present the project, click **Start guided walkthrough** on the overview. Train on the synthetic sample, then use **Next component** to show model statistics, download the flagged customer CSV, and score a synthetic customer in the individual check. You can open either integration page during the walkthrough and return to the same results without retraining.

## Use the application

1. Open **Check** and upload a transaction CSV or try the bundled synthetic sample. The CSV requires `customer_id`, `order_date`, and `order_value`. Use pseudonymous IDs.
2. Use **Shopify** or **WordPress** in the sidebar for live store imports. Verify access to see the order count, distinct customer count, and date range before training. WooCommerce is required for WordPress order imports.
3. Review model statistics and customer risk. Download the flagged CSV for customers with at least 90 days of inactivity or a predicted risk of at least 70%.
4. To score a separate customer, enter purchase dates and amounts. For optional Gemini explanations, add `GEMINI_API_KEY` to the ignored root `.env` file and restart the application.

See the [user guide](docs/USER_GUIDE.md) for connector setup, data handling, and Gemini configuration.

## How it works

- **Data and model:** Churn Copilot cleans orders, derives recency, frequency, spending, and cadence features, and trains calibrated logistic regression. It uses separate chronological training, calibration, and test periods.
- **Explanations:** LangGraph selects a local result or a playbook-supported Gemini explanation. LangChain builds the prompt using derived signals. Raw purchase records, customer IDs, and store credentials stay out of Gemini requests.
- **Data lifecycle:** The app loads one training run at a time. Restarting clears it. Store API imports use per-import aliases, and downloaded CSVs remain on your computer. Synthetic sample metrics describe the sample only.

The Python API lives in `churn_copilot/`, and the React and Tailwind frontend is in `frontend/copilot/`. Rebuild it with `npm --prefix frontend run build:copilot` after frontend changes. During development, `npm --prefix frontend run dev:copilot` serves the frontend on port 3000 and proxies requests to the running Python API.

The feature engineering and model code are in `src/`, and the retention guidance is in `playbooks/`. The earlier database-backed platform is documented separately in [Legacy platform](docs/LEGACY_PLATFORM.md).
