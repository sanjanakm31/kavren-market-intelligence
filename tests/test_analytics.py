from datetime import date, timedelta

from app.models import MarketObservation
from app.services.analytics.forecasting import forecast_market_prices
from app.services.analytics.market_analytics import detect_anomalies, get_market_comparison, get_summary


def insert_series(db, market="Bengaluru", commodity="Tomato", shock=False):
    start = date(2025, 1, 1)
    for i in range(110):
        day = start + timedelta(days=i)
        if day.weekday() == 6:
            continue
        price = 2000 + i * 1.5 + (i % 6) * 16
        arrival = 35 + (i % 5) * 2
        if shock and i == 100:
            price *= 1.8
            arrival *= 0.4
        db.add(MarketObservation(
            observation_date=day, state="Karnataka", district="Bengaluru Urban", market=market,
            commodity=commodity, variety="Common", min_price=price*.94, max_price=price*1.06,
            modal_price=price, arrival_tonnes=arrival, source="test", is_synthetic=False,
        ))
    db.commit()


def test_summary_and_market_comparison(client):
    _, factory = client
    with factory() as db:
        insert_series(db)
        summary = get_summary(db, "Karnataka", "Tomato")
        rows = get_market_comparison(db, "Karnataka", "Tomato")
        assert summary["has_data"] is True
        assert summary["active_markets"] == 1
        assert rows[0]["market"] == "Bengaluru"


def test_anomaly_detector_flags_injected_price_and_arrival_event(client):
    _, factory = client
    with factory() as db:
        insert_series(db, shock=True)
        signals = detect_anomalies(db, "Karnataka", "Tomato", 20)
        assert any(s["signal_type"] == "price_spike" for s in signals)
        assert any(s["signal_type"] == "arrival_drop" for s in signals)


def test_forecast_reports_holdout_metrics_and_baseline(client):
    _, factory = client
    with factory() as db:
        insert_series(db)
        from sqlalchemy import select
        rows = list(db.scalars(select(MarketObservation).order_by(MarketObservation.observation_date)))
        result = forecast_market_prices(rows, horizon=3)
        assert result["available"] is True
        assert len(result["forecast"]) == 3
        assert "naive_baseline_mae" in result
        assert "beats_naive_baseline" in result


def test_forecast_evaluates_exact_calendar_horizon_and_rejects_mixed_series(client):
    from sqlalchemy import select

    _, factory = client
    with factory() as db:
        insert_series(db)
        rows = list(db.scalars(select(MarketObservation).order_by(MarketObservation.observation_date)))
        three_days = forecast_market_prices(rows, horizon=3)
        seven_days = forecast_market_prices(rows, horizon=7)
        for result in (three_days, seven_days):
            horizon = result["horizon_days"]
            observed = {row.observation_date: row.modal_price for row in rows}
            split = result["training_samples"]
            errors = [
                abs(observed[row.observation_date + timedelta(days=horizon)] - row.modal_price)
                for row in rows[14 + split - 1:]
                if row.observation_date + timedelta(days=horizon) in observed
            ]
            assert result["validation_samples"] == len(errors)
            assert result["naive_baseline_mae"] == round(sum(errors) / len(errors), 2)
        assert three_days["naive_baseline_mae"] != seven_days["naive_baseline_mae"]
        rows[0].is_synthetic = True
        assert forecast_market_prices(rows)["data_mode"] == "mixed"
        assert forecast_market_prices(rows)["available"] is False
