# Engineering decisions

## ADR-001: Use official CSV export as the initial reliable ingestion path

**Decision:** Support CSV ingestion as the primary real-data path and keep Data.gov.in API integration opt-in.

**Reason:** The official OGD catalogue provides the AGMARKNET dataset metadata and CSV access, while the resource API page indicates that an API does not exist for the resource and asks users to request it. Claiming live connectivity by default would be misleading. The adapter therefore requires explicit enablement and no-data failures are surfaced to the operator.

**Trade-off:** CSV imports are operationally less convenient than scheduled API ingestion but are transparent and usable without pretending access exists.

## ADR-002: Synthetic fixture is visibly labelled

**Decision:** Bundle reproducible synthetic records for deterministic demos and tests; label every record with `is_synthetic=true` and `source=synthetic_demo`.

**Reason:** The application should work immediately after extraction, without an account or API key, while avoiding fabricated values being mistaken for official market quotes.

**Trade-off:** UI screenshots and model metrics on demo data demonstrate implementation only, not real-world market performance.

## ADR-003: Use a natural key for idempotent imports

**Decision:** Identify an observation by date, state, district, market, commodity and variety.

**Reason:** The same market row can be re-reported or corrected. The price values are attributes, not identity, so re-importing a corrected source row updates the existing record.

**Trade-off:** If a provider exposes stable row IDs in the future, preserve those as source provenance fields and reassess the key.

## ADR-004: Keep frontend same-origin and build-free

**Decision:** Serve a responsive static JS/CSS dashboard from FastAPI.

**Reason:** The repository can be extracted and deployed without a second build system or a separate frontend hosting service. The backend remains independently documented via OpenAPI.

**Trade-off:** A future React/TypeScript client can replace the static UI without changing API contracts.

## ADR-005: Make the naive forecast baseline visible

**Decision:** Compare the Ridge model against the last-observation naive predictor using a chronological holdout.

**Reason:** An ML model should not be presented as useful simply because it produces a number. Its value must be tested against a simple baseline.

**Trade-off:** The current evaluation is a first portfolio-scale experiment; production release requires rolling-origin backtesting and market-calendar-aware targets.
