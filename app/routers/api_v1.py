from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app.models import Tenant, Store, Order, Customer, ModelRun, Prediction, SyncJob
from app.auth import get_current_tenant
from app.rate_limit import limiter, user_based_key

router = APIRouter()

@router.get("/stores")
def list_stores(db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    stores = db.query(Store).filter(Store.tenant_id == tenant.id).all()
    return [{"id": s.id, "platform": s.platform, "shop_domain": s.shop_domain, "status": s.status, "is_demo": s.is_demo} for s in stores]

@router.get("/stores/{store_id}")
def get_store(store_id: int, db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = db.query(Store).filter(Store.id == store_id, Store.tenant_id == tenant.id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    return {"id": store.id, "platform": store.platform, "shop_domain": store.shop_domain, "status": store.status, "is_demo": store.is_demo}

@router.get("/stores/{store_id}/overview")
def get_store_overview(store_id: int, db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = db.query(Store).filter(Store.id == store_id, Store.tenant_id == tenant.id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
        
    model_run = db.query(ModelRun).filter(ModelRun.store_id == store.id).order_by(ModelRun.id.desc()).first()
    if not model_run or not model_run.is_active:
        return {"status": "no_active_model", "last_synced_at": store.last_synced_at, "is_demo": store.is_demo}
        
    previous_run = db.query(ModelRun).filter(ModelRun.store_id == store.id, ModelRun.id < model_run.id, ModelRun.is_active == True).order_by(ModelRun.id.desc()).first()
    delta_vs_previous = model_run.churn_rate - previous_run.churn_rate if previous_run else 0.0
        
    preds = db.query(Prediction).filter(Prediction.model_run_id == model_run.id).all()
    
    total_customers = len(preds)
    at_risk_count = sum(1 for p in preds if p.churn_probability >= 0.7)
    revenue_at_risk = sum((p.predicted_clv or 0) * p.churn_probability for p in preds)
    
    return {
        "status": "active",
        "total_customers": total_customers,
        "churn_rate": model_run.churn_rate,
        "at_risk_count": at_risk_count,
        "revenue_at_risk": revenue_at_risk,
        "delta_vs_previous": delta_vs_previous,
        "last_synced_at": store.last_synced_at,
        "is_demo": store.is_demo
    }

@router.get("/stores/{store_id}/customers")
def get_store_customers(
    store_id: int, 
    sort: str = "revenue_at_risk", 
    min_probability: Optional[float] = None,
    page: int = 1,
    page_size: int = 50,
    db: Session = Depends(get_db), 
    tenant: Tenant = Depends(get_current_tenant)
):
    store = db.query(Store).filter(Store.id == store_id, Store.tenant_id == tenant.id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
        
    model_run = db.query(ModelRun).filter(ModelRun.store_id == store.id, ModelRun.is_active == True).order_by(ModelRun.id.desc()).first()
    if not model_run:
        return {"customers": [], "is_demo": store.is_demo}
        
    query = db.query(Prediction).filter(Prediction.model_run_id == model_run.id)
    if min_probability is not None:
        query = query.filter(Prediction.churn_probability >= min_probability)
        
    if sort == "revenue_at_risk":
        # Handle cases where predicted_clv might be null
        from sqlalchemy import func
        query = query.order_by((Prediction.churn_probability * func.coalesce(Prediction.predicted_clv, 0)).desc())
    else:
        query = query.order_by(Prediction.churn_probability.desc())
        
    offset = (page - 1) * page_size
    customers = query.offset(offset).limit(page_size).all()
    
    return {
        "customers": [
            {
                "customer_id": c.customer_id,
                "churn_probability": c.churn_probability,
                "predicted_clv": c.predicted_clv,
                "expected_next_order_date": c.expected_next_order_date,
                "top_features_json": c.top_features_json,
                "recommendation": c.recommendation
            } for c in customers
        ],
        "is_demo": store.is_demo
    }

@router.post("/stores/{store_id}/sync")
@limiter.limit("5/minute", key_func=user_based_key)
def trigger_sync(request: Request, store_id: int, type: str = "incremental", db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = db.query(Store).filter(Store.id == store_id, Store.tenant_id == tenant.id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
        
    job = SyncJob(store_id=store.id, type=type, status="pending")
    db.add(job)
    db.commit()
    db.refresh(job)
    
    from app.worker import sync_store_data_task
    sync_store_data_task.delay(job.id)
    
    return {"sync_job_id": job.id, "status": "pending"}

@router.get("/sync-jobs/{job_id}")
def get_sync_job_status(job_id: int, db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    # Verify tenant owns the store the job belongs to
    job = db.query(SyncJob).join(Store).filter(SyncJob.id == job_id, Store.tenant_id == tenant.id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    return {
        "id": job.id,
        "status": job.status,
        "progress_pct": job.progress_pct,
        "error": job.error
    }

import uuid

@router.post("/demo/create")
def create_demo_store(db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = Store(
        tenant_id=tenant.id,
        platform="demo",
        shop_domain=f"demo-{uuid.uuid4().hex[:6]}.myshopify.com",
        status="connected",
        is_demo=True
    )
    db.add(store)
    db.commit()
    db.refresh(store)
    
    mr = ModelRun(store_id=store.id, churn_window_days=90, n_customers=1000, churn_rate=0.15, is_active=True)
    db.add(mr)
    db.commit()
    db.refresh(mr)
    
    preds = [
        Prediction(model_run_id=mr.id, customer_id="CUST-001", churn_probability=0.92, predicted_clv=1250.0, top_features_json='["recency", "freq_90d"]', recommendation="Send VIP discount"),
        Prediction(model_run_id=mr.id, customer_id="CUST-002", churn_probability=0.85, predicted_clv=450.0, top_features_json='["spend_trend", "aov"]', recommendation="Bundle recommendation"),
        Prediction(model_run_id=mr.id, customer_id="CUST-003", churn_probability=0.12, predicted_clv=3200.0, top_features_json='["tenure", "recency"]', recommendation="None")
    ]
    db.bulk_save_objects(preds)
    db.commit()
    
    return {"message": "Demo store created successfully", "store_id": store.id}

from pydantic import BaseModel
import json

class StoreSettingsPatch(BaseModel):
    churn_window_override: Optional[int] = None

@router.patch("/stores/{store_id}/settings")
def update_store_settings(store_id: int, settings: StoreSettingsPatch, db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = db.query(Store).filter(Store.id == store_id, Store.tenant_id == tenant.id).first()
    if not store:
        raise HTTPException(status_code=404, detail={"error": {"code": "NOT_FOUND", "message": "Store not found"}})
        
    if settings.churn_window_override is not None:
        store.churn_window_override = settings.churn_window_override
        db.commit()
        
    return {"status": "success", "churn_window_override": store.churn_window_override}

@router.get("/stores/{store_id}/model")
def get_store_model(store_id: int, db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = db.query(Store).filter(Store.id == store_id, Store.tenant_id == tenant.id).first()
    if not store:
        raise HTTPException(status_code=404, detail={"error": {"code": "NOT_FOUND", "message": "Store not found"}})
        
    model_run = db.query(ModelRun).filter(ModelRun.store_id == store.id).order_by(ModelRun.id.desc()).first()
    if not model_run:
        return {"status": "no_model"}
        
    metrics = {}
    if model_run.metrics_json:
        metrics = json.loads(model_run.metrics_json)
        
    if not model_run.is_active:
        return {
            "status": "error",
            "error_details": metrics,
            "churn_window_days": model_run.churn_window_days
        }
        
    return {
        "status": "active",
        "churn_window_days": model_run.churn_window_days,
        "metrics": metrics
    }

from fastapi import UploadFile, File
import pandas as pd
import io

@router.post("/get-columns")
async def get_columns(file: UploadFile = File(...), tenant: Tenant = Depends(get_current_tenant)):
    contents = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(contents), nrows=5)
        return {"columns": list(df.columns)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {str(e)}")

@router.post("/map-and-train")
async def map_and_train(
    file: UploadFile = File(...),
    column_mapping: str = None, # JSON string
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant)
):
    if not column_mapping:
        raise HTTPException(status_code=400, detail="Missing column mapping")
        
    try:
        mapping = json.loads(column_mapping)
    except:
        raise HTTPException(status_code=400, detail="Invalid mapping JSON")
        
    contents = await file.read()
    df = pd.read_csv(io.BytesIO(contents))
    
    if len(df) > 50000:
        raise HTTPException(status_code=400, detail="Row limit exceeded (max 50000)")
    
    required = ["order_id", "customer_id", "order_date", "order_value"]
    for req in required:
        if req not in mapping or mapping[req] not in df.columns:
            raise HTTPException(status_code=400, detail=f"Missing mapping for {req}")
            
    # Use existing csv store or create new
    store = db.query(Store).filter(Store.tenant_id == tenant.id, Store.platform == "csv").first()
    if not store:
        store = Store(
            tenant_id=tenant.id,
            platform="csv",
            shop_domain=f"csv-{tenant.id}",
            status="connected",
            is_demo=False
        )
        db.add(store)
        db.commit()
        db.refresh(store)
    
    df = df.rename(columns={
        mapping["order_id"]: "external_order_id",
        mapping["customer_id"]: "customer_id",
        mapping["order_date"]: "order_date",
        mapping["order_value"]: "order_value"
    })
    
    if "discount_amount" in mapping and mapping["discount_amount"] in df.columns:
        df = df.rename(columns={mapping["discount_amount"]: "discount_amount"})
    else:
        df["discount_amount"] = 0.0
        
    # Data type coercions and handling per-row errors
    df['order_date'] = pd.to_datetime(df['order_date'], errors='coerce')
    df['order_value'] = pd.to_numeric(df['order_value'], errors='coerce')
    df['discount_amount'] = pd.to_numeric(df['discount_amount'], errors='coerce')
    
    df = df.dropna(subset=['external_order_id', 'customer_id', 'order_date', 'order_value'])
    df = df.drop_duplicates(subset=['external_order_id'])
    
    # Write to DB
    existing_order_ids = {o[0] for o in db.query(Order.external_order_id).filter(Order.store_id == store.id).all()}
    
    new_orders = []
    for _, row in df.iterrows():
        ext_id = str(row['external_order_id'])
        if ext_id not in existing_order_ids:
            new_orders.append(Order(
                store_id=store.id,
                external_order_id=ext_id,
                customer_id=str(row['customer_id']),
                order_date=row['order_date'].to_pydatetime().replace(tzinfo=None),
                order_value=float(row['order_value']),
                discount_amount=float(row['discount_amount'])
            ))
            existing_order_ids.add(ext_id)
            
    if new_orders:
        db.bulk_save_objects(new_orders)
        db.commit()
        
    job = SyncJob(store_id=store.id, type="full", status="completed", progress_pct=100)
    db.add(job)
    db.commit()
    db.refresh(job)
    
    from app.worker import train_model_task
    train_model_task.delay(store.id)
    
    return {"message": "CSV processed and model training started", "store_id": store.id, "sync_job_id": job.id}
