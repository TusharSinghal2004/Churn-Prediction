# Decisions Log

## Shopify Expiring Tokens
- **Context:** Shopify requires expiring offline tokens for new public apps and extends this to all public apps on 2027-01-01.
- **Documentation:**
  - [Expiring access tokens](https://shopify.dev/docs/apps/auth/oauth/expiring-access-tokens)
- **Decision:** Implemented expiring tokens using a local Redis lock to rotate `refresh_token` safely across Celery workers.

## WooCommerce Support
- **Context:** Integration was initially planned but lacked clarity on auth patterns and test environments.
- **Decision:** WooCommerce is explicitly deferred for a later phase. We removed it from the UI.
