# Churn Copilot user guide

Run Churn Copilot with Python 3.12 and Node.js 22.12 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build:copilot
.\.venv\Scripts\python -m churn_copilot
```

Open http://127.0.0.1:8000 and select **Check**, then click **Try synthetic sample**, or upload a CSV with `customer_id`, `order_date`, and `order_value`. The app trains logistic regression and shows risk scores, model drivers, and suggested actions. Training and scoring run in memory. The bundled sample is synthetic, and its results describe its latest order date.

Churn Copilot uses a single local process. No database, Docker, account, or API key is required.

## Import from a store

Set the credentials in the terminal before starting Uvicorn. Bind Churn Copilot to 127.0.0.1. The integration pages request a fresh import and train in memory. Churn Copilot does not save credentials or order records.

| Provider | Environment variables | Access needed |
| --- | --- | --- |
| Shopify | `CHURN_SHOPIFY_SHOP` (your `store.myshopify.com` domain), `CHURN_SHOPIFY_TOKEN` (existing Admin API access token, optional) | `read_orders`, access to customer IDs (`read_customers`), and approved `read_all_orders` access for older orders |
| WooCommerce on WordPress | `CHURN_WOO_URL` (your HTTPS store URL), `CHURN_WOO_KEY`, `CHURN_WOO_SECRET` | A WooCommerce REST API key with **Read** permission and access to orders |

For a new Shopify app in the same organization as your store, configure CHURN_SHOPIFY_CLIENT_ID and CHURN_SHOPIFY_CLIENT_SECRET instead of a token. Churn Copilot exchanges them for an Admin API token during each import. The app must first be released and installed on your store. [Shopify client credentials guide](https://shopify.dev/docs/apps/build/authentication-authorization/client-credentials-grant).

In PowerShell, set each value with `$env:VARIABLE_NAME = 'your value'` in the terminal running Churn Copilot. Keep secrets out of Git and screenshots. Use the matching import button. Shopify defaults to 60 days of orders, while Churn Copilot needs more than 270 days for chronological training, calibration, and testing. Use CSV or the synthetic sample if older API access is unavailable.

The connection uses customer IDs and order totals. Guest orders without customer IDs are skipped, and live imports require a single currency. WooCommerce orders are limited to completed and processing statuses. Shopify requests paid or partially refunded orders and excludes canceled and test orders. Churn Copilot limits pagination to 500 pages. Live-store credentials are required to verify a real import.

[Shopify order access](https://shopify.dev/docs/api/admin-graphql/latest/objects/Order) · [WooCommerce REST API keys](https://woocommerce.com/document/woocommerce-rest-api/)

## Download and check individual customers

After training on Check, download the flagged CSV. It includes all customers with at least 90 days of observed inactivity as of the dataset date, plus customers below 90 days of inactivity with a predicted risk of at least 70%. Inactivity does not establish permanent churn.

Use Check one customer to apply the same model to purchase dates and amounts. The scoring date defaults to the training data's latest order date and can be changed. Churn Copilot keeps the latest run in memory. Refreshing the page, replacing that run, or restarting the server requires a new run before exporting or checking a customer again.

## Customer data handling

Live Shopify and WooCommerce imports replace store customer IDs with random-per-import pseudonyms before passing the data to the model. Dashboard rows and CSV downloads use those pseudonyms. Churn Copilot discards the mapping, so exported rows cannot be matched back to store customers through Churn Copilot and the same customer receives a different pseudonym on a later import. CSV uploads retain the supplied customer IDs. Use pre-pseudonymized IDs and keep any lookup separately.

The connector requests order IDs, customer IDs, dates, amounts, currency, and any status needed for filtering. It does not request names, emails, phone numbers, or addresses. Store credentials stay in the server process and are sent to the configured provider over HTTPS. Churn Copilot does not save raw orders, credentials, or a database. It keeps the latest model and flagged results in memory, and responses ask browsers not to cache them. A CSV you download remains on your computer. Keep the server bound to localhost.

## Optional Gemini explanations

Create a key in Google AI Studio and add it to the project-root `.env` file as `GEMINI_API_KEY=your_key_here`. Churn Copilot loads this file when it starts. Restart the server after editing it. An existing process environment variable takes precedence. Git ignores `.env`.

Train a model, then select **Explain with Gemini** when checking one customer. LangGraph retrieves a matching local playbook, routes healthy or unmatched cases to a local explanation, and uses LangChain to build the Gemini prompt for eligible flagged cases. If Gemini fails, the graph returns the local explanation. The workflow has no persistent checkpointer and disables LangSmith tracing. The default is gemini-3.5-flash-lite. Set GEMINI_MODEL to override it. The optional request goes to Google with the risk score, recency, frequency, top driver names and directions, plus a matching local playbook when available. The app keeps raw purchases, customer IDs, and store credentials out of the request. Scoring and exports work without Gemini. If the key is missing or the request fails, the page shows a local explanation.
