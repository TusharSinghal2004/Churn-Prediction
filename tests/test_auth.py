import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine, get_db
from sqlalchemy.orm import sessionmaker

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

def test_tenant_isolation():
    res_a = client.post("/api/v1/auth/register", json={
        "email": "a@tenant.com",
        "password": "test-password-123",
        "tenant_name": "Tenant A"
    })
    assert res_a.status_code == 200
    token_a = res_a.json()["access_token"]
    
    res_b = client.post("/api/v1/auth/register", json={
        "email": "b@tenant.com",
        "password": "test-password-123",
        "tenant_name": "Tenant B"
    })
    assert res_b.status_code == 200
    token_b = res_b.json()["access_token"]
    
    # Create Store in Tenant A via demo endpoint
    client.post("/api/v1/demo/create", headers={"Authorization": f"Bearer {token_a}"})
    
    # Get stores for Tenant A
    res_stores_a = client.get("/api/v1/stores", headers={"Authorization": f"Bearer {token_a}"})
    stores_a = res_stores_a.json()
    assert len(stores_a) == 1
    store_id = stores_a[0]["id"]
    
    # Tenant B tries to list stores
    res_stores_b = client.get("/api/v1/stores", headers={"Authorization": f"Bearer {token_b}"})
    assert len(res_stores_b.json()) == 0
    
    # Tenant B tries to get Tenant A's store directly
    res_store_b_direct = client.get(f"/api/v1/stores/{store_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert res_store_b_direct.status_code == 404
