from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, median

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import MarketObservation


def _base_query(state: str, commodity: str):
    return select(MarketObservation).where(
        MarketObservation.state == state,
        MarketObservation.commodity == commodity,
    )


def get_summary(db: Session, state: str, commodity: str) -> dict:
    synthetic_flag = func.min(case((MarketObservation.is_synthetic.is_(True), 1), else_=0)).label("is_synthetic")
    daily = db.execute(
        select(
            MarketObservation.observation_date.label("day"),
            func.avg(MarketObservation.modal_price).label("average_price"),
            func.sum(func.coalesce(MarketObservation.arrival_tonnes, 0)).label("arrivals"),
            func.count(func.distinct(MarketObservation.market)).label("market_count"),
            synthetic_flag,
        )
        .where(MarketObservation.state == state, MarketObservation.commodity == commodity)
        .group_by(MarketObservation.observation_date)
        .order_by(MarketObservation.observation_date.desc())
        .limit(8)
    ).all()
    if not daily:
        return {"state": state, "commodity": commodity, "has_data": False}

    current = daily[0]
    previous = daily[min(7, len(daily) - 1)] if len(daily) > 1 else None
    change = ((current.average_price - previous.average_price) / previous.average_price * 100) if previous and previous.average_price else 0.0
    return {
        "state": state,
        "commodity": commodity,
        "has_data": True,
        "latest_date": current.day.isoformat(),
        "average_modal_price": round(float(current.average_price), 2),
        "price_change_pct": round(float(change), 2),
        "previous_comparison_date": previous.day.isoformat() if previous else None,
        "previous_average_modal_price": round(float(previous.average_price), 2) if previous and previous.average_price else None,
        "total_arrivals_tonnes": round(float(current.arrivals or 0), 2),
        "active_markets": int(current.market_count),
        "is_synthetic": bool(current.is_synthetic),
        "price_unit": "INR per quintal",
        "arrival_unit": "tonnes (source unit must be verified before production use)",
    }


def get_daily_trend(db: Session, state: str, commodity: str, days: int = 90) -> list[dict]:
    synthetic_flag = func.min(case((MarketObservation.is_synthetic.is_(True), 1), else_=0)).label("is_synthetic")
    rows = db.execute(
        select(
            MarketObservation.observation_date.label("day"),
            func.avg(MarketObservation.modal_price).label("average_price"),
            func.sum(func.coalesce(MarketObservation.arrival_tonnes, 0)).label("arrivals"),
            func.count(func.distinct(MarketObservation.market)).label("market_count"),
            synthetic_flag,
        )
        .where(MarketObservation.state == state, MarketObservation.commodity == commodity)
        .group_by(MarketObservation.observation_date)
        .order_by(MarketObservation.observation_date.desc())
        .limit(days)
    ).all()
    result = []
    for row in reversed(rows):
        result.append({
            "date": row.day.isoformat(),
            "average_modal_price": round(float(row.average_price), 2),
            "arrivals_tonnes": round(float(row.arrivals or 0), 2),
            "market_count": int(row.market_count),
            "is_synthetic": bool(row.is_synthetic),
        })
    return result


def get_market_comparison(db: Session, state: str, commodity: str) -> list[dict]:
    latest_dates = (
        select(
            MarketObservation.market.label("market"),
            func.max(MarketObservation.observation_date).label("latest_date"),
        )
        .where(MarketObservation.state == state, MarketObservation.commodity == commodity)
        .group_by(MarketObservation.market)
        .subquery()
    )
    synthetic_flag = func.min(case((MarketObservation.is_synthetic.is_(True), 1), else_=0)).label("is_synthetic")
    rows = db.execute(
        select(
            MarketObservation.market.label("market"),
            MarketObservation.district.label("district"),
            MarketObservation.observation_date.label("day"),
            func.avg(MarketObservation.modal_price).label("modal_price"),
            func.min(MarketObservation.min_price).label("min_price"),
            func.max(MarketObservation.max_price).label("max_price"),
            func.sum(func.coalesce(MarketObservation.arrival_tonnes, 0)).label("arrivals"),
            synthetic_flag,
        )
        .join(
            latest_dates,
            (MarketObservation.market == latest_dates.c.market)
            & (MarketObservation.observation_date == latest_dates.c.latest_date),
        )
        .where(MarketObservation.state == state, MarketObservation.commodity == commodity)
        .group_by(MarketObservation.market, MarketObservation.district, MarketObservation.observation_date)
    ).all()
    if not rows:
        return []
    benchmark = mean(float(row.modal_price) for row in rows)
    response = []
    for row in rows:
        price = float(row.modal_price)
        response.append({
            "market": row.market,
            "district": row.district,
            "date": row.day.isoformat(),
            "modal_price": round(price, 2),
            "min_price": round(float(row.min_price), 2),
            "max_price": round(float(row.max_price), 2),
            "arrival_tonnes": round(float(row.arrivals), 2) if row.arrivals is not None else None,
            "vs_state_average_pct": round((price - benchmark) / benchmark * 100, 2) if benchmark else 0,
            "is_synthetic": bool(row.is_synthetic),
        })
    return sorted(response, key=lambda item: item["modal_price"])


