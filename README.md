# KAVREN

**Market intelligence. Smarter decisions.**

**[Open Kavren](https://kavren-market-intelligence-cnkg.onrender.com/)** · Select **Explore sample dashboard** for an account-free, read-only workspace. The preview reads only the bundled synthetic Karnataka fixture from a separate database.

KAVREN is a Karnataka-first, India-expandable agricultural wholesale market-intelligence application. It brings market observations into one workspace, compares reporting locations, tracks price and arrival behaviour, flags unusual movements, and evaluates short-horizon price estimates against a naive baseline.

> **Data honesty:** the bundled workspace starts with an explicitly labelled, deterministic synthetic dataset. It is for demonstrating the product and testing the engineering workflows; it is **not** live AGMARKNET data and must never be represented as actual market quotations. Import a verified official source export before using figures for real decisions.

![KAVREN dashboard preview](docs/dashboard-preview.svg)

## Product capabilities

- Public account registration and sign-in with persistent database-backed sessions.
- HTTP-only session cookies, PBKDF2-HMAC-SHA256 password hashing, hashed opaque session tokens, logout/revocation and configurable session lifetime.
- Authenticated market-data APIs and workspace access.
- Six seeded demo commodities: Tomato, Onion, Potato, Turmeric, Maize and Coconut.
- Eight illustrative Karnataka market labels. These market labels and all seeded numeric observations are synthetic.
- CSV ingestion with header normalization, date/numeric validation, rejected-row reporting, bounded-batch upserts and import audit records.
- Historical price/arrival analytics, latest-quote market comparison and explainable anomaly flags using prior observations only.
- A scikit-learn Ridge forecasting experiment with chronological holdout evaluation and naive last-observation baseline comparison.
- Responsive light dashboard with multi-colour price/arrival visualizations, market explorer, signal monitor, outlook and data desk.
- PostgreSQL and SQLite support, Alembic migrations, Docker, Render Blueprint configuration, CI and automated tests.

## Quick start — Windows PowerShell

Use Python 3.12 for the supported local path. Extract the archive and open PowerShell in the extracted project directory.

```powershell
# If the extracted archive contains a kavren folder:
cd .\kavren

# Create the environment FIRST, then activate it
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# Create local settings and apply schema migrations
Copy-Item .env.example .env
alembic upgrade head
python -m app.cli seed-if-empty

# Start on 8011 so it does not conflict with other local apps on 8000
uvicorn app.main:app --reload --port 8011
```

Open **http://127.0.0.1:8011**. Create an account on the sign-up screen, then use the dashboard. API documentation is at **http://127.0.0.1:8011/docs**.

If PowerShell blocks script activation on a new machine, run this once in the current terminal and retry activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

The application startup also creates missing tables and seeds the demo data if `SEED_DEMO_DATA=true`; applying Alembic migrations explicitly remains the recommended setup path. Seeding runs only when the database has no observations and does not overwrite imported records.

### macOS / Linux

```bash
cd kavren
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m app.cli seed-if-empty
uvicorn app.main:app --reload --port 8011
```

## Accounts and session behaviour

1. A visitor opens the website and creates an account using a name, email address and password (minimum 10 characters).
2. A successful registration creates the account and signs the user in immediately. Existing users use the **Sign in** tab.
3. The server stores a PBKDF2-HMAC-SHA256 password hash, never the original password.
4. The server creates a cryptographically random session token, stores only its SHA-256 digest, and sets the raw token in an HTTP-only, SameSite=Lax cookie.
5. Sessions last `SESSION_TTL_DAYS` days (30 by default). In production, set `APP_ENV=production` and serve the app over HTTPS so the cookie is Secure.
6. Sign out revokes the server-side session and clears the cookie. Users can sign in on another browser/device with the same credentials; each device receives its own session.

**Current product boundary:** accounts and sessions are individual, but the market-observation dataset and ingestion history are shared by all signed-in accounts in this portfolio release. This is a shared market workspace, not a private multi-tenant workspace. Do not upload confidential or customer-specific datasets. Configure `INGESTION_TOKEN` in a public deployment if only trusted operators should import shared market records. Email verification and self-service password reset are not included because they require a configured transactional email provider.

## Run with Docker

Docker Compose starts the FastAPI app and PostgreSQL. The first startup applies Alembic migrations and seeds the demo fixture only if the database is empty.

```bash
docker compose up --build -d
```

Open **http://localhost:8011**. To inspect logs:

```bash
docker compose logs -f app
```

Stop services while keeping the named PostgreSQL volume:

```bash
docker compose down
```

Remove the local database volume too (destructive):

```bash
docker compose down -v
```

The Compose credentials are local-development defaults only. Change them before exposing a deployment. For production, use managed PostgreSQL with backups and persistent storage; do not use a local SQLite file on an ephemeral web-service filesystem for public accounts.

## Import verified market data

### Official CSV export

1. Obtain an export from the official AGMARKNET / Open Government Data portal.
2. Verify date coverage, field definitions, price units and arrival units.
3. Sign in, open **Data desk**, and upload the UTF-8 CSV, or call `POST /api/v1/ingestion/csv` with a valid session cookie.
4. Inspect the ingestion run: rows seen, inserted, updated and rejected.
5. Check the dashboard's source label and reporting dates after import. Use **Imported only** to exclude demo observations. The **All records** view explicitly labels mixed data, and forecasts require a single dataset when a market contains both sources.

The importer recognizes common variants such as `Arrival_Date`, `State`, `District`, `Market`, `Commodity`, `Variety`, `Min_Price`, `Max_Price`, `Modal_Price`, and `Arrivals`. Prices are stored as **INR per quintal**. The optional `arrival_tonnes` field is treated as tonnes by this application; verify the source unit before using or labelling that metric. A template is available at `app/static/sample_import_template.csv` and from the Data desk.

### Optional Data.gov.in API adapter

The code includes an opt-in `DataGovInSource` adapter and an authenticated API endpoint:

```text
POST /api/v1/ingestion/data-gov-in?state=Karnataka&limit=500
```

Set these values only after API access is enabled for your account and the resource schema has been confirmed:

```dotenv
DATA_GOV_IN_API_ENABLED=true
DATA_GOV_IN_API_KEY=your_data_gov_in_key
DATA_GOV_IN_RESOURCE_ID=9ef84268-d588-465a-a308-a864a43d0070
```

The OGD API page for this AGMARKNET resource has indicated that API access must be requested. The adapter is disabled by default; the application never pretends it has connected to a live feed. Use verified official CSV import until access is confirmed.

Official references:

- OGD dataset catalogue: <https://data.gov.in/catalog/current-daily-price-various-commodities-various-markets-mandi>
- OGD API resource page: <https://data.gov.in/apis/9ef84268-d588-465a-a308-a864a43d0070>
- AGMARKNET: <https://agmarknet.gov.in/>

## Configuration

Copy `.env.example` to `.env` and set environment-specific values.

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `development` | Set `production` behind HTTPS in deployment. |
| `APP_NAME` | `KAVREN` | Service name used in runtime configuration. |
| `DATABASE_URL` | SQLite file | Use managed PostgreSQL for public deployment and persistent accounts. |
| `SEED_DEMO_DATA` | `true` | Seed synthetic observations only when the database is empty. |
| `SESSION_COOKIE_NAME` | `kavren_session` | HTTP-only browser session cookie name. |
| `SESSION_TTL_DAYS` | `30` | Server-side session lifetime. |
| `SESSION_COOKIE_SECURE` | derived from `APP_ENV` | Set `true` in HTTPS production; leave unset to derive from environment. |
| `INGESTION_TOKEN` | blank | When set, required as `X-Ingestion-Token` for CSV/API imports. |
| `MAX_UPLOAD_MB` | `10` | Maximum uploaded CSV size. |
| `DATA_GOV_IN_API_ENABLED` | `false` | Explicit opt-in for the optional connector. |
| `DATA_GOV_IN_API_KEY` | blank | Data.gov.in API key. |
| `DATA_GOV_IN_RESOURCE_ID` | AGMARKNET resource ID | Resource identifier. |
| `CORS_ORIGINS` | blank | Comma-separated origins; leave blank for same-origin deployment. |

Never commit `.env`, password material, database URLs or API keys.

## API overview

Application APIs are prefixed with `/api/v1`. The signed-in market and ingestion endpoints require a session cookie. The GET endpoints for charts, comparisons, forecasts and filters are also available under `/api/v1/preview` against the isolated, read-only synthetic fixture. Market endpoints support `dataset=all|synthetic|imported`.

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| `POST` | `/auth/signup` | Create an account and start a session. | Public |
| `POST` | `/auth/login` | Verify credentials and start a session. | Public |
| `POST` | `/auth/logout` | Revoke the current session. | Session cookie |
| `GET` | `/auth/me` | Return the signed-in account. | Session cookie |
| `GET` | `/meta/filters` | States, commodities and markets in the database. | Required |
| `GET` | `/dashboard/summary` | Latest snapshot and comparison metrics. | Required |
| `GET` | `/analytics/daily-trend` | Aggregated daily price and arrival trend. | Required |
| `GET` | `/markets` | Latest available quote per market and state benchmark. | Required |
| `GET` | `/observations` | Historical observations for a state/commodity/market. | Required |
| `GET` | `/analytics/anomalies` | Explainable trailing-history anomaly signals. | Required |
| `GET` | `/analytics/forecast` | Forecast and chronological holdout metrics. | Required |
| `POST` | `/ingestion/csv` | Validate, normalize and upsert a CSV. | Required |
| `POST` | `/ingestion/data-gov-in` | Optional API connector; disabled unless configured. | Required |
| `GET` | `/ingestion/runs` | Ingestion audit history. | Required |

Health endpoints remain available for hosting probes:

- `GET /health/live` — process liveness.
- `GET /health/ready` — database connectivity readiness.

Interactive OpenAPI documentation: `/docs`.

For command-line API inspection, use a browser session or a client that retains cookies. Example public account creation:

```bash
curl -i -c cookies.txt -H "Content-Type: application/json" \
  -d '{"full_name":"Example User","email":"example@example.com","password":"a-long-demo-password"}' \
  http://localhost:8011/api/v1/auth/signup

curl -b cookies.txt \
  "http://localhost:8011/api/v1/dashboard/summary?state=Karnataka&commodity=Tomato"
```

## Analytics methodology

### Market comparisons

For each market, KAVREN selects its latest available observation for the selected state and commodity. The state benchmark is the arithmetic mean of those latest market-level modal prices. Reporting dates can differ across markets when submissions are delayed; the UI and API expose the observation date so this is inspectable.

### Anomaly detection

The detector processes each market's time series separately. For each observation it builds a trailing window from prior observations only (up to 30, with at least 14 history rows), computes the median and median absolute deviation, and calculates a robust deviation score. Price flags also require a percentage-difference guardrail. Arrival flags compare a positive arrival value to its trailing median. Signals are statistical flags, not evidence of manipulation or causation.

### Forecasting

The forecasting service uses lagged prices and calendar features in a Ridge pipeline. It fits on the early portion of the series and evaluates recursive forecasts from rolling origins in the later portion. Each forecast and the last-observation baseline are scored against the quote exactly the selected number of calendar days later. Dates with no reported target are omitted, and the UI states how many holdout forecasts were evaluated. The final model is fit on the available single-source series for the outlook. The UI shows both estimates and identifies the method with lower holdout MAE. Weather, policy, crop disease, transport and market holidays are outside the model.

## Database and migrations

`market_observations` stores normalized observations with a natural key:

`observation_date + state + district + market + commodity + variety`

Repeat imports update a matching observation instead of creating another copy. `ingestion_runs` records import counts and bounded validation messages. `users` stores normalized email, full name and password hash. `user_sessions` stores a digest of each opaque session token, expiry and revocation timestamp.

Apply migrations:

```bash
alembic upgrade head
```

The current schema revisions are `0001_initial` (market observations and ingestion audit) and `0002_users_and_sessions` (accounts and sessions). Back up production data before applying or rolling back schema changes.

## Tests and quality checks

```bash
python -m pytest -q
python -m compileall -q app tests scripts
```

The automated suite covers normalization, validation, idempotent ingestion, analytics, forecasting evaluation, authenticated API access, signup, duplicate-email rejection, login, logout and session-protected routes.

## Deploy to Render

A `render.yaml` Blueprint is included. It defines the Docker-based web service and asks you to supply `DATABASE_URL` rather than creating an expiring demo database behind your back.

1. Push the project folder to a GitHub repository.
2. Create a persistent managed PostgreSQL database (Render Postgres or another provider such as Supabase). Copy its PostgreSQL connection string; use the provider's recommended connection string for application traffic.
3. In Render, create a **Blueprint** from the repository and select `render.yaml`.
4. When prompted, provide `DATABASE_URL`.
5. Confirm `APP_ENV=production`, `SESSION_COOKIE_SECURE=true` and `SEED_DEMO_DATA=true` in the service environment.
6. Deploy, then verify `/health/ready` and open the service URL. Create an account from the public sign-up screen.

The included Blueprint uses a free web-service plan by default. The database is deliberately external; use a persistent database plan and backups for user accounts you intend to retain. If the service is on a separate origin from the database provider, that does not affect browser cookies; the app and frontend are served from the same web origin.

For manual deployment, the Dockerfile uses `scripts/start.sh`, which applies Alembic migrations before starting Uvicorn. Set `DATABASE_URL` and the same production auth settings in the hosting dashboard.

## Seven-phase engineering map

| Phase | Delivered |
|---|---|
| 1. Product & data research | Karnataka-first scope, source references, data caveats and schema contract. |
| 2. Data engineering | CSV/API adapters, normalization, validation, audit runs, deduplication and migrations. |
| 3. Backend & market intelligence | FastAPI, SQLAlchemy, dashboard metrics, market comparison and historical trends. |
| 4. Anomaly detection | Trailing median/MAD price flags and arrival deviation signals. |
| 5. Forecasting | Ridge model, chronological holdout, metrics and naive baseline comparison. |
| 6. Frontend & workflows | KAVREN light brand system, account flows, responsive dashboard, markets, signals, outlook and data desk. |
| 7. Deployment & operations | PostgreSQL configuration, Docker, Render Blueprint, health checks, CI and test suite. |

## Repository map

```text
kavren/
├── app/
│   ├── api/                 # Auth and versioned HTTP routes
│   ├── core/                # Runtime configuration
│   ├── db/                  # SQLAlchemy engine/session/base
│   ├── models/              # Market, ingestion, user and session models
│   ├── services/
│   │   ├── analytics/       # Summary, comparisons, anomaly + forecast engines
│   │   ├── ingestion/       # Source adapter, normalization + upsert pipeline
│   │   └── security/        # Password hashing and persistent sessions
│   ├── static/              # KAVREN logo, favicon, responsive UI and CSV template
│   └── main.py              # FastAPI factory, routers and health routes
├── alembic/                 # Versioned schema migrations
├── data/                    # Explicitly synthetic market fixture
├── docs/                    # Architecture, data dictionary, model card, security
├── scripts/                 # Startup and demo-data generation
├── tests/                   # Automated tests
├── Dockerfile
├── docker-compose.yml
├── render.yaml
├── requirements.txt
└── README.md
```

## Known product boundaries

- The demo dataset is synthetic; live official source access is not configured by default.
- The initial market coverage is Karnataka, with other states supported when imported data is available.
- All authenticated accounts currently share the same market dataset and ingestion history. Per-organization tenancy, access roles and private datasets are future work.
- Email verification, password reset and transactional email are not included; add a verified mail provider before relying on public self-service account recovery.
- Forecasts are experimental and should not be presented as guaranteed market prices.
