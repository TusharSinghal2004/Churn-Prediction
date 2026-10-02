import os
import time
from celery import Celery
from sqlalchemy.sql import func
from app.database import SessionLocal
from app.models import SyncJob, Store

redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery("churn_worker", broker=redis_url, backend=redis_url)

from celery.schedules import crontab

celery_app.conf.beat_schedule = {
    'nightly-retrain': {
        'task': 'app.worker.nightly_retrain_task',
        'schedule': crontab(hour=2, minute=0),
    },
}

@celery_app.task
def nightly_retrain_task():
    db = SessionLocal()
    try:
        from app.models import Store
        stores = db.query(Store).filter(Store.status == "connected").all()
        for store in stores:
            train_model_task.delay(store.id)
    finally:
        db.close()

@celery_app.task(bind=True, max_retries=3)
def sync_store_data_task(self, sync_job_id: int):
    db = SessionLocal()
    try:
        job = db.query(SyncJob).filter(SyncJob.id == sync_job_id).first()
        if not job:
            return "Job not found"
            
        job.status = "processing"
        db.commit()
        
        store = db.query(Store).filter(Store.id == job.store_id).first()
        
        # Simulate Shopify/WooCommerce Sync
        for i in range(10):
            job.progress_pct = (i + 1) * 10
            db.commit()
            time.sleep(0.5)
            
        job.progress_pct = 100
        job.status = "completed"
        job.finished_at = func.now()
        db.commit()
        
        # Kick off training immediately after sync
        train_model_task.delay(store.id)
        
    except Exception as e:
        db.rollback()
        if job:
            job.status = "failed"
            job.error = str(e)
            db.commit()
        raise self.retry(exc=e, countdown=10)
    finally:
        db.close()

@celery_app.task(bind=True)
def train_model_task(self, store_id: int):
    db = SessionLocal()
    try:
        from app.models import Order, ModelRun, Prediction
        import pandas as pd
        import json
        
        store = db.query(Store).filter(Store.id == store_id).first()
        if not store:
            return "Store not found"
            
        orders = db.query(Order).filter(Order.store_id == store_id).all()
        if not orders:
            return "No orders to train on"
            
        df = pd.DataFrame([{
            'customer_id': o.customer_id,
            'order_date': o.order_date,
            'order_value': o.order_value,
            'discount_used': 1 if o.discount_amount > 0 else 0,
            'product_category': 'Unknown',
            'signup_date': o.order_date,
            'channel': store.platform
        } for o in orders])
        
        from src.train_model import train_and_evaluate_store
        result = train_and_evaluate_store(df, store_id, churn_window_override=store.churn_window_override)
        
        if "error" in result:
            mr = ModelRun(
                store_id=store_id,
                churn_window_days=store.churn_window_override or 90,
                n_customers=0,
                churn_rate=0.0,
                metrics_json=json.dumps(result),
                is_active=False
            )
            db.add(mr)
            db.commit()
            return result
        
        mr = ModelRun(
            store_id=store_id,
            churn_window_days=result['churn_window_days'],
            n_customers=result['n_customers'],
            churn_rate=result['churn_rate'],
            metrics_json=json.dumps(result['metrics']),
            is_active=True
        )
        db.add(mr)
        db.commit()
        db.refresh(mr)
        
        db.query(ModelRun).filter(ModelRun.store_id == store_id, ModelRun.id != mr.id).update({"is_active": False})
        
        from app.config.schema import load_config
        config = load_config()
        
        import hashlib
        
        preds = []
        for p in result['predictions']:
            top_features = p['top_features']
            recommendation = config.recommendations["default"].action_id
            for feature in top_features:
                if feature in config.recommendations:
                    recommendation = config.recommendations[feature].action_id
                    break
                    
            h = hashlib.md5(f"{p['customer_id']}_{mr.id}".encode()).hexdigest()
            is_holdout = int(h, 16) % 100 < 10
                    
            preds.append(Prediction(
                model_run_id=mr.id,
                customer_id=p['customer_id'],
                churn_probability=p['churn_probability'],
                predicted_clv=p['predicted_clv'],
                top_features_json=json.dumps(top_features),
                recommendation=recommendation,
                is_holdout=is_holdout
            ))
        db.bulk_save_objects(preds)
        db.commit()
        
    except Exception as e:
        db.rollback()
        print(f"Training failed: {e}")
    finally:
        db.close()

@celery_app.task(bind=True)
def register_shopify_webhooks(self, store_id: int):
    print(f"Registering webhooks for store {store_id}")
    pass

@celery_app.task(bind=True)
def process_shopify_webhook(self, topic: str, shop_domain: str, payload: dict):
    db = SessionLocal()
    try:
        from app.models import Store, Order, Customer, ModelRun, Prediction
        import dateutil.parser
        
        store = db.query(Store).filter(Store.shop_domain == shop_domain).first()
        if not store:
            return "Store not found"
            
        if topic == "app/uninstalled":
            store.status = "disconnected"
            store.encrypted_credentials = None
            db.commit()
            
        elif topic in ["orders/create", "orders/updated"]:
            order_id = str(payload.get("id"))
            customer_data = payload.get("customer", {})
            customer_id = str(customer_data.get("id", "unknown"))
            
            order_date_str = payload.get("created_at")
            if not order_date_str:
                return "No created_at"
            order_date = dateutil.parser.isoparse(order_date_str).replace(tzinfo=None)
            
            existing_order = db.query(Order).filter(Order.store_id == store.id, Order.external_order_id == order_id).first()
            if not existing_order:
                new_order = Order(
                    store_id=store.id,
                    external_order_id=order_id,
                    customer_id=customer_id,
                    order_date=order_date,
                    order_value=float(payload.get("total_price", 0.0)),
                    discount_amount=float(payload.get("total_discounts", 0.0))
                )
                db.add(new_order)
            else:
                existing_order.order_value = float(payload.get("total_price", 0.0))
                existing_order.discount_amount = float(payload.get("total_discounts", 0.0))
            db.commit()
            
        elif topic == "customers/data_request":
            customer_id = str(payload.get("customer", {}).get("id"))
            customer_orders = db.query(Order).filter(Order.store_id == store.id, Order.customer_id == customer_id).all()
            export_data = {"customer_id": customer_id, "orders": [o.external_order_id for o in customer_orders]}
            import json
            with open(f"export_{customer_id}.json", "w") as f:
                json.dump(export_data, f)
            
        elif topic == "customers/redact":
            customer_id = str(payload.get("customer", {}).get("id"))
            db.query(Prediction).filter(Prediction.customer_id == customer_id).delete()
            db.query(Order).filter(Order.customer_id == customer_id, Order.store_id == store.id).delete()
            db.commit()
            
        elif topic == "shop/redact":
            store.status = "redacted"
            db.query(Order).filter(Order.store_id == store.id).delete()
            model_runs = db.query(ModelRun).filter(ModelRun.store_id == store.id).all()
            for mr in model_runs:
                db.query(Prediction).filter(Prediction.model_run_id == mr.id).delete()
            db.query(ModelRun).filter(ModelRun.store_id == store.id).delete()
            db.commit()
            
    except Exception as e:
        db.rollback()
        raise self.retry(exc=e, countdown=10)
    finally:
        db.close()
