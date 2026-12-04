# Completion sequence for Churn Copilot

The CSV product path now connects authentication, column mapping, transaction validation, actual store training, persisted predictions, dashboard metrics, customer details, exports, and retention playbooks. The original screen plan below is historical planning context; it is not a statement that every screen or connector has shipped.

## Step 1 Verify the working product path

Implemented: replace hardcoded frontend records with authenticated API requests; preserve string IDs; enforce upload limits; create customer records; show background job state; save store-specific artifacts; make model activation and prediction insertion atomic; expose evaluation and historical scoring dates. An integration test fits a real model and retrieves its predictions through the API. The current frontend supports one merged CSV store per workspace.

A headless Edge smoke test passes account creation, CSV upload, real training, dashboard/model comparison, customer navigation and order history, all six playbooks, and sign out against temporary local services. Next acceptance check: representative merchant data, responsive layouts, keyboard navigation, and accessibility. The automated fixture is deliberately synthetic.

## Step 2 Make the model evaluation trustworthy

Implemented: train, calibrate, and test on three distinct chronological snapshots with fully observed outcome windows. Freeze the inferred churn horizon from early history, require sufficient examples of both outcomes, score all customers through the latest order, and record split dates. Sigmoid calibration replaces the previous isotonic fit on the same data used for reported evaluation. The test period can contain customers observed in training; it measures a later period for existing customers, not performance on unseen people.

Next: evaluate several rolling time windows, establish performance by channel, purchase cadence, tenure, and store, and use a held-out real merchant dataset. The bundled synthetic model's old metrics are historical artifacts, not verified performance of the current per-store training protocol. Keep the final test set untouched during model and feature selection.

## Step 3 Compare models before changing the default

| Model | Role | Promotion evidence |
| --- | --- | --- |
| Logistic regression | Current store model, calibrated on a separate chronological period | Validate ranking and calibration on real merchant data |
| XGBoost | Legacy bundled model and possible future challenger | Retain only if its improvement over the baseline is consistent across time windows and stores |
| CatBoost | Candidate once real acquisition channel, product categories, or other useful categorical fields are available | Compare on the same split protocol; categorical support alone does not prove better churn predictions |
| Survival model | Candidate when the business needs time until another order and variable follow-up | Evaluate time-dependent predictions and censoring rather than forcing all purchase cycles into one binary target |
| Uplift model | Later candidate for choosing who benefits from a retention action | Requires randomized campaign and control outcomes; high churn risk alone does not establish that an offer will help |

The current pipeline records PR-AUC, ROC-AUC, Brier score, precision/recall in the highest-risk 10%, calibration bins, and calibration data. The dashboard displays the model and its evaluation metrics. Add campaign-budget lift and net margin before using model metrics as a business success measure. BG/NBD and Gamma-Gamma lifetime-value estimates have their own assumptions; a fitting failure is represented as an unavailable value estimate. The dashboard shows estimate coverage rather than treating missing lifetime value as evidence of zero value.

