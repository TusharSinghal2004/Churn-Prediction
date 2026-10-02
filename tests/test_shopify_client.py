import pytest
import datetime
import httpx
from unittest.mock import Mock, patch
from app.models import Store, Tenant
from app.database import Base, engine
from sqlalchemy.orm import sessionmaker
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
from app.crypto import encrypt_credentials
from app.shopify_client import ShopifyClient
import threading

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
def store(db):
    t = Tenant(name="Test Tenant")
    db.add(t)
    db.commit()
    
    s = Store(
        tenant_id=t.id,
        platform="shopify",
        shop_domain="test.myshopify.com",
        encrypted_credentials=encrypt_credentials("access"),
        encrypted_refresh_token=encrypt_credentials("refresh"),
        token_type="expiring",
        token_expires_at=datetime.datetime.utcnow() + datetime.timedelta(minutes=10)
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s

def test_legacy_token_works(db, store, monkeypatch):
    store.token_type = "legacy"
    db.commit()
    
    mock_request = Mock()
    mock_request.return_value.status_code = 200
    monkeypatch.setattr(httpx, "request", mock_request)
    
    client = ShopifyClient(store, db, redis_client=Mock())
    client.get("orders.json")
    
    # Should not refresh, should just use access token
    mock_request.assert_called_once()
    assert mock_request.call_args[1]["headers"]["X-Shopify-Access-Token"] == "access"

def test_refresh_before_expiry(db, store, monkeypatch):
    # Set to expire in 1 min (< 5 min)
    store.token_expires_at = datetime.datetime.utcnow() + datetime.timedelta(minutes=1)
    db.commit()
    
    mock_post = Mock()
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {
        "access_token": "new_access",
        "refresh_token": "new_refresh",
        "expires_in": 3600
    }
    monkeypatch.setattr(httpx, "post", mock_post)
    
    mock_request = Mock()
    mock_request.return_value.status_code = 200
    monkeypatch.setattr(httpx, "request", mock_request)
    
    redis_mock = Mock()
    lock_mock = Mock()
    lock_mock.acquire.return_value = True
    redis_mock.lock.return_value = lock_mock
    
    client = ShopifyClient(store, db, redis_client=redis_mock)
    client.get("orders.json")
    
    # Check that refresh occurred
    mock_post.assert_called_once()
    db.refresh(store)
    from app.crypto import decrypt_credentials
    assert decrypt_credentials(store.encrypted_credentials) == "new_access"

def test_refresh_on_401(db, store, monkeypatch):
    mock_post = Mock()
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {
        "access_token": "new_access2",
        "refresh_token": "new_refresh2",
        "expires_in": 3600
    }
    monkeypatch.setattr(httpx, "post", mock_post)
    
    call_count = 0
    def mock_req(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        resp = Mock()
        if call_count == 1:
            resp.status_code = 401
        else:
            resp.status_code = 200
        return resp
        
    monkeypatch.setattr(httpx, "request", mock_req)
    
    redis_mock = Mock()
    lock_mock = Mock()
    lock_mock.acquire.return_value = True
    redis_mock.lock.return_value = lock_mock
    
    client = ShopifyClient(store, db, redis_client=redis_mock)
    res = client.get("orders.json")
    
    assert res.status_code == 200
    mock_post.assert_called_once()
    
def test_refresh_failure_sets_reauth(db, store, monkeypatch):
    store.token_expires_at = datetime.datetime.utcnow() + datetime.timedelta(minutes=1)
    db.commit()
    
    mock_post = Mock()
    mock_post.return_value.status_code = 400
    monkeypatch.setattr(httpx, "post", mock_post)
    
    mock_request = Mock()
    mock_request.return_value.status_code = 200
    monkeypatch.setattr(httpx, "request", mock_request)
    
    redis_mock = Mock()
    lock_mock = Mock()
    lock_mock.acquire.return_value = True
    redis_mock.lock.return_value = lock_mock
    
    client = ShopifyClient(store, db, redis_client=redis_mock)
    client.get("orders.json")
    
    db.refresh(store)
    assert store.status == "error"
    assert store.error_code == "reauth_required"

def test_concurrent_refresh_lock(db, store, monkeypatch):
    store.token_expires_at = datetime.datetime.utcnow() + datetime.timedelta(minutes=1)
    db.commit()
    
    mock_post = Mock()
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {
        "access_token": "new_access_concurrent",
        "refresh_token": "new_refresh_concurrent",
        "expires_in": 3600
    }
    monkeypatch.setattr(httpx, "post", mock_post)
    
    mock_request = Mock()
    mock_request.return_value.status_code = 200
    monkeypatch.setattr(httpx, "request", mock_request)
    
    redis_mock = Mock()
    lock_mock = Mock()
    
    # first call returns true, subsequent false to simulate locking
    call_idx = [0]
    def acquire_side_effect(*args, **kwargs):
        call_idx[0] += 1
        return call_idx[0] == 1
        
    lock_mock.acquire.side_effect = acquire_side_effect
    redis_mock.lock.return_value = lock_mock
    
    client1 = ShopifyClient(store, db, redis_client=redis_mock)
    client2 = ShopifyClient(store, db, redis_client=redis_mock)
    
    client1.get("orders.json")
    client2.get("orders.json")
    
    # Ensure it only posted to refresh once
    assert mock_post.call_count == 1
