# Data security for Churn Copilot

The main security boundary is the merchant workspace. A customer identifier is unique only within a store; it must never grant access by itself. Transaction data, generated predictions, trained models, export files, and connector tokens all need tenant-aware access and retention controls.

## Controls implemented

- Store, customer, cohort, segment, job, and export APIs derive workspace ownership from the authenticated user. Regression tests exercise access from a second workspace.
- Customer erasure scopes predictions through the store's model-run IDs. It deletes the corresponding customer and order records, invalidates that store's trained artifacts, and leaves another store's matching customer ID untouched. This fixes a cross-store deletion vulnerability. Remaining customers need retraining after an erasure invalidates their model.
- CSV imports select only mapped transaction columns; extra names, emails, and addresses are not persisted. IDs remain strings. Files are bounded, numerical values must be finite and nonnegative, and duplicates are skipped.
- JWTs expire after one hour. Invalid subject values return 401. Development signing keys are random when not configured; production requires an explicit signing key of at least 32 characters. Production also requires a credential-encryption key.
- Browser bearer tokens remain in memory and are cleared with the query cache at sign out. This reduces persistent token exposure but does not prevent token theft by active script injection. Production should consider server-managed sessions with Secure, HttpOnly, SameSite cookies and the corresponding CSRF protection.
- Passwords use bcrypt through Passlib. New accounts require at least 12 characters. Connector credentials use Fernet encryption. Encryption keys must remain private, stable across API and worker restarts, and independently backed up.
- Unexpected API errors return a generic error and request ID. Token-refresh failures log status codes rather than upstream response bodies. Sensitive API responses send Cache-Control: no-store.
- Customer CSV exports escape common spreadsheet formula prefixes and exclude campaign-control customers unless explicitly requested. Task results expire after one hour; privacy request processing no longer writes files named from external customer IDs.
- Local Compose database and Redis ports bind to loopback. Runtime databases, model artifacts, browser dependencies, vector indexes, and secrets are excluded from new Git additions by ignore rules. Files already tracked remain tracked until deliberately removed from the index.

## Before handling real customer data

1. **Separate environments and identities.** Use distinct development, staging, and production databases, encryption keys, API credentials, and service accounts. Add roles for viewing, exporting, connecting stores, and administrative RAG reindexing. Add MFA to privileged access.
2. **Enforce tenant isolation below the API.** Consider PostgreSQL row-level security with tenant-scoped transactions. Apply ownership checks to background jobs, storage paths, caches, and model access too. Add tests that enumerate every tenant-owned route, not only the routes covered today.
3. **Protect storage and transport.** Put the app behind HTTPS. Keep database and Redis endpoints private, authenticated, and encrypted where the environment requires it. Encrypt database volumes, model storage, exports, and backups. Store master keys in a secret manager and design key rotation before rotating a live Fernet key.
4. **Define deletion and retention.** Agree on raw-transaction, prediction, job, model, export, log, and backup retention periods. Expire old artifacts and exports automatically. Verify restores preserve deletion requests. Track privacy-request fulfillment through a verified merchant workflow; returning a task result is not a complete customer-facing fulfillment process.
5. **Audit access and exports.** Record actor, workspace, object, operation, result, and timestamp without tokens or raw customer profiles. Alert on unusual exports and repeated cross-tenant access attempts. Protect audit logs from modification.
6. **Harden uploads and execution.** Add reverse-proxy limits for streaming/chunked requests and multipart parsing, worker time/memory quotas, per-tenant training limits, and protection against simultaneous imports. The application content-length check alone does not bound every streaming request before parsing.
7. **Control model and LLM inputs.** Only load trusted server-generated joblib artifacts; deserializing an uploaded pickle can execute code. Keep personal data out of shared vector collections and prompts. Use only approved playbooks, validate generated outputs, and require human review before any campaign. The shared reindex endpoint still needs an administrator permission model.
8. **Audit dependencies and deployment.** Create a tested dependency lock, scan for vulnerabilities, upgrade the older FastAPI/ML stack with regression checks, remove development secrets/source mounts/reload mode, and run as a restricted service user. Current passing tests do not certify dependency security.
9. **Finish the connector boundary.** Shopify bulk sync and webhook registration remain incomplete. Enforce exclusive ownership of an installed shop, single-use OAuth state bound to the shop, current API contracts, webhook replay protection, and end-to-end reconnect/deletion tests before enabling it for merchants.
10. **Review legal obligations with the business.** Determine applicable privacy requirements from merchant/customer locations, processing purpose, and contracts. This engineering checklist is not a legal compliance certification.

Pseudonymous IDs, hashed email addresses, and model features can still be personal data when linkable to an individual. Collect the minimum necessary fields and treat model artifacts as sensitive derived data.

Reference: [OWASP multi-tenant security guidance](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).
