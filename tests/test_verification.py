import pytest
import asyncio
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.database import Base, get_db
from app.models import Tenant, User, Store, Order, ModelRun, Prediction
from app.auth import get_password_hash, create_access_token
import hmac
import hashlib
import json
import base64
import uuid

# Setup test DB
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

def test_tenant_isolation():
    db = TestingSessionLocal()
    t1 = Tenant(name="Tenant A")
    t2 = Tenant(name="Tenant B")
    db.add_all([t1, t2])
    db.commit()
    
    s1 = Store(tenant_id=t1.id, platform="shopify", shop_domain="shopa.myshopify.com")
    db.add(s1)
    db.commit()
    
    u1 = User(email="a@test.com", password_hash="hash", tenant_id=t1.id)
    u2 = User(email="b@test.com", password_hash="hash", tenant_id=t2.id)
    db.add_all([u1, u2])
    db.commit()
    db.refresh(u1)
    db.refresh(u2)
    
    token1 = create_access_token(data={"sub": str(u1.id)})
    token2 = create_access_token(data={"sub": str(u2.id)})
    
    # Tenant A should see s1
    res1 = client.get(f"/api/v1/stores/{s1.id}", headers={"Authorization": f"Bearer {token1}"})
    assert res1.status_code == 200
    
    # Tenant B should NOT see s1
    res2 = client.get(f"/api/v1/stores/{s1.id}", headers={"Authorization": f"Bearer {token2}"})
    assert res2.status_code == 404

    # UI endpoints isolation
    res3 = client.get(f"/api/v1/stores/{s1.id}/cohorts", headers={"Authorization": f"Bearer {token2}"})
    assert res3.status_code == 404
    
    res4 = client.get(f"/api/v1/stores/{s1.id}/segments", headers={"Authorization": f"Bearer {token2}"})
    assert res4.status_code == 404
    
    res5 = client.get(f"/api/v1/stores/{s1.id}/customers/export.csv", headers={"Authorization": f"Bearer {token2}"})
    assert res5.status_code == 404
    
    res6 = client.get(f"/api/v1/stores/{s1.id}/customers/CUST-123", headers={"Authorization": f"Bearer {token2}"})
    assert res6.status_code == 404


def test_webhook_hmac(monkeypatch):
    import app.worker
    def mock_delay(*args, **kwargs):
        pass
    monkeypatch.setattr(app.worker.process_shopify_webhook, "delay", mock_delay)
    
    secret = "test_secret"
    import os
    os.environ["SHOPIFY_CLIENT_SECRET"] = secret
    
    payload = {"id": 12345, "customer": {"id": 999}}
    raw_body = json.dumps(payload).encode('utf-8')
    computed_hmac = base64.b64encode(hmac.new(secret.encode('utf-8'), raw_body, hashlib.sha256).digest()).decode('utf-8')
    
    headers = {
        "X-Shopify-Topic": "orders/create",
        "X-Shopify-Shop-Domain": "test.myshopify.com",
        "X-Shopify-Hmac-Sha256": computed_hmac
    }
    
    res = client.post("/integrations/shopify/webhooks", content=raw_body, headers=headers)
    assert res.status_code == 200
    
    # Tampered
    res2 = client.post("/integrations/shopify/webhooks", content=b'{"tampered":true}', headers=headers)
    assert res2.status_code == 401

def test_logs_no_secrets(caplog):
    # Make a request with a fake token in header
    fake_token = "secret_token_123"
    client.get("/api/v1/stores", headers={"Authorization": f"Bearer {fake_token}"})
    
    for record in caplog.records:
        assert fake_token not in record.message

def test_gdpr_webhooks():
    import os
    from app.worker import process_shopify_webhook
    from app.models import Store, Order
    db = TestingSessionLocal()
    s = Store(tenant_id=1, platform="shopify", shop_domain="gdpr.myshopify.com")
    db.add(s)
    db.commit()
    o = Order(store_id=s.id, external_order_id="123", customer_id="C1", order_date=datetime.datetime.utcnow(), order_value=10.0)
    db.add(o)
    db.commit()
    
    # Redact customer
    process_shopify_webhook("customers/redact", "gdpr.myshopify.com", {"customer": {"id": "C1"}})
    assert db.query(Order).filter(Order.store_id == s.id).count() == 0
    
    # Redact shop
    process_shopify_webhook("shop/redact", "gdpr.myshopify.com", {})
    db.refresh(s)
    assert s.status == "redacted"
    db.close()
