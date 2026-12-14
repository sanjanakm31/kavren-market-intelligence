from collections import defaultdict
from datetime import timedelta
from statistics import mean

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.models import MarketObservation

def _feature_row(values: list[float], observation_date) -> list[float]:
    month_angle = 2 * np.pi * (observation_date.month - 1) / 12
    return [
        values[-1], values[-2], values[-3], values[-7], values[-14],
        float(np.mean(values[-7:])), float(np.std(values[-7:])),
        float(np.sin(month_angle)), float(np.cos(month_angle)),
    ]


def _mae(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.mean(np.abs(actual - predicted)))


def forecast_market_prices(observations: list[MarketObservation], horizon: int = 7) -> dict:
    grouped: dict = defaultdict(list)
    for row in observations:
        grouped[row.observation_date].append(float(row.modal_price))
    dates = sorted(grouped)
    prices = [mean(grouped[day]) for day in dates]
    if len(dates) < 45:
        return {
            "available": False,
            "reason": f"At least 45 distinct reporting dates are required; this market has {len(dates)}.",
            "observations_used": len(dates),
        }

    X, y, baseline = [], [], []
    for idx in range(14, len(prices)):
        X.append(_feature_row(prices[:idx], dates[idx]))
        y.append(prices[idx])
        baseline.append(prices[idx - 1])
    X_arr, y_arr, baseline_arr = np.asarray(X), np.asarray(y), np.asarray(baseline)
    split = max(10, int(len(y_arr) * 0.8))
    if split >= len(y_arr):
        split = len(y_arr) - 1
    model = make_pipeline(StandardScaler(), Ridge(alpha=2.0))
    model.fit(X_arr[:split], y_arr[:split])
    validation_pred = model.predict(X_arr[split:])
    ml_mae = _mae(y_arr[split:], validation_pred)
    naive_mae = _mae(y_arr[split:], baseline_arr[split:])
    wape = float(np.sum(np.abs(y_arr[split:] - validation_pred)) / max(np.sum(np.abs(y_arr[split:])), 1e-9) * 100)

    full_model = make_pipeline(StandardScaler(), Ridge(alpha=2.0))
    full_model.fit(X_arr, y_arr)
    history = prices.copy()
    current_date = dates[-1]
    forecast = []
    horizon = min(max(int(horizon), 1), 14)
    for _ in range(horizon):
        current_date += timedelta(days=1)
        prediction = float(full_model.predict(np.asarray([_feature_row(history, current_date)]))[0])
        prediction = max(1.0, prediction)
        forecast.append({"date": current_date.isoformat(), "predicted_modal_price": round(prediction, 2)})
        history.append(prediction)

    return {
        "available": True,
        "model": "Ridge regression with lagged-price and seasonal features",
        "baseline": "last-observation naive forecast",
        "observations_used": len(dates),
        "training_samples": split,
        "validation_samples": len(y_arr) - split,
        "validation_mae": round(ml_mae, 2),
        "naive_baseline_mae": round(naive_mae, 2),
        "wape_pct": round(wape, 2),
        "beats_naive_baseline": ml_mae < naive_mae,
        "last_observation_date": dates[-1].isoformat(),
        "last_observed_modal_price": round(prices[-1], 2),
        "forecast": forecast,
        "caveat": "Experimental statistical estimate, not a guaranteed market quote. Calendar-day steps are indicative; mandis may not report on every day. No external weather, arrivals or policy variables are included.",
    }
