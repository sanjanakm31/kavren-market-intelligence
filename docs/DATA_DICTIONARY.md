# Data dictionary

## `market_observations`

| Field | Type | Meaning | Validation / notes |
|---|---|---|---|
| `id` | integer | Surrogate primary key | Database generated. |
| `observation_date` | date | Date represented by the market report | Required; accepts ISO or common day-first date strings during import. |
| `state` | string | State / UT | Required. |
| `district` | string | District | Defaults to `Unknown` if absent. |
| `market` | string | Mandi / wholesale market | Required. |
| `commodity` | string | Commodity | Required. |
| `variety` | string | Variety / grade | Defaults to `Other`. |
| `min_price` | float | Minimum wholesale price | Required, positive, INR per quintal. |
| `max_price` | float | Maximum wholesale price | Required, positive, not below minimum. |
| `modal_price` | float | Modal wholesale price | Required, positive, INR per quintal. |
| `arrival_tonnes` | float / null | Reported arrivals | Optional. The source unit must be verified as tonnes before import. |
| `source` | string | Ingestion source label | e.g. `synthetic_demo`, `manual_csv`, `data_gov_in`. |
| `is_synthetic` | boolean | Whether the record is generated demo data | True only for the bundled demo fixture. |
| `created_at` | timestamp | Row creation timestamp | UTC-capable timestamp. |

Natural key: `(observation_date, state, district, market, commodity, variety)`.

## `ingestion_runs`

| Field | Meaning |
|---|---|
| `id` | Run identifier. |
| `source` | Source type / adapter name. |
| `status` | `running`, `completed`, `completed_with_rejections`, or `failed`. |
| `rows_seen` | Input rows inspected. |
| `rows_inserted` | New observations inserted. |
| `rows_updated` | Existing natural keys updated. |
| `rows_rejected` | Rows rejected by validation. |
| `message` | Bounded validation details / run summary. |
| `started_at`, `finished_at` | Run timestamps. |

## Unit policy

- Prices are treated as INR per quintal, consistent with the AGMARKNET wholesale-price reporting convention.
- Arrivals are kept in a field named `arrival_tonnes` only when the importer/operator has verified tonnes as the source unit. The importer can recognize source headers such as `Arrivals` and `Arrival_Quantity`, but header recognition does not prove the unit. Verify the source metadata before importing or interpreting those records.
- Do not combine values expressed in different units without conversion and provenance.

## Demo fixture

`data/demo_observations.csv` is a deterministic synthetic fixture. It contains fabricated values and illustrative market labels for application testing, including two planted examples used to exercise the anomaly detector. Every demo row is persisted with `is_synthetic=true` and `source=synthetic_demo`. The application banner and source label distinguish these records from imported source data.
