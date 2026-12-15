# Security notes

## Implemented controls

- Passwords are hashed with PBKDF2-HMAC-SHA256 (600,000 iterations and a per-password random salt); plaintext passwords are never stored.
- Browser sessions use cryptographically random opaque tokens. Only SHA-256 token digests are persisted in `user_sessions`.
- Session cookies are HTTP-only, SameSite=Lax, path-scoped to `/`, expiry-limited and Secure automatically in production (or when explicitly configured).
- Logout revokes the server-side session and clears the browser cookie. Expired sessions are rejected and revoked when presented; expired rows are cleaned during session creation.
- Workspace market and ingestion APIs require an authenticated session. The public preview exposes read endpoints backed by a separate, read-only SQLite snapshot from the repository fixture. It does not query the workspace database.
- Email addresses are normalized to lowercase and protected by a database uniqueness constraint.
- Login errors do not disclose whether an email address exists.
- CSV upload is restricted to `.csv` and a configurable byte limit (`MAX_UPLOAD_MB`).
- A configurable `INGESTION_TOKEN` can additionally restrict shared-dataset imports using a constant-time comparison.
- CORS is disabled unless explicit origins are configured; credentialed CORS is only enabled for that configured allow-list.
- Database credentials and API keys are environment-driven; `.env` is ignored by Git.
- The UI escapes source-provided text before rendering it into HTML.

## Deployment requirements

- Deploy behind HTTPS and set `APP_ENV=production`; this makes the session cookie Secure by default.
- Use managed PostgreSQL with durable storage and tested backups. Do not use ephemeral local SQLite storage for public accounts.
- Keep the web service and database network access restricted to the required services.
- Put secrets in the hosting provider's secret manager, not in source control or screenshots.
- Configure `INGESTION_TOKEN` if only trusted operators should upload into the globally shared market dataset.
- Keep dependencies patched; consider a managed WAF/rate limiter and centralized authentication monitoring before meaningful public traffic.
- Review every source CSV before import; market source metadata and units can be inconsistent.

## Known limitations

- This release does not send email verification or password-reset messages. It has no transactional-email provider configured.
- All signed-in users share the same market observations and ingestion audit history. There are no organization roles, per-user datasets or tenant isolation; do not use it for confidential client data.
- There is no dedicated distributed login rate limiter, account-recovery workflow or admin approval process yet. Add these controls before operating as a commercial public service.
- SameSite=Lax is used for cookie-based session protection. If future cross-origin clients are introduced, implement explicit CSRF protection and revisit CORS/cookie policy.
