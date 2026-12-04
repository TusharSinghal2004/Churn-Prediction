"""Local Churn Copilot application. All scoring runs in memory."""
import csv
from datetime import date
import hashlib
import hmac
from io import BytesIO, StringIO
from pathlib import Path
from secrets import compare_digest, token_bytes, token_urlsafe
from typing import Literal

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field

from src.feature_engineering import compute_features_and_labels
from src.train_model import train_and_evaluate_store
from .store import COLUMNS, StoreImportError, fetch_orders
from .explanation_graph import explain_score

ROOT = Path(__file__).resolve().parents[1]
WEB_DIST = Path(__file__).with_name("web_dist")
load_dotenv(ROOT / ".env", override=False)
LIMIT = 5 * 1024 * 1024
app = FastAPI(title="Churn Copilot")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets", check_dir=False), name="web-assets")
latest_run = None


@app.middleware("http")
async def prevent_response_caching(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


class Purchase(BaseModel):
    date: date
    amount: float = Field(ge=0, allow_inf_nan=False)


class CustomerCheck(BaseModel):
    as_of: date
    purchases: list[Purchase] = Field(min_length=1, max_length=1000)
    explain_with_gemini: bool = False


def add_feature_inputs(orders):
    orders["discount_used"] = 0
    orders["product_category"] = "Unknown"
    orders["channel"] = "Unknown"
    orders["signup_date"] = orders["order_date"]


def customer_status(probability, days_since_purchase):
    if days_since_purchase >= 90:
        return "Inactive for 90+ days"
    if probability >= 0.7:
        return "High predicted risk"
    return "Below high-risk threshold"


def score(source, *, sample_rows=None):
    try:
        orders = pd.read_csv(source, dtype={"customer_id": str, "order_id": str}, nrows=sample_rows or 50001)
    except (ValueError, UnicodeError):
        raise HTTPException(400, "Choose a readable CSV file.")
    return score_orders(orders)


def score_orders(orders):
    global latest_run
    required = {"customer_id", "order_date", "order_value"}
    missing = required - set(orders.columns)
    if missing:
        raise HTTPException(400, f"Missing columns: {', '.join(sorted(missing))}")
    if len(orders) > 50000:
        raise HTTPException(400, "Use a CSV with at most 50,000 orders.")

    received = len(orders)
    orders["customer_id"] = orders["customer_id"].str.strip()
    orders["order_date"] = pd.to_datetime(orders["order_date"], format="mixed", errors="coerce", utc=True).dt.tz_localize(None)
    orders["order_value"] = pd.to_numeric(orders["order_value"], errors="coerce")
    orders = orders.dropna(subset=list(required)).copy()
    orders = orders[orders["customer_id"].ne("") & np.isfinite(orders["order_value"]) & orders["order_value"].ge(0)].copy()
    if "order_id" in orders:
        duplicates = orders["order_id"].notna() & orders["order_id"].duplicated()
        orders = orders[~duplicates].copy()

    # Keep this feature set consistent between the sample and custom uploads.
    add_feature_inputs(orders)
    result = train_and_evaluate_store(orders, store_id=0, churn_window_override=90)
    if "error" in result:
        raise HTTPException(422, "Use more than 270 days of order history and enough customers who return and who lapse. Try the sample to preview the results.")

    customers = sorted(result["predictions"], key=lambda item: item["churn_probability"], reverse=True)
    last_orders = orders.groupby("customer_id")["order_date"].max()
    as_of = orders["order_date"].max().normalize()
    flagged = []
    for customer in customers:
        risk = customer["churn_probability"]
        days = (as_of - last_orders[customer["customer_id"]].normalize()).days
        status = customer_status(risk, days)
        customer["status"] = status
        customer["days_since_purchase"] = days
        customer["suggested_action"] = "Monitor purchase activity"
        if status != "Below high-risk threshold":
            customer["suggested_action"] = "Review for a win-back message"
            flagged.append(customer)
    run_token = token_urlsafe(24)
    latest_run = (run_token, result["_model"], result["_features"], flagged, as_of.date().isoformat(), customers)
    return {
        "run_token": run_token,
        "flagged_count": len(flagged),
        "scored": len(customers),
        "high_risk": sum(item["churn_probability"] >= 0.7 for item in customers),
        "risk_distribution": {
            "low": sum(item["churn_probability"] < 0.4 for item in customers),
            "medium": sum(0.4 <= item["churn_probability"] < 0.7 for item in customers),
            "high": sum(item["churn_probability"] >= 0.7 for item in customers),
        },
        "skipped": received - len(orders),
        "as_of": result["metrics"]["scoring_as_of"][:10],
        "pr_auc": result["metrics"]["pr_auc"],
        "order_count": len(orders),
        "first_order_date": orders["order_date"].min().date().isoformat(),
        "model_snapshots": {
            name: result["metrics"][f"{name}_snapshot"][:10]
            for name in ("train", "calibration", "test")
        },
        "customers": customers[:50],
    }


def get_run(token):
    run = latest_run
    if not run or not token or not token.isascii() or not compare_digest(token, run[0]):
        raise HTTPException(409, "Train a model from this page first. Only the latest run is available.")
    return run


@app.post("/check/export")
def export_flagged(x_churn_run: str | None = Header(None)):
    _, _, _, flagged, as_of, _ = get_run(x_churn_run)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["customer_id", "status", "days_since_last_purchase", "churn_probability", "as_of", "suggested_action"])
    for row in flagged:
        customer_id = row["customer_id"]
        if customer_id.lstrip().startswith(("=", "+", "-", "@")) or customer_id.startswith(("\t", "\r", "\n")):
            customer_id = "'" + customer_id
        writer.writerow([customer_id, row["status"], row["days_since_purchase"], f'{row["churn_probability"]:.6f}', as_of, row["suggested_action"]])
    return Response(output.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="churn-customers.csv"',
        "Cache-Control": "no-store",
    })


