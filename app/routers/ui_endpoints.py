from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Tenant, Store, Order, Customer, ModelRun, Prediction
from app.auth import get_current_tenant
import pandas as pd
from datetime import datetime
import json
import csv
from io import StringIO
from typing import Optional

router = APIRouter()


@router.get("/playbooks")
def list_playbooks(tenant: Tenant = Depends(get_current_tenant)):
    from pathlib import Path
    import os
    directory = Path(os.getenv("PLAYBOOK_DIR", "playbooks"))
    return {"playbooks": [{"name": path.stem.replace("_", " "), "content": path.read_text(encoding="utf-8")} for path in sorted(directory.glob("*.md"))]}

def get_store_or_404(store_id: int, db: Session, tenant: Tenant):
    store = db.query(Store).filter(Store.id == store_id, Store.tenant_id == tenant.id).first()
    if not store:
        raise HTTPException(status_code=404, detail={"error": {"code": "NOT_FOUND", "message": "Store not found"}})
    return store

def get_segment(p: Prediction, c: Customer) -> str:
    clv = p.predicted_clv or 0
    is_new = c.first_order_date and (datetime.utcnow() - c.first_order_date.replace(tzinfo=None)).days < 30
    if is_new: return "New"
    if p.churn_probability > 0.8: return "Hibernating"
    if p.churn_probability > 0.5: return "At Risk"
    if clv > 500: return "Champions"
    return "Loyal"

