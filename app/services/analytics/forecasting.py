from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.models import MarketObservation


def _feature_row(values: list[float], observation_date: date) -> list[float]:
    month_angle = 2 * np.pi * (observation_date.month - 1) / 12
    return [
        values[-1], values[-2], values[-3], values[-7], values[-14],
        float(np.mean(values[-7:])), float(np.std(values[-7:])),
        float(np.sin(month_angle)), float(np.cos(month_angle)),
    ]


def _predict_paths(model, histories: list[list[float]], origins: list[date], horizon: int) -> np.ndarray:
    """Use a fixed origin for each path and feed only its own estimates forward."""
    histories = [past[-14:] for past in histories]
    paths = []
    for step in range(1, horizon + 1):
        delta = timedelta(days=step)
        features = [_feature_row(past, origin + delta) for past, origin in zip(histories, origins)]
        estimates = np.maximum(1.0, model.predict(np.asarray(features)))
        paths.append(estimates)
        for past, estimate in zip(histories, estimates):
            past.append(float(estimate))
    return np.stack(paths, axis=1)


def forecast_market_prices(observations: list[MarketObservation], horizon: int = 7) -> dict:
    horizon = min(max(int(horizon), 1), 14)
    sources = {row.is_synthetic for row in observations}
    if len(sources) > 1:
        return {"available": False, "data_mode": "mixed",
                "reason": "This market contains imported and synthetic records. Choose one dataset before evaluating a forecast."}
    data_mode = "synthetic" if True in sources else "imported"
    grouped = defaultdict(list)
    for row in observations:
        grouped[row.observation_date].append(float(row.modal_price))
    dates = sorted(grouped)
    prices = [mean(grouped[day]) for day in dates]
    metadata = {"data_mode": data_mode, "observations_used": len(dates), "horizon_days": horizon}
    if len(dates) < 45:
        return {**metadata, "available": False,
                "reason": f"At least 45 distinct reporting dates are required; this market has {len(dates)}."}

    features = np.asarray([_feature_row(prices[i - 14:i], dates[i]) for i in range(14, len(prices))])
    targets = np.asarray(prices[14:])
    split = max(10, int(len(targets) * 0.8))
    last_training_index = 14 + split - 1
    price_by_date = dict(zip(dates, prices))
    delta = timedelta(days=horizon)
    origins = [
        i for i in range(last_training_index, len(dates))
        if dates[i] + delta in price_by_date
    ]
    if len(origins) < 3:
        return {**metadata, "available": False, "validation_samples": len(origins),
                "reason": f"Only {len(origins)} holdout targets have a reported quote exactly {horizon} calendar days after the origin. At least three are required."}

    model = make_pipeline(StandardScaler(), Ridge(alpha=2.0))
    model.fit(features[:split], targets[:split])
    validation_origins = [dates[i] for i in origins]
    estimates = _predict_paths(model, [prices[i - 13:i + 1] for i in origins], validation_origins, horizon)[:, -1]
    actual = np.asarray([price_by_date[day + delta] for day in validation_origins])
    baseline_predictions = np.asarray([prices[i] for i in origins])
    errors = np.abs(actual - estimates)
    ml_mae = float(np.mean(errors))
    naive_mae = float(np.mean(np.abs(actual - baseline_predictions)))
    wape = float(np.sum(errors) / max(np.sum(np.abs(actual)), 1e-9) * 100)

    model.fit(features, targets)
    outlook = _predict_paths(model, [prices], [dates[-1]], horizon)[0]
    forecast = [
        {"date": (dates[-1] + timedelta(days=step)).isoformat(),
         "predicted_modal_price": round(float(prediction), 2),
         "baseline_modal_price": round(prices[-1], 2)}
        for step, prediction in enumerate(outlook, start=1)
    ]
    return {
        **metadata,
        "available": True,
        "model": "Ridge regression with lagged-price and seasonal features",
        "baseline": "last-observation naive forecast",
        "evaluation": "Fixed training period, rolling origins and recursive calendar-day forecasts",
        "training_samples": split,
        "validation_samples": len(origins),
        "validation_mae": round(ml_mae, 2),
        "naive_baseline_mae": round(naive_mae, 2),
        "wape_pct": round(wape, 2),
        "beats_naive_baseline": ml_mae < naive_mae,
        "preferred_method": "ridge" if ml_mae < naive_mae else "last_observation",
        "last_observation_date": dates[-1].isoformat(),
        "last_observed_modal_price": round(prices[-1], 2),
        "forecast": forecast,
        "caveat": "Experimental estimates. Holdout errors use actual quotes on the exact target date; missing reporting dates are skipped. Weather, arrivals and policy are outside this model.",
    }