@app.post("/check/flagged")
def flagged_customers(
    page: int = Query(1, ge=1),
    risk: Literal["all", "low", "medium", "high"] = "all",
    x_churn_run: str | None = Header(None),
    scope: Literal["all", "flagged"] = "flagged",
):
    _, _, _, flagged, _, customers = get_run(x_churn_run)
    rows = customers if scope == "all" else flagged
    if risk != "all":
        limits = {"low": (0, 0.4), "medium": (0.4, 0.7), "high": (0.7, float("inf"))}
        low, high = limits[risk]
        rows = [row for row in rows if low <= row["churn_probability"] < high]
    size = 25
    offset = (page - 1) * size
    return {"customers": rows[offset:offset + size], "total": len(rows), "page_size": size}


@app.post("/check/customer")
def check_customer(profile: CustomerCheck, x_churn_run: str | None = Header(None)):
    _, model, features, _, _, _ = get_run(x_churn_run)
    if any(purchase.date > profile.as_of for purchase in profile.purchases):
        raise HTTPException(422, "Every purchase must be on or before the scoring date.")
    try:
        snapshot = pd.to_datetime(profile.as_of) + pd.Timedelta(microseconds=1)
        purchase_dates = pd.to_datetime([purchase.date for purchase in profile.purchases])
        row = pd.DataFrame({
            "customer_id": "manual",
            "order_date": purchase_dates,
            "order_value": [purchase.amount for purchase in profile.purchases],
        })
        add_feature_inputs(row)
        row = compute_features_and_labels(row, snapshot)
    except (ValueError, OverflowError) as exc:
        raise HTTPException(422, "Use scoring and purchase dates within the supported date range.") from exc
    encoded = pd.get_dummies(row, columns=["channel"]).reindex(columns=features, fill_value=0)
    probability = float(model.predict_proba(encoded)[0, 1])
    days = int(row["recency"].iloc[0])
    result = {"churn_probability": probability, "days_since_purchase": days, "status": customer_status(probability, days)}
    fitted = model.calibrated_classifiers_[0].estimator
    scaled = fitted.named_steps["standardscaler"].transform(encoded)[0]
    coefficients = fitted.named_steps["logisticregression"].coef_[0]
    contributions = scaled * coefficients
    drivers = [{
        "feature": features[index],
        "direction": "raises risk" if contributions[index] > 0 else "lowers risk",
    } for index in np.argsort(-np.abs(contributions))[:3] if contributions[index] != 0]
    result["explanation"] = explain_score(
        probability, days, int(row["freq_90d"].iloc[0]), int(row["tenure"].iloc[0]),
        float(row["spend_trend"].iloc[0]), drivers, allow_gemini=profile.explain_with_gemini,
    )
    return result


@app.get("/")
@app.get("/check")
@app.get("/integrations/shopify")
@app.get("/integrations/wordpress")
def index():
    shell = WEB_DIST / "index.html"
    if not shell.is_file():
        raise HTTPException(503, "Build the frontend first: npm --prefix frontend ci, then npm --prefix frontend run build:copilot.")
    return FileResponse(shell)


@app.post("/sample")
def sample():
    # The bundled file groups orders by customer. Keep the sample small for live demos.
    return score(ROOT / "data" / "transactions.csv", sample_rows=10000)


@app.post("/score")
def upload(file: UploadFile = File(...)):
    content = file.file.read(LIMIT + 1)
    if len(content) > LIMIT:
        raise HTTPException(413, "Choose a CSV under 5 MB.")
    return score(BytesIO(content))


def read_store_orders(provider, x_churn_import):
    if x_churn_import != "store-import":
        raise HTTPException(403, "Start the import from the Churn Copilot integration page.")
    if provider not in {"shopify", "woocommerce"}:
        raise HTTPException(404, "Unknown store provider.")
    try:
        rows = fetch_orders(provider)
    except StoreImportError as exc:
        raise HTTPException(502, str(exc)) from exc
    return pd.DataFrame(rows, columns=COLUMNS)


@app.post("/connect/{provider}")
def connect(provider: str, x_churn_import: str | None = Header(None)):
    orders = read_store_orders(provider, x_churn_import)
    key = token_bytes(32)
    aliases = {
        customer_id: "customer-" + hmac.new(key, customer_id.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
        for customer_id in orders["customer_id"].unique()
    }
    orders["customer_id"] = orders["customer_id"].map(aliases)
    return score_orders(orders)


@app.post("/connect/{provider}/verify")
def verify_store(provider: str, x_churn_import: str | None = Header(None)):
    orders = read_store_orders(provider, x_churn_import)
    dates = pd.to_datetime(orders["order_date"], format="mixed", errors="coerce", utc=True).dropna()
    return {
        "orders": int(orders["order_id"].nunique()),
        "customers": int(orders["customer_id"].nunique()),
        "first_order_date": dates.min().date().isoformat() if not dates.empty else None,
        "last_order_date": dates.max().date().isoformat() if not dates.empty else None,
        "history_days": int((dates.max() - dates.min()).days) if not dates.empty else None,
    }
