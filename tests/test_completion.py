import io
import json
from datetime import datetime, timedelta

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import Tenant, User, Store, Order, Customer, ModelRun, Prediction
from app.auth import create_access_token
from app.worker import process_shopify_webhook, train_model_task
from src.feature_engineering import derive_churn_window


def identity(db, name):
    tenant = Tenant(name=name)
    db.add(tenant); db.flush()
    user = User(tenant_id=tenant.id, email=f"{name}@test.com", password_hash="unused")
    store = Store(tenant_id=tenant.id, platform="csv", shop_domain=f"{name}.myshopify.com")
    db.add_all([user, store]); db.commit()
    return store, {"Authorization": f"Bearer {create_access_token({'sub': str(user.id)})}"}


def test_protected_model_endpoints_and_malformed_identity():
    client = TestClient(app)
    assert client.post('/explain', json={'profile': {}}).status_code == 401
    assert client.post('/rag/reindex').status_code == 401
    token = create_access_token({'sub': 'not-an-integer'})
    assert client.get('/api/v1/stores', headers={'Authorization': f'Bearer {token}'}).status_code == 401


def test_webhooks_reject_missing_verification_secret(monkeypatch):
    monkeypatch.delenv('SHOPIFY_CLIENT_SECRET', raising=False)
    response = TestClient(app).post('/integrations/shopify/webhooks', content=b'{}', headers={
        'X-Shopify-Topic': 'orders/create',
        'X-Shopify-Shop-Domain': 'test.myshopify.com',
        'X-Shopify-Hmac-Sha256': 'unsigned',
    })
    assert response.status_code == 503


def test_customer_erasure_is_scoped_to_store(tmp_path, monkeypatch):
    monkeypatch.setenv('MODEL_ARTIFACT_DIR', str(tmp_path))
    with SessionLocal() as db:
        first, _ = identity(db, 'first')
        second, _ = identity(db, 'second')
        for store in [first, second]:
            directory = tmp_path / str(store.id)
            directory.mkdir()
            (directory / 'trained.joblib').write_bytes(b'test')
            run = ModelRun(store_id=store.id, churn_window_days=90, n_customers=1, churn_rate=.5, is_active=True)
            db.add(run); db.flush()
            db.add(Prediction(model_run_id=run.id, customer_id='shared-id', churn_probability=.8))
            db.add(Customer(store_id=store.id, external_customer_id='shared-id'))
            db.add(Order(store_id=store.id, external_order_id='one', customer_id='shared-id', order_date=datetime(2023, 1, 1), order_value=10))
        db.commit()
        process_shopify_webhook('customers/redact', first.shop_domain, {'customer': {'id': 'shared-id'}})
        assert db.query(Prediction).count() == 1
        assert db.query(Order).filter(Order.store_id == second.id).count() == 1
        assert db.query(Customer).filter(Customer.store_id == first.id).count() == 0
        assert not (tmp_path / str(first.id) / 'trained.joblib').exists()
        assert (tmp_path / str(second.id) / 'trained.joblib').exists()
        assert db.query(ModelRun).filter(ModelRun.store_id == first.id, ModelRun.is_active == True).count() == 0


def test_csv_validation_preserves_ids_and_does_not_store_extra_fields(monkeypatch):
    monkeypatch.setattr(train_model_task, 'delay', lambda *args: None)
    with SessionLocal() as db:
        _, headers = identity(db, 'import')
        client = TestClient(app)
        mapping = dict(order_id='oid', customer_id='cid', order_date='date', order_value='value')
        csv = 'oid,cid,date,value,email\n001,0007,2023-01-01,10,private@example.com\n002,0007,2023-02-01,20,private@example.com\n003,other,bad,NaN,private@example.com\n'
        def upload(mapping_value):
            return client.post('/api/v1/map-and-train', headers=headers, data={'column_mapping': json.dumps(mapping_value)}, files={'file': ('orders.csv', io.BytesIO(csv.encode()), 'text/csv')})
        assert upload([]).status_code == 400
        response = upload(mapping)
        assert response.status_code == 200, response.text
        store_id = response.json()['store_id']
        assert response.json()['inserted_orders'] == 2
        assert upload(mapping).json()['inserted_orders'] == 0
        orders = db.query(Order).filter(Order.store_id == store_id).all()
        assert orders[0].external_order_id == '001'
        assert orders[0].customer_id == '0007'
        assert all(order.raw_json is None for order in orders)
        assert db.query(Customer).filter(Customer.store_id == store_id).count() == 1


def test_interval_derivation_does_not_cross_customer_boundaries():
    df = pd.DataFrame({'customer_id': ['a', 'b', 'c'], 'order_date': pd.to_datetime(['2023-01-01', '2023-01-02', '2023-01-03'])})
    assert derive_churn_window(df) == 90


def test_actual_csv_training_to_dashboard(tmp_path, monkeypatch):
    """Exercise actual model fitting, persistence and API retrieval without Redis."""
    monkeypatch.setenv('MODEL_ARTIFACT_DIR', str(tmp_path))
    monkeypatch.setattr(train_model_task, 'delay', lambda store_id, job_id: train_model_task.run(store_id, job_id))
    records = []
    start = datetime(2022, 1, 1)
    for cid in range(80):
        # Both returning and inactive customers exist in every evaluation period.
        for day in range(cid % 5, 721 if cid < 40 else 201, 20):
            records.append({'order_id': f'{cid}-{day}', 'customer_id': str(cid), 'order_date': (start + timedelta(days=day)).isoformat(), 'order_value': 20 + cid})
    csv = pd.DataFrame(records).to_csv(index=False)
    with SessionLocal() as db:
        _, headers = identity(db, 'training')
        client = TestClient(app)
        response = client.post('/api/v1/map-and-train', headers=headers, data={'column_mapping': json.dumps({key: key for key in records[0]})}, files={'file': ('history.csv', csv, 'text/csv')})
        assert response.status_code == 200, response.text
        store_id = response.json()['store_id']
        overview = client.get(f'/api/v1/stores/{store_id}/overview', headers=headers).json()
        assert overview['status'] == 'active', overview
        assert overview['total_customers'] == 80
        customers = client.get(f'/api/v1/stores/{store_id}/customers', headers=headers).json()
        assert customers['total'] == 80
        assert client.get(f'/api/v1/sync-jobs/{response.json()["sync_job_id"]}', headers=headers).json()['status'] == 'completed'
        run = db.query(ModelRun).filter(ModelRun.store_id == store_id).one()
        assert run.artifact_path and list(tmp_path.rglob('*.joblib'))
        metrics = json.loads(run.metrics_json)
        assert metrics['evaluation'] == 'untouched temporal holdout'
        assert metrics['model_type'] == 'logistic_regression'
        from joblib import load
        from sklearn.linear_model import LogisticRegression
        artifact = load(run.artifact_path)
        fitted = artifact['model'].calibrated_classifiers_[0].estimator
        assert isinstance(fitted.named_steps['logisticregression'], LogisticRegression)
        export = client.get(f'/api/v1/stores/{store_id}/customers/export.csv', headers=headers)
        assert export.status_code == 200
        assert len(export.text.splitlines()) > 1
