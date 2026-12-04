import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine
from sqlalchemy.orm import sessionmaker
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
from app.database import get_db

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
from app.models import Tenant, Store, User, ModelRun, Prediction, SyncJob, Order
from app.auth import get_password_hash, create_access_token
import json
import datetime
import io
import pandas as pd

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db():
    db = TestingSessionLocal()
    yield db
    db.close()

@pytest.fixture
def client_with_token(db):
    t = Tenant(name="Evidence Tenant")
    db.add(t)
    db.commit()
    db.refresh(t)
    
    import uuid
    email = f"test_{uuid.uuid4().hex[:6]}@evidence.com"
    u = User(email=email, password_hash=get_password_hash("test-password-123"), tenant_id=t.id)
    db.add(u)
    db.commit()
    db.refresh(u)
    
    token = create_access_token(data={"sub": str(u.id)})
    client = TestClient(app)
    return client, token, t

def test_rate_limit_429(client_with_token):
    client, token, t = client_with_token
    # Register limit is 5/min. Let's make 6 requests.
    for _ in range(5):
        res = client.post("/api/v1/auth/register", json={
            "email": f"dummy{_}@example.com",
            "password": "test-password-123",
            "tenant_name": "Dummy"
        })
    
    # The 6th should 429
    res_429 = client.post("/api/v1/auth/register", json={
        "email": "dummy6@example.com",
        "password": "test-password-123",
        "tenant_name": "Dummy"
    })
    
    assert res_429.status_code == 429
    error_data = res_429.json()
    assert "error" in error_data
    assert error_data["error"]["code"] == "rate_limit_exceeded"

def test_csv_upload_and_evidence(client_with_token, db, monkeypatch):
    client, token, t = client_with_token
    
    # Create dummy CSV
    csv_data = "order_id,cust_id,date,val\n"
    csv_data += "1,C1,2023-01-01,100\n"
    csv_data += "2,C1,2023-02-01,150\n"
    csv_data += "3,C2,2023-03-01,200\n"
    
    # Test get-columns
    res_cols = client.post("/api/v1/get-columns", 
                           files={"file": ("test.csv", io.BytesIO(csv_data.encode('utf-8')), "text/csv")},
                           headers={"Authorization": f"Bearer {token}"})
    assert res_cols.status_code == 200
    assert res_cols.json() == {"columns": ["order_id", "cust_id", "date", "val"]}
    
    # Mock celery delay
    import app.routers.api_v1
    import app.worker
    mock_delay = lambda *args, **kwargs: None
    monkeypatch.setattr(app.worker.train_model_task, "delay", mock_delay)
    
    # Test map-and-train
    mapping = {
        "order_id": "order_id",
        "customer_id": "cust_id",
        "order_date": "date",
        "order_value": "val"
    }
    res_map = client.post("/api/v1/map-and-train",
                          data={"column_mapping": json.dumps(mapping)},
                          files={"file": ("test.csv", io.BytesIO(csv_data.encode('utf-8')), "text/csv")},
                          headers={"Authorization": f"Bearer {token}"})
    
    assert res_map.status_code == 200
    store_id = res_map.json()["store_id"]
    
    db.expire_all()
    # Assert orders were written to DB
    orders = db.query(Order).filter(Order.store_id == store_id).all()
    assert len(orders) == 3
    
    # Now fake a ModelRun and Prediction to test the API shapes and evidence
    mr = ModelRun(
        store_id=store_id,
        churn_window_days=90,
        n_customers=2,
        churn_rate=0.5,
        metrics_json=json.dumps({
            "roc_auc": 0.85,
            "pr_auc": 0.75,
            "brier_score": 0.15,
            "reliability_10_bin": [0.1]*10,
            "precision_top_10_pct": 0.9,
            "recall_top_10_pct": 0.4
        }),
        is_active=True
    )
    db.add(mr)
    db.commit()
    db.refresh(mr)
    
    pred = Prediction(
        model_run_id=mr.id,
        customer_id="C1",
        churn_probability=0.8,
        predicted_clv=500.0,
        expected_next_order_date=datetime.datetime.utcnow(),
        top_features_json=json.dumps(["recency", "freq_90d", "aov"]),
        recommendation="send_discount"
    )
    db.add(pred)
    db.commit()
    
    # Test /stores
    res_stores = client.get("/api/v1/stores", headers={"Authorization": f"Bearer {token}"})
    assert res_stores.status_code == 200
    assert len(res_stores.json()) == 1
    
    res_model = client.get(f"/api/v1/stores/{store_id}/model", headers={"Authorization": f"Bearer {token}"})
    assert res_model.status_code == 200
    ov = res_model.json()
    assert ov["metrics"]["roc_auc"] == 0.85
    assert ov["metrics"]["pr_auc"] == 0.75
    assert ov["metrics"]["brier_score"] == 0.15
    assert "reliability_10_bin" in ov["metrics"]
    
    # Test /customers
    res_customers = client.get(f"/api/v1/stores/{store_id}/customers", headers={"Authorization": f"Bearer {token}"})
    assert res_customers.status_code == 200
    custs = res_customers.json()
    assert len(custs["customers"]) == 1
    c = custs["customers"][0]
    assert "churn_probability" in c
    assert "predicted_clv" in c
    assert "expected_next_order_date" in c
    assert "top_features_json" in c
    assert "recommendation" in c

def test_health_and_ready(client_with_token):
    client, _, _ = client_with_token
    res_h = client.get("/health")
    assert res_h.status_code == 200
    assert res_h.json() == {"status": "healthy"}
    
    res_r = client.get("/ready")
    assert res_r.status_code in [200, 503] # Depending on if redis is up in tests
