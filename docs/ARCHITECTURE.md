# Architecture

## System context

```mermaid
flowchart LR
    A[Visitor] --> B[Sign up / sign in]
    B --> C[Password hash verification]
    C --> D[(Users + session digests)]
    D --> E[HTTP-only session cookie]
    E --> F[Authenticated KAVREN workspace]
    G[Official AGMARKNET / OGD CSV] --> H[CSV ingestion endpoint]
    I[Optional Data.gov.in API] --> J[Opt-in API adapter]
    J --> K[Normalization and validation]
    H --> K
    L[Synthetic demo fixture] --> K
    K --> M[(PostgreSQL / SQLite)]
    K --> N[Ingestion run audit]
    M --> O[Market analytics services]
    O --> P[FastAPI v1]
    P --> F
    O --> Q[Anomaly signals]
    O --> R[Forecast evaluation]
```

## Runtime boundaries

- **Authentication layer:** `app/api/auth.py` exposes signup, login, logout and current-account endpoints. Password hashing and opaque-session lifecycle are isolated under `app/services/security/`.
- **HTTP authorization:** `app/api/dependencies.py` resolves the HTTP-only cookie against the session-digest table. All market and ingestion routes depend on an authenticated account.
- **HTTP layer:** `app/api/routes.py` validates query parameters, applies upload limits and invokes service-layer functions. Business logic stays outside route handlers.
- **Persistence layer:** SQLAlchemy 2 models map market observations, ingestion runs, users and browser sessions. Alembic owns schema evolution; `create_all` remains a safe development bootstrap.
- **Ingestion layer:** adapters produce dictionaries; the normalizer maps aliases and validates dates, numeric values and identity fields; the pipeline upserts in bounded batches.
- **Analytics layer:** services derive summaries, market comparisons, anomalies and forecasts from persisted observations.
- **Presentation layer:** a static browser app calls the same-origin JSON API. No separate frontend build toolchain is required.

## Account and session lifecycle

1. Signup validates the name, email and password and normalizes the email address.
2. The password is salted and hashed using PBKDF2-HMAC-SHA256 before persistence.
3. A high-entropy opaque browser session token is generated; only its SHA-256 digest is stored with an expiry.
4. The raw token is returned only in an HTTP-only, SameSite=Lax cookie, Secure in production.
5. Protected API routes hash the presented token and resolve an unrevoked, unexpired session before accessing the user.
6. Logout revokes the database session and clears the browser cookie.

User identity is separate, but market observations and ingestion runs are currently shared globally between signed-in accounts. This deployment is not tenant-isolated.

## Ingestion lifecycle

1. Read source rows from CSV or the optional API connector.
2. Normalize source header names to canonical fields.
3. Parse dates and numeric values; reject invalid identities, prices and inverted price ranges.
4. Calculate the natural observation key.
5. In bounded chunks, retrieve matching observations and update them, or insert new rows.
6. Commit observations and the ingestion-run audit record.
7. Display inserted / updated / rejected counts to the operator.

The natural key is `(observation_date, state, district, market, commodity, variety)`. It intentionally omits prices so corrected source submissions update existing observations.

## Analytics data flow

- Dashboard and trend functions aggregate observations by date.
- Market comparison selects the latest available record per market. Different reporting dates are possible and are returned in the result.
- Anomaly detection groups each market series and calculates rolling baselines using prior rows only; the current observation is excluded from its own baseline.
- Forecasting builds lag features in chronological order, evaluates on a later holdout period, and compares the model with a naive last-observation predictor before fitting on all available rows for the requested future horizon.

## Persistence and deployment

- SQLite is the default developer database.
- PostgreSQL is the deployment database; URLs using `postgres://` or `postgresql://` are normalized to the psycopg driver.
- `DATABASE_URL` must be supplied as a secret in managed hosting. Use a durable database with backups for accounts and sessions.
- `GET /health/live` checks process liveness; `GET /health/ready` checks database connectivity.
- Docker Compose provides a local PostgreSQL instance and persistent named volume. `render.yaml` defines the Docker web service and requests an external `DATABASE_URL`.

## Scalability considerations

The current single-process API is suitable for a portfolio-scale deployment and moderate datasets. For larger national history or multiple concurrent imports, the next steps are:

- per-tenant data ownership and role-based access controls;
- distributed authentication rate limiting and account recovery;
- PostgreSQL COPY/staging-table bulk ingestion and merge/upsert;
- paginated historical APIs and query-level date bounds;
- asynchronous ingestion workers and job state;
- materialized daily aggregates for common dashboard queries;
- cache invalidation keyed by imported date ranges;
- scheduled data-freshness monitoring.
