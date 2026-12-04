# Churn Copilot

This guide documents the separate legacy platform. The current local application is documented in the [project README](../README.md).

Churn Copilot imports ecommerce transactions, scores purchase inactivity risk, and helps a merchant review retention actions. The current working product path is CSV import. Shopify integration code is present, but its sync and webhook-registration tasks remain unfinished.

## Run locally on Windows

Use Python 3.12 and Node.js compatible with the installed Vite version.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-platform.txt
$env:DATABASE_URL = 'sqlite:///./churn.db'
$env:REDIS_URL = 'memory://'
$env:TASK_ALWAYS_EAGER = 'true'
$env:JWT_SECRET_KEY = (.\.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(48))")
$env:CREDENTIALS_ENCRYPTION_KEY = (.\.venv\Scripts\python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

The commands generate development secrets for this shell. Keep a stable, private encryption key if you store connector credentials; generating a replacement makes old credentials unreadable. In eager mode training runs during the upload request. Use Redis and a separate Celery worker for larger imports.

In another terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open http://localhost:3000, create an account with a password of at least 12 characters, and upload a CSV. Sessions stay in browser memory and disappear on reload or sign out. API documentation is at http://localhost:8000/docs.

## CSV workflow

1. Select a transaction CSV and map the order ID, customer ID, order date, and order value columns. Discount amount is optional. Use pseudonymous customer IDs rather than names or email addresses.
2. The API validates the file, skips invalid and duplicate rows, stores only mapped transaction fields, and creates customer records. IDs retain leading zeros. Each workspace currently merges uploads into one CSV store; an existing order ID is skipped rather than updated.
3. Training creates separate temporal training, calibration, and test snapshots. It fits regularized logistic regression and calibrates its probabilities on a separate period. There must be at least 50 training customers and at least five examples of each outcome in every split, plus sufficient earlier transaction history. The default horizon is estimated from early history; a store setting can override it within 30–365 days.
4. The dashboard shows job status, scores, and evaluation metrics. Customer pages show persisted model drivers, suggested actions, and order history. Campaign exports exclude the stable control group by default.

Limits: 5 MB per request including multipart overhead, 50,000 CSV rows. Use one currency per store. Refund accounting and currencies are not normalized. Scores describe the dataset's latest transaction date, which the dashboard displays; historical uploads do not establish current risk. Extra fields such as product category and acquisition channel are not yet collected by the CSV mapping, so the store model cannot learn their real values.

## Run with Docker Compose

Copy `.env.example` to `.env` and set private `JWT_SECRET_KEY` and `CREDENTIALS_ENCRYPTION_KEY` values using the generation commands above. Compose runs PostgreSQL, Redis, the API, the frontend, a Celery worker, Celery Beat, and Ollama. Chroma runs embedded inside the API and persists its index in a Docker volume.

```powershell
docker compose up --build -d
docker compose ps
docker compose exec ollama ollama pull llama3.2:3b
docker compose exec ollama ollama pull nomic-embed-text
```

Open http://localhost:3000. The model downloads are needed for the legacy explanation endpoint. If you configure different model names, pull those instead. Compose uses development database credentials and exposes the UI and API on loopback.

## Known limitations

- Shopify bulk sync and webhook registration are unfinished.
- CSV imports merge into a single CSV store per workspace and require sufficient dated purchase history.
- The separate explanation endpoint uses the bundled synthetic XGBoost model. The current store pipeline trains logistic regression and shows its saved feature drivers.
- Synthetic model metrics do not establish real-store performance.

## API

- `GET /health`, `GET /ready`
- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`
- `POST /api/v1/get-columns`, `POST /api/v1/map-and-train`
- `GET /api/v1/stores`, `/api/v1/stores/{id}/overview`, `/api/v1/stores/{id}/model`
- `GET /api/v1/stores/{id}/customers`, `/api/v1/stores/{id}/customers/{customer_id}`, `/api/v1/stores/{id}/customers/export.csv`
- `GET /api/v1/sync-jobs/{id}`, `GET /api/v1/playbooks`

All business endpoints require bearer authentication. Store resources are checked against the authenticated user's workspace. The separate `/explain` endpoint uses the bundled legacy model, not a store-specific model; it is not used by the customer detail screen. The old README's `/predict` and `/model-info` endpoints are not implemented in the current app.

## Validation

```powershell
.\.venv\Scripts\python -m pytest tests -q
Set-Location frontend
npm run build
npm run lint
```

The full browser smoke test has passed locally and uses the installed Edge/Chrome and dedicated local ports 8011/3001:

```powershell
.\.venv\Scripts\python -m pip install playwright
.\.venv\Scripts\python tests/ui_smoke.py
```

Tests use temporary databases, never the workspace's `churn.db` or `test.db`. Regression coverage includes actual CSV ingestion, actual logistic regression training, model persistence, customer retrieval, exports, malformed tokens, and erasure across two stores sharing a customer ID. Windows sandbox environments may require permission for the loopback sockets used by FastAPI TestClient.

## Project layout

- `app/`: FastAPI, authentication, SQLAlchemy models, tenant-scoped APIs, and Celery jobs.
- `src/`: feature engineering, model training, evaluation, and optional SHAP/RAG utilities.
- `frontend/`: React, TypeScript, TanStack Query, Tailwind, and Vite.
- `models/`: legacy synthetic-data artifacts and generated per-store artifacts under `models/stores/`.
- `data/`: synthetic generator and example datasets.
- `playbooks/`: retention guidance; outcome estimates require experiment validation.
- `tests/`: backend and pipeline regressions.
- `docs/`: implementation plans and security guidance.

See `docs/PHASE2_PLAN.md` for the improvement sequence and `docs/SECURITY.md` for the data security model and deployment gaps.
