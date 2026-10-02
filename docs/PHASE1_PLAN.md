# Phase 1 Implementation Plan

## 1. Data Layer and Multi-Tenancy
* **Files to change/add**: 
  * `app/database.py` (SQLAlchemy setup)
  * `app/models.py` (SQLAlchemy tables: Tenants, Users, Stores, Orders, Customers, ModelRuns, Predictions, SyncJobs)
  * `app/auth.py` (JWT, Argon2/Bcrypt hashing, dependency for current_user/tenant)
  * `alembic.ini`, `alembic/` (Migrations)
  * `docker-compose.yml` (Postgres, Redis, Backend, Frontend)
* **Risks**: Data migration logic for any existing test data; making sure existing endpoints don't break but are properly scoped to `tenant_id`.

## 2. Shopify Public App OAuth
* **Files to change/add**:
  * `app/integrations/shopify.py` (OAuth flow, HMAC verification, expiring token refresh logic, GraphQL client)
  * `app/webhooks.py` (HMAC verification, `orders/create`, `app/uninstalled`, GDPR handlers)
  * `app/main.py` (Remove POST /sync-store for Shopify, add OAuth routers)
* **Risks**: HMAC verification precision (constant time), handling rate limits gracefully.

## 3. Background Jobs
* **Files to change/add**:
  * `app/worker.py` (ARQ or Celery worker for background tasks)
  * `app/sync_tasks.py` (Logic to run full/incremental syncs)
  * `app/main.py` (Update endpoints to enqueue jobs and poll status via `/sync-jobs/{id}`)
* **Risks**: Race conditions in upserting orders; ensuring the worker shares the same DB connection logic.

## 4. Remove Silent Mock Data & Add Demo Tenant
* **Files to change/add**:
  * `app/main.py` (Remove `_get_fallback_predictions`, add `POST /demo/create`)
  * `frontend/src/App.jsx` (Add "Demo data" badge logic)
* **Risks**: The UI might break if error shapes change; must ensure clear error handling.

## 5. Per-Store Configurable Churn Definition
* **Files to change/add**:
  * `src/feature_engineering.py` (Parametrize churn window, add dynamic calculation based on median interval)
  * `tests/test_leakage.py` (Prove no future data leaks)
* **Risks**: Data leakage is the biggest ML risk. Will write strict tests.

## 6. Model Quality and Honesty
* **Files to change/add**:
  * `src/train_model.py` (Time-based validation split, Calibration, Lifetimes BG/NBD for CLV)
  * `app/config/recommendations.yaml` (Move mappings out of code)
* **Risks**: CLV modeling might fail on small datasets. Need robust fallback heuristics.

## 7. API Contract and Robustness
* **Files to change/add**:
  * `app/routers/api_v1.py` (New strictly typed endpoints with pagination)
  * `app/main.py` (Rate limiting, CORS, Request ID logging)
* **Risks**: Breaking the current frontend if I accidentally change the exact schema it expects today.

## 8. Minimal Frontend Changes
* **Files to change/add**:
  * `frontend/src/App.jsx` (Add OAuth redirect, Login/Signup forms, polling logic)
* **Risks**: Keeping the UI changes minimal while supporting full JWT auth.

## 9. Tests and Documentation
* **Files to change/add**:
  * `tests/test_shopify.py`, `tests/test_auth.py`, `tests/test_ml.py`
  * `README.md`, `.env.example`
* **Risks**: Extensive test coverage takes time; will rely on mocked responses for Shopify APIs.
