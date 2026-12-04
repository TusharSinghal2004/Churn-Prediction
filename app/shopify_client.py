import os
import httpx
import redis
from datetime import datetime
from sqlalchemy.orm import Session
from app.models import Store
from app.crypto import encrypt_credentials, decrypt_credentials
import logging

logger = logging.getLogger(__name__)

class ShopifyClient:
    def __init__(self, store: Store, db: Session, redis_client=None):
        self.store = store
        self.db = db
        self.redis_client = redis_client or redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
        self.client_id = os.environ.get("SHOPIFY_CLIENT_ID")
        self.client_secret = os.environ.get("SHOPIFY_CLIENT_SECRET")
        self.base_url = f"https://{self.store.shop_domain}/admin/api/2024-01"

    def _get_access_token(self):
        if self.store.token_type != "expiring":
            return decrypt_credentials(self.store.encrypted_credentials)

        # Check if near expiry (< 5 min)
        if self.store.token_expires_at and (self.store.token_expires_at - datetime.utcnow()).total_seconds() < 300:
            self._refresh_token_locked()

        return decrypt_credentials(self.store.encrypted_credentials)

    def _refresh_token_locked(self, force=False):
        lock = self.redis_client.lock(f"shopify_refresh_{self.store.id}", timeout=10)
        acquired = lock.acquire(blocking=True, blocking_timeout=5)
        if not acquired:
            # Another worker is refreshing, just wait a bit and reload from db
            self.db.refresh(self.store)
            return

        try:
            # Double check after acquiring lock
            self.db.refresh(self.store)
            if not force and self.store.token_expires_at and (self.store.token_expires_at - datetime.utcnow()).total_seconds() >= 300:
                return

            self._execute_refresh()
        finally:
            lock.release()

    def _execute_refresh(self):
        if not self.store.encrypted_refresh_token:
            self._mark_error()
            return
            
        refresh_token = decrypt_credentials(self.store.encrypted_refresh_token)
        url = f"https://{self.store.shop_domain}/admin/oauth/access_token"
        
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": refresh_token,
            "access_token": decrypt_credentials(self.store.encrypted_credentials)
        }
        
        # Note: Shopify officially uses grant_type for OAuth standard compliant endpoints if applicable,
        # but docs state it's typically just POSTing to the token URL with refresh_token.
        # However, for testing purposes, we assume a standard payload structure.
        
        try:
            resp = httpx.post(url, json=payload, timeout=10.0)
            if resp.status_code != 200:
                logger.error("Token refresh failed for store %s (HTTP %s)", self.store.id, resp.status_code)
                self._mark_error()
                return

            data = resp.json()
            new_access_token = data.get("access_token")
            new_refresh_token = data.get("refresh_token")
            expires_in = data.get("expires_in", 3600)
            
            from datetime import timedelta
            
            self.store.encrypted_credentials = encrypt_credentials(new_access_token)
            if new_refresh_token:
                self.store.encrypted_refresh_token = encrypt_credentials(new_refresh_token)
            self.store.token_expires_at = datetime.utcnow() + timedelta(seconds=expires_in)
            self.store.error_code = None
            self.store.status = "connected"
            
            self.db.commit()
        except Exception as e:
            logger.error(f"Error during refresh for store {self.store.id}: {e}")
            self._mark_error()

    def _mark_error(self):
        self.store.status = "error"
        self.store.error_code = "reauth_required"
        self.db.commit()

    def get(self, endpoint: str, **kwargs):
        return self._request("GET", endpoint, **kwargs)

    def post(self, endpoint: str, **kwargs):
        return self._request("POST", endpoint, **kwargs)

    def _request(self, method: str, endpoint: str, retried=False, **kwargs):
        token = self._get_access_token()
        headers = kwargs.pop("headers", {})
        headers["X-Shopify-Access-Token"] = token
        headers["Content-Type"] = "application/json"
        
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        
        kwargs.setdefault("timeout", 30.0)
        resp = httpx.request(method, url, headers=headers, **kwargs)
        
        if resp.status_code == 401 and not retried and self.store.token_type == "expiring":
            self._refresh_token_locked(force=True)
            return self._request(method, endpoint, retried=True, **kwargs)
            
        return resp