def detect_anomalies(db: Session, state: str, commodity: str, limit: int = 25) -> list[dict]:
    rows = list(db.scalars(
        _base_query(state, commodity).order_by(MarketObservation.market, MarketObservation.observation_date).limit(300000)
    ))
    groups: dict[tuple[str, str], list[MarketObservation]] = defaultdict(list)
    for row in rows:
        groups[(row.market, row.variety)].append(row)

    events: list[dict] = []
    for (market, variety), series in groups.items():
        if len(series) < 18:
            continue
        prices = [r.modal_price for r in series]
        arrivals = [r.arrival_tonnes or 0 for r in series]
        for idx in range(14, len(series)):
            current = series[idx]
            prior_prices = prices[max(0, idx - 30):idx]
            prior_arrivals = [x for x in arrivals[max(0, idx - 30):idx] if x > 0]
            p_med = median(prior_prices)
            p_mad = median([abs(x - p_med) for x in prior_prices])
            p_scale = 1.4826 * p_mad
            p_z = (current.modal_price - p_med) / p_scale if p_scale > 0 else 0.0
            p_pct = ((current.modal_price - p_med) / p_med * 100) if p_med else 0.0

            if abs(p_z) >= 3.2 and abs(p_pct) >= 25:
                events.append({
                    "date": current.observation_date.isoformat(), "market": market,
                    "district": current.district, "commodity": commodity, "variety": variety,
                    "signal_type": "price_spike" if p_pct > 0 else "price_drop",
                    "severity": "high" if abs(p_pct) >= 55 else "medium",
                    "observed_value": round(current.modal_price, 2),
                    "baseline_value": round(p_med, 2),
                    "deviation_pct": round(p_pct, 2),
                    "explanation": f"Modal price is {abs(p_pct):.1f}% {'above' if p_pct > 0 else 'below'} the trailing 30-observation median.",
                    "is_synthetic": current.is_synthetic,
                })

            arrival = current.arrival_tonnes
            if arrival is not None and arrival > 0 and len(prior_arrivals) >= 10:
                a_med = median(prior_arrivals)
                ratio = arrival / a_med if a_med else 1.0
                if ratio >= 2.0 or ratio <= 0.4:
                    pct = (ratio - 1) * 100
                    events.append({
                        "date": current.observation_date.isoformat(), "market": market,
                        "district": current.district, "commodity": commodity, "variety": variety,
                        "signal_type": "arrival_spike" if ratio > 1 else "arrival_drop",
                        "severity": "high" if ratio >= 2.8 or ratio <= 0.25 else "medium",
                        "observed_value": round(arrival, 2),
                        "baseline_value": round(a_med, 2),
                        "deviation_pct": round(pct, 2),
                        "explanation": f"Reported arrivals are {ratio:.2f}× the trailing 30-observation median.",
                        "is_synthetic": current.is_synthetic,
                    })

    events.sort(key=lambda item: (item["date"], abs(item["deviation_pct"])), reverse=True)
    return events[:limit]


def list_observations(db: Session, state: str, commodity: str, market: str | None = None, limit: int = 180) -> list[MarketObservation]:
    query = _base_query(state, commodity)
    if market:
        query = query.where(MarketObservation.market == market)
    return list(db.scalars(query.order_by(MarketObservation.observation_date.desc()).limit(min(max(limit, 1), 1000))))