@router.get("/stores/{store_id}/cohorts")
def get_cohorts(store_id: int, db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = get_store_or_404(store_id, db, tenant)
    orders = db.query(Order).filter(Order.store_id == store_id).all()
    if not orders:
        return {"cohorts": []}
    
    df = pd.DataFrame([{
        'customer_id': o.customer_id,
        'order_date': o.order_date,
        'order_value': o.order_value
    } for o in orders])
    
    # Calculate cohorts
    df['order_month'] = df['order_date'].dt.to_period('M')
    df['cohort'] = df.groupby('customer_id')['order_date'].transform('min').dt.to_period('M')
    
    cohort_data = df.groupby(['cohort', 'order_month']).agg(
        n_customers=('customer_id', 'nunique'),
        revenue=('order_value', 'sum')
    ).reset_index()
    
    cohort_data['period_number'] = (cohort_data.order_month - cohort_data.cohort).apply(lambda x: x.n)
    cohort_sizes = cohort_data[cohort_data.period_number == 0][['cohort', 'n_customers']].set_index('cohort')['n_customers']
    
    cohorts_res = []
    for cohort, size in cohort_sizes.items():
        if str(cohort) == 'NaT': continue
        row = {'cohort': str(cohort), 'size': int(size), 'retention': {}, 'revenue': 0}
        c_data = cohort_data[cohort_data.cohort == cohort]
        row['revenue'] = float(c_data['revenue'].sum())
        for _, r in c_data.iterrows():
            if r.period_number <= 12:
                row['retention'][r.period_number] = round((r.n_customers / size) * 100, 2)
        cohorts_res.append(row)
        
    return {"cohorts": sorted(cohorts_res, key=lambda x: x['cohort'])}

@router.get("/stores/{store_id}/segments")
def get_segments(store_id: int, db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = get_store_or_404(store_id, db, tenant)
    model_run = db.query(ModelRun).filter(ModelRun.store_id == store.id, ModelRun.is_active == True).order_by(ModelRun.id.desc()).first()
    if not model_run:
        return {"segments": []}
        
    results = db.query(Prediction, Customer).join(Customer, Customer.external_customer_id == Prediction.customer_id).filter(
        Prediction.model_run_id == model_run.id, Customer.store_id == store.id
    ).all()
    
    segments = {
        "Champions": {"count": 0, "clv_sum": 0, "rev_risk_sum": 0},
        "Loyal": {"count": 0, "clv_sum": 0, "rev_risk_sum": 0},
        "At Risk": {"count": 0, "clv_sum": 0, "rev_risk_sum": 0},
        "Hibernating": {"count": 0, "clv_sum": 0, "rev_risk_sum": 0},
        "New": {"count": 0, "clv_sum": 0, "rev_risk_sum": 0},
    }
    
    for p, c in results:
        clv = p.predicted_clv or 0
        risk = clv * p.churn_probability
        seg = get_segment(p, c)
            
        segments[seg]["count"] += 1
        segments[seg]["clv_sum"] += clv
        segments[seg]["rev_risk_sum"] += risk
        
    res = []
    for k, v in segments.items():
        if v["count"] > 0:
            res.append({
                "segment": k,
                "count": v["count"],
                "avg_clv": v["clv_sum"] / v["count"],
                "revenue_at_risk": v["rev_risk_sum"]
            })
    return {"segments": res}

@router.get("/stores/{store_id}/customers/export.csv")
def export_customers(
    store_id: int, 
    min_probability: Optional[float] = None,
    segment: Optional[str] = None,
    action: Optional[str] = None,
    include_holdout: bool = False,
    db: Session = Depends(get_db), 
    tenant: Tenant = Depends(get_current_tenant)
):
    store = get_store_or_404(store_id, db, tenant)
    model_run = db.query(ModelRun).filter(ModelRun.store_id == store.id, ModelRun.is_active == True).order_by(ModelRun.id.desc()).first()
    
    if not model_run:
        raise HTTPException(status_code=400, detail={"error": {"code": "NO_MODEL", "message": "No active model"}})
        
    query = db.query(Prediction, Customer).join(Customer, Customer.external_customer_id == Prediction.customer_id).filter(
        Prediction.model_run_id == model_run.id, Customer.store_id == store.id
    )
    
    if not include_holdout:
        query = query.filter(Prediction.is_holdout == False)
        
    if min_probability is not None:
        query = query.filter(Prediction.churn_probability >= min_probability)
        
    if action:
        query = query.filter(Prediction.recommendation == action)
        
    results = query.all()
    
    filtered_results = []
    for p, c in results:
        seg = get_segment(p, c)
        if segment and seg != segment:
            continue
        filtered_results.append((p, c, seg))
        
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["customer_id", "email_hash", "segment", "churn_probability", "predicted_clv", "revenue_at_risk", "top_reasons", "recommended_action"])
    
    def safe_csv(val):
        s = str(val)
        if s and s[0] in ('=', '+', '-', '@'):
            return "'" + s
        return s

    for p, c, seg in filtered_results:
        clv = p.predicted_clv or 0
        risk = clv * p.churn_probability
        reasons = ", ".join(json.loads(p.top_features_json)) if p.top_features_json else ""
        writer.writerow([
            safe_csv(p.customer_id),
            safe_csv(c.email_hash or ""),
            safe_csv(seg),
            f"{p.churn_probability:.4f}",
            f"{clv:.2f}",
            f"{risk:.2f}",
            safe_csv(reasons),
            safe_csv(p.recommendation or "")
        ])
        
    response = Response(content=output.getvalue(), media_type="text/csv")
    response.headers["Content-Disposition"] = f"attachment; filename=export_{store_id}.csv"
    return response

@router.get("/stores/{store_id}/customers/{customer_id}")
def get_customer_detail(store_id: int, customer_id: str, db: Session = Depends(get_db), tenant: Tenant = Depends(get_current_tenant)):
    store = get_store_or_404(store_id, db, tenant)
    
    orders = db.query(Order).filter(Order.store_id == store.id, Order.customer_id == customer_id).order_by(Order.order_date.desc()).all()
    model_run = db.query(ModelRun).filter(ModelRun.store_id == store.id, ModelRun.is_active == True).order_by(ModelRun.id.desc()).first()
    
    pred = None
    if model_run:
        pred = db.query(Prediction).filter(Prediction.model_run_id == model_run.id, Prediction.customer_id == customer_id).first()
    if not orders and not pred:
        raise HTTPException(status_code=404, detail="Customer not found")
        
    return {
        "customer_id": customer_id,
        "orders": [
            {"order_id": o.external_order_id, "date": o.order_date, "value": o.order_value, "discount": o.discount_amount}
            for o in orders
        ],
        "prediction": {
            "churn_probability": pred.churn_probability if pred else None,
            "predicted_clv": pred.predicted_clv if pred else None,
            "expected_next_order_date": pred.expected_next_order_date if pred else None,
            "top_features": json.loads(pred.top_features_json) if pred and pred.top_features_json else [],
            "recommendation": pred.recommendation if pred else None,
            "is_holdout": pred.is_holdout if pred else False
        } if pred else None
    }