References: [scikit-learn probability calibration](https://scikit-learn.org/stable/modules/calibration.html) and [CatBoost categorical features](https://catboost.ai/docs/en/features/categorical-features).

## Step 4 Improve the data before adding model complexity

Collect refunds, cancellations, order status, currency, product categories, consented acquisition-channel information, and reliable first-order dates. Define how returns and guest orders affect labels and value. The current CSV schema stores only the core transaction fields; channel and category inputs to store training are placeholders. Add seasonality and customer-specific cadence only when their timestamps and availability are known. Track data quality and drift as well as prediction quality.

## Step 5 Secure the complete data lifecycle

Implemented: shorter-lived in-memory sessions, production secret requirements, upload validation, protected explanation endpoints, generic API errors, safer token-refresh logging, tenant-scoped customer erasure, artifact invalidation after erasure, and isolated test databases. Stable store/customer hashing keeps campaign control membership unchanged across model runs. Recommendations use positive risk contributions and suppress outreach for low-risk customers.

Before real data: follow SECURITY.md for role-based export/admin permissions, PostgreSQL tenant isolation, encrypted storage/backups, retention, deletion fulfillment, audit trails, dependency updates, worker quotas, and secret rotation. Ignore rules do not remove databases or bytecode already present in Git history.

## Step 6 Finish external services and production operations

Still required: real Shopify pagination/sync, webhook registration, exclusive shop ownership, supported API and token contracts, replay handling, and a merchant-tested reconnect flow. OAuth/token/webhook unit tests do not establish that bulk sync works. The bundled `/explain` endpoint still loads the legacy global model; store detail screens intentionally use the store's saved drivers instead.

Add an explicit Celery Beat deployment for scheduled training, readiness for workers/models, job retries and per-store concurrency controls, artifact retention and backups, migrations at deployment, production TLS/secrets/networking, and frontend hosting. Compose remains a development configuration. No production deployment or real merchant connection has been performed.

## Step 7 Measure retention outcomes

Run consented, human-reviewed campaigns with a stable control group. Track delivered messages, purchases during the defined outcome window, incremental margin after offers and delivery cost, and unsubscribe/complaint rates. Playbook lift ranges are hypotheses until measured. Use those randomized outcomes to decide whether an uplift model is justified.

---

# Phase 2 Plan: Product UI

## 1. Stack and Tooling Setup
- **Dependencies**: React Router (`react-router-dom`), TanStack Query (`@tanstack/react-query`), Tailwind CSS v3 (`tailwindcss postcss autoprefixer`), Recharts (`recharts`), Icons (`lucide-react`), Class merging (`clsx`, `tailwind-merge`).
- **State Management**: TanStack Query for server state. React Context for global auth state (token).
- **Design System Tokens**: Light theme, WCAG AA contrast. Semantic colors (accent: blue/indigo; risk levels: green/yellow/red).
- **Base Components**: Button, Card, Badge, Table, Drawer, Skeleton, EmptyState, ErrorState, Toast.

## 2. New Backend Endpoints Needed
- `GET /api/v1/stores/{id}/cohorts`: Returns monthly acquisition cohorts (size, retention %, revenue).
- `GET /api/v1/stores/{id}/segments`: Returns RFM segments (Champions, Loyal, At Risk, Hibernating, New).
- `GET /api/v1/stores/{id}/customers/export.csv`: Streamed CSV (filtered, holdout excluded, injection safe).
- `GET /api/v1/stores/{id}/customers/{customer_id}`: Customer detail, order history, SHAP reasons.
- **Holdout Logic**: Hash `customer_id` + `model_run_id` to hold out ~10% of customers deterministically.

## 3. Screens and Routing
- **Landing & Auth**: `/` (Existing Landing Page), `/login`, `/register`.
- **Onboarding**: `/onboarding` (Shopify, CSV stepper, Demo).
- **Dashboard Shell**: `/stores/:id` (Sidebar, Top bar with sync status).
  - **Overview**: `/stores/:id/overview` (KPIs, revenue at risk chart, top drivers, top 10 list).
  - **Customers**: `/stores/:id/customers` (Server-paginated table, filtering, drawer).
  - **Segments**: `/stores/:id/segments` (RFM segments).
  - **Cohorts**: `/stores/:id/cohorts` (Heatmap).
  - **Model Health**: `/stores/:id/model` (Metrics, calibration, override churn window).
  - **Settings**: `/stores/:id/settings` (Status, reconnect, disconnect).

## 4. State Handlings (Empty, Error, Edge Cases)
- **Reauth Required**: Persistent banner with "Reconnect Shopify". Sync disabled.
- **Disconnected**: Read-only view. "Reconnect" CTA. No sync indicators.
- **CSV Stores**: "Upload new file" instead of "Sync now".
- **Insufficient Data**: 422 from backend, show required/actual counts and instructions.
- **Rate Limit**: 429 handler catching errors globally and showing toast.

## 5. Development Strategy
1. **Setup**: Install deps, configure Tailwind, setup React Router + TanStack Query provider.
2. **Backend**: Implement the 4 new endpoints, holdout logic, and isolation tests.
3. **Design System**: Build tokens and base UI components.
4. **Shell & Auth**: Port existing landing/auth to routes. Build authenticated layout shell.
5. **Views (Iterative)**: Implement Onboarding, Overview, Customers, Segments, Cohorts, Model Health, Settings.
6. **Testing**: Vitest + RTL for components. Playwright smoke test.
