from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
import os
import uuid
import hmac
import hashlib
import json
import base64
import httpx
import re
import urllib.parse
from datetime import datetime, timedelta
import time
import random
from app.database import get_db
from app.models import Store, Tenant
from app.auth import get_current_tenant
from app.crypto import encrypt_credentials
import redis

router = APIRouter()

SHOPIFY_CLIENT_ID = os.environ.get("SHOPIFY_CLIENT_ID")
SHOPIFY_CLIENT_SECRET = os.environ.get("SHOPIFY_CLIENT_SECRET")
SHOPIFY_SCOPES = os.environ.get("SHOPIFY_SCOPES", "read_orders,read_customers,read_products")
SHOPIFY_API_VERSION = os.environ.get("SHOPIFY_API_VERSION", "2024-01")
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

# Redis for state TTL
if REDIS_URL.startswith("memory://"):
    class DummyRedis:
        def setex(self, *args, **kwargs): pass
        def get(self, *args, **kwargs): return None
        def delete(self, *args, **kwargs): pass
    redis_client = DummyRedis()
else:
    redis_client = redis.Redis.from_url(REDIS_URL)

SHOP_REGEX = re.compile(r"^[a-zA-Z0-9-]+\.myshopify\.com$")

def verify_shopify_hmac(query_params: dict, hmac_to_verify: str, secret: str) -> bool:
    message = urllib.parse.urlencode({k: v for k, v in sorted(query_params.items()) if k != 'hmac' and k != 'signature'})
    computed_hmac = hmac.new(secret.encode('utf-8'), message.encode('utf-8'), hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed_hmac, hmac_to_verify)

@router.get("/install")
def shopify_install(shop: str, tenant: Tenant = Depends(get_current_tenant)):
    if not SHOP_REGEX.match(shop):
        raise HTTPException(status_code=400, detail="Invalid shop domain")
    
    state = str(uuid.uuid4())
    # Short TTL for state (10 minutes)
    redis_client.setex(f"oauth_state:{state}", 600, str(tenant.id))
    
    redirect_uri = "http://localhost:8000/integrations/shopify/callback"
    
    # Offline access token by NOT providing grant_options[]=per-user
    auth_url = f"https://{shop}/admin/oauth/authorize?client_id={SHOPIFY_CLIENT_ID}&scope={SHOPIFY_SCOPES}&redirect_uri={redirect_uri}&state={state}"
    return {"auth_url": auth_url}

@router.get("/callback")
def shopify_callback(request: Request, db: Session = Depends(get_db)):
    params = dict(request.query_params)
    shop = params.get("shop")
    code = params.get("code")
    hmac_str = params.get("hmac")
    state = params.get("state")
    
    if not all([shop, code, hmac_str, state]):
        raise HTTPException(status_code=400, detail="Missing parameters")
        
    if not SHOP_REGEX.match(shop):
        raise HTTPException(status_code=400, detail="Invalid shop domain")
        
    tenant_id_bytes = redis_client.get(f"oauth_state:{state}")
    if not tenant_id_bytes:
        raise HTTPException(status_code=400, detail="Invalid or expired state")
    
    tenant_id = int(tenant_id_bytes.decode('utf-8'))
    redis_client.delete(f"oauth_state:{state}") # Single use
    
    if not verify_shopify_hmac(params, hmac_str, SHOPIFY_CLIENT_SECRET):
        raise HTTPException(status_code=401, detail="HMAC verification failed")
    
    token_url = f"https://{shop}/admin/oauth/access_token"
    payload = {
        "client_id": SHOPIFY_CLIENT_ID,
        "client_secret": SHOPIFY_CLIENT_SECRET,
        "code": code
    }
    
    resp = httpx.post(token_url, json=payload)
    if resp.status_code != 200:
        raise HTTPException(status_code=400, detail="Failed to get access token")
        
    data = resp.json()
    access_token = data.get("access_token") # This is an offline token for Shopify
    refresh_token = data.get("refresh_token")
    expires_in = data.get("expires_in")
    
    encrypted_token = encrypt_credentials(access_token)
    encrypted_refresh = encrypt_credentials(refresh_token) if refresh_token else None
    
    token_expires_at = datetime.utcnow() + timedelta(seconds=expires_in) if expires_in else None
    token_type = "expiring" if refresh_token else "legacy"
    
    store = db.query(Store).filter(Store.shop_domain == shop, Store.tenant_id == tenant_id).first()
    if not store:
        store = Store(
            tenant_id=tenant_id,
            platform="shopify",
            shop_domain=shop,
            status="connected",
            encrypted_credentials=encrypted_token,
            encrypted_refresh_token=encrypted_refresh,
            token_expires_at=token_expires_at,
            token_type=token_type,
            is_demo=False
        )
        db.add(store)
    else:
        store.encrypted_credentials = encrypted_token
        store.encrypted_refresh_token = encrypted_refresh
        store.token_expires_at = token_expires_at
        store.token_type = token_type
        store.status = "connected"
        store.error_code = None
        
    db.commit()
    
    # Register webhooks async
    from app.worker import register_shopify_webhooks
    register_shopify_webhooks.delay(store.id)
    
    return {"message": "Shopify connected successfully. Webhooks are being registered.", "store_id": store.id}

@router.post("/webhooks")
async def shopify_webhook(request: Request, db: Session = Depends(get_db)):
    topic = request.headers.get("X-Shopify-Topic")
    shop_domain = request.headers.get("X-Shopify-Shop-Domain")
    hmac_header = request.headers.get("X-Shopify-Hmac-Sha256")
    
    if not all([topic, shop_domain, hmac_header]):
        raise HTTPException(status_code=400, detail="Missing Shopify webhook headers")
        
    raw_body = await request.body()
    
    # Verify HMAC before parsing JSON
    secret = os.environ.get("SHOPIFY_CLIENT_SECRET", "")
    if not secret:
        raise HTTPException(status_code=503, detail="Shopify webhook verification is not configured")
    computed_hmac = base64.b64encode(hmac.new(secret.encode('utf-8'), raw_body, hashlib.sha256).digest()).decode('utf-8')
    if not hmac.compare_digest(computed_hmac, hmac_header):
        raise HTTPException(status_code=401, detail="Webhook HMAC verification failed")
        
    try:
        payload = json.loads(raw_body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Invalid webhook JSON")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook payload must be an object")
    
    from app.worker import process_shopify_webhook
    process_shopify_webhook.delay(topic, shop_domain, payload)
    
    return Response(status_code=200)
