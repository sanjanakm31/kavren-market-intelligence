# Model card: short-horizon modal-price experiment

## Purpose

Provide an inspectable forecasting experiment for a selected market and commodity. The model is not intended to make guaranteed market-price claims or automate buying/selling decisions.

## Model

- Estimator: scikit-learn `Ridge` regression inside a `StandardScaler` pipeline.
- Features: previous 1, 2, 3, 7 and 14 observations; trailing mean and standard deviation over 7 observations; month-of-year sine/cosine terms.
- Target: next observed modal price in the input sequence.
- Minimum input: 45 observations.
- Forecast horizon: 1–14 indicative calendar days.

## Evaluation design

Observations are sorted chronologically. Feature rows are constructed using only values before the target observation. The earliest 80% of feature rows are used for fitting and the later 20% are held out. The reported metrics are:

- Mean Absolute Error (MAE) for Ridge on the holdout.
- Weighted Absolute Percentage Error (WAPE) for Ridge on the holdout.
- MAE for a naive baseline that predicts the previous observation's price.
- Boolean comparison indicating whether Ridge has lower holdout MAE than the naive baseline.

The final estimator is then refit over all available feature rows to produce a recursive short-horizon estimate. Holdout metrics describe the earlier training/validation experiment; they are not a guarantee of future performance.

## Intended use

- Portfolio demonstration of time-aware feature engineering, model validation and baseline comparison.
- Exploratory scenario inspection by technical reviewers.

## Out-of-scope use

- Guaranteed future quotes, automated trading or procurement instructions.
- Official government price reporting.
- Causal explanation of commodity-price changes.

## Limitations and risks

- No weather, season-specific crop calendar, arrival flow, MSP/policy, fuel, transport, trade volume or cross-market features.
- Market reporting dates can be irregular. The forecast currently advances calendar dates, even when a market does not report daily.
- Recursive predictions can compound error over the horizon.
- Sparse or inconsistent source histories can make the model unstable.
- A simple model can lose to the naive baseline. The interface exposes this outcome rather than hiding it.
- Imported source units and revisions must be verified.
- Synthetic demo data cannot establish real-world predictive performance.

## Release gate before operational use

1. Collect and version a verified historical source dataset.
2. Define market calendars and handle non-reporting days explicitly.
3. Use rolling-origin backtesting across multiple periods and commodities.
4. Compare seasonal-naive, moving-average and domain baselines.
5. Measure performance per market/commodity and report uncertainty intervals.
6. Add data drift, forecast error and model-version monitoring.
7. Obtain domain review before presenting forecasts to external users.
