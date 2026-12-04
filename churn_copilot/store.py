"""Read-only order imports for Churn Copilot."""
import os
import re
from urllib.parse import urlsplit

import httpx

COLUMNS = ("customer_id", "order_id", "order_date", "order_value", "currency")

SHOPIFY_ORDERS = """
query DemoOrders($after: String) {
  orders(first: 100, after: $after, query: "test:false AND cancelled_at:null AND (financial_status:paid OR financial_status:partially_refunded)") {
    pageInfo { hasNextPage endCursor }
    nodes {
      id
      createdAt
      customer { id }
      currentTotalPriceSet { shopMoney { amount currencyCode } }
    }
  }
}
"""


class StoreImportError(Exception):
    pass


def store_setting(name):
    return os.getenv(f"CHURN_{name}") or os.getenv(f"DEMO_{name}", "")


def shopify_orders(client):
    shop = store_setting("SHOPIFY_SHOP").strip().lower()
    token = store_setting("SHOPIFY_TOKEN")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.myshopify\.com", shop):
        raise StoreImportError("Set CHURN_SHOPIFY_SHOP to your myshopify.com domain before starting Churn Copilot.")
    if not token:
        client_id = store_setting("SHOPIFY_CLIENT_ID")
        client_secret = store_setting("SHOPIFY_CLIENT_SECRET")
        if not client_id or not client_secret:
            raise StoreImportError("Set CHURN_SHOPIFY_CLIENT_ID and CHURN_SHOPIFY_CLIENT_SECRET, then restart Churn Copilot.")
        auth = client.post(
            f"https://{shop}/admin/oauth/access_token",
            data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": client_secret},
        )
        if auth.is_error:
            raise StoreImportError(f"Shopify rejected the credentials (HTTP {auth.status_code}). Confirm the app is installed and belongs to the store's organization.")
        token = auth.json()["access_token"]
    cursor = None
    for _ in range(500):
        response = client.post(
            f"https://{shop}/admin/api/2026-10/graphql.json",
            headers={"X-Shopify-Access-Token": token},
            json={"query": SHOPIFY_ORDERS, "variables": {"after": cursor}},
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("errors"):
            raise StoreImportError("Shopify rejected the orders query. Check the token and order access scopes.")
        connection = payload["data"]["orders"]
        for order in connection["nodes"]:
            if order["customer"]:
                money = order["currentTotalPriceSet"]["shopMoney"]
                yield (order["customer"]["id"].rsplit("/", 1)[-1], order["id"], order["createdAt"], money["amount"], money["currencyCode"])
        page = connection["pageInfo"]
        if not page["hasNextPage"]:
            return
        if not page["endCursor"] or page["endCursor"] == cursor:
            raise StoreImportError("Shopify pagination did not advance.")
        cursor = page["endCursor"]
    raise StoreImportError("This store exceeds the import limit. Upload a filtered CSV instead.")


def woocommerce_orders(client):
    base = store_setting("WOO_URL").strip().rstrip("/")
    key = store_setting("WOO_KEY")
    secret = store_setting("WOO_SECRET")
    parsed = urlsplit(base)
    if not key or not secret or parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise StoreImportError("Set CHURN_WOO_URL to your HTTPS store URL and supply a read-only CHURN_WOO_KEY and CHURN_WOO_SECRET.")
    for page in range(1, 501):
        response = client.get(
            f"{base}/wp-json/wc/v3/orders",
            auth=(key, secret),
            params={"page": page, "per_page": 100, "orderby": "id", "order": "asc",
                    "_fields": "id,customer_id,date_created_gmt,total,currency,status"},
        )
        response.raise_for_status()
        orders = response.json()
        for order in orders:
            if order["customer_id"] and order["status"] in {"completed", "processing"}:
                yield (str(order["customer_id"]), str(order["id"]), order["date_created_gmt"], order["total"], order["currency"])
        total_pages = response.headers.get("X-WP-TotalPages")
        if len(orders) < 100 or (total_pages and page >= int(total_pages)):
            return
    raise StoreImportError("This store exceeds the import limit. Upload a filtered CSV instead.")


def fetch_orders(provider):
    importer = {"shopify": shopify_orders, "woocommerce": woocommerce_orders}[provider]
    try:
        with httpx.Client(timeout=20, follow_redirects=False, trust_env=False) as client:
            orders = list(importer(client))
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        raise StoreImportError(f"Store returned HTTP {status}. Check the URL, credentials, permissions, or rate limit.") from exc
    except (httpx.RequestError, ValueError, KeyError, TypeError) as exc:
        raise StoreImportError("Could not read order history from the store. Check the HTTPS URL and API configuration.") from exc

    if not orders:
        raise StoreImportError("No eligible orders with customer IDs were returned.")
    if len({order[-1] for order in orders}) != 1:
        raise StoreImportError("Churn Copilot expects one currency. Upload a CSV filtered to one currency.")
    return orders
