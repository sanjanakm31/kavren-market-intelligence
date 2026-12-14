"""Generate explicitly synthetic observations for a reproducible local demo."""
from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "demo_observations.csv"

MARKETS = [
    ("Bengaluru", "Bengaluru Urban"),
    ("Mysuru", "Mysuru"),
    ("Hubballi", "Dharwad"),
    ("Kolar", "Kolar"),
    ("Belagavi", "Belagavi"),
    ("Davangere", "Davangere"),
    ("Shivamogga", "Shivamogga"),
    ("Tumakuru", "Tumakuru"),
]
COMMODITIES = {
    "Tomato": (2200, 0.23, 34),
    "Onion": (2600, 0.18, 42),
    "Potato": (1800, 0.12, 55),
    "Turmeric": (9200, 0.10, 18),
    "Maize": (2250, 0.08, 70),
    "Coconut": (3100, 0.07, 26),
}


def generate() -> int:
    random.seed(41026)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    start = date(2025, 1, 1)
    end = date(2026, 12, 11)
    dates = []
    cursor = start
    while cursor <= end:
        if cursor.weekday() < 6:  # a synthetic market calendar; Sunday omitted
            dates.append(cursor)
        cursor += timedelta(days=1)

    rows = []
    for market_index, (market, district) in enumerate(MARKETS):
        for commodity_index, (commodity, (base, volatility, base_arrivals)) in enumerate(COMMODITIES.items()):
            market_factor = 0.90 + market_index * 0.027
            commodity_seed = market_index * 41 + commodity_index * 103
            for index, day in enumerate(dates):
                rng = random.Random(commodity_seed + day.toordinal())
                seasonal = 1 + 0.10 * math.sin((day.timetuple().tm_yday / 365.25) * math.tau + commodity_index)
                trend = 1 + 0.00012 * index
                weekly = 1 + 0.012 * math.sin(index * math.tau / 7)
                noise = rng.gauss(0, volatility * 0.34)
                modal = max(250, base * market_factor * seasonal * trend * weekly * (1 + noise))
                arrivals = max(2, base_arrivals * (0.8 + 0.25 * math.sin(index * math.tau / 29 + market_index)) * (1 + rng.gauss(0, 0.11)))

                # Two planted, documented teaching events to exercise signal detection.
                if market == "Kolar" and commodity == "Tomato" and day == date(2026, 8, 18):
                    modal *= 1.78
                    arrivals *= 0.52
                if market == "Hubballi" and commodity == "Onion" and day == date(2026, 10, 7):
                    modal *= 0.52
                    arrivals *= 1.85

                spread = max(0.025, volatility * (0.36 + rng.random() * 0.12))
                low = max(1, modal * (1 - spread))
                high = modal * (1 + spread)
                rows.append({
                    "date": day.isoformat(),
                    "state": "Karnataka",
                    "district": district,
                    "market": market,
                    "commodity": commodity,
                    "variety": "Common",
                    "min_price": round(low, 2),
                    "max_price": round(high, 2),
                    "modal_price": round(modal, 2),
                    "arrival_tonnes": round(arrivals, 2),
                })

    fields = ["date", "state", "district", "market", "commodity", "variety", "min_price", "max_price", "modal_price", "arrival_tonnes"]
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    print(f"Generated {generate():,} synthetic rows at {OUTPUT}")
