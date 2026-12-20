"""Descriptive estimates from logged days. No automatic goal adjustments."""

from collections import defaultdict
from datetime import date, timedelta
from math import sqrt
from statistics import correlation, mean, stdev


def energy(groups, records, end, profile, settings):
    dates = [(end - timedelta(days=i)).isoformat() for i in reversed(range(28))]
    weights = {i: records[d]["weight"] for i, d in enumerate(dates) if records.get(d, {}).get("weight")}
    totals = [sum(e["calories"] for e in groups[d]) for d in dates if d in groups]
    result = dict(
        count=len(totals), weights=len(weights), target=settings.get("target"), goal=profile["goal"]
    )
    if weights:
        result["latest"] = weights[max(weights)]
    if len(totals) < 24 or len(weights) < 8 or min(weights) > 5 or max(weights) < 22:
        return dict(
            result,
            status="For an estimate, log food on 24 of 28 days and record at least eight weights, including the first and last six days.",
        )
    if any(e["source"] == "demo" for d in dates for e in groups.get(d, [])):
        return dict(result, status="Sample meals are excluded from personal maintenance estimates.")
    if not profile.get("age") or profile["age"] < 18:
        return dict(result, status="Complete your adult profile in Settings to enable this estimate.")
    xbar, ybar = mean(weights), mean(weights.values())
    xx = sum((i - xbar) ** 2 for i in weights)
    slope = sum((i - xbar) * (y - ybar) for i, y in weights.items()) / xx
    error = sqrt(
        sum((y - ybar - slope * (i - xbar)) ** 2 for i, y in weights.items()) / (len(weights) - 2) / xx
    )
    actual = round(slope * 7, 2)
    result.update(
        average=round(mean(totals)),
        rate=actual,
        spread=round(2 * error * 7, 2),
        change=round(27 * slope, 2),
    )
    if (
        abs(slope * 7) + 2 * error * 7 > 0.25
        or stdev(totals) > mean(totals) * 0.4
        or not 1200 <= mean(totals) <= 5000
    ):
        return dict(
            result,
            status="Weight or intake is changing too much to infer maintenance from this window.",
        )
    horizon = 34 - xbar
    prediction_error = error * sqrt(xx * (1 + 1 / len(weights)) + horizon**2)
    if max(weights) >= 26 and prediction_error > 0.0001:
        result.update(
            projected=round(ybar + slope * horizon, 2), band=max(0.01, round(2 * prediction_error, 2))
        )
    return dict(
        result,
        maintenance=round(mean(totals)),
        variation=round(stdev(totals)),
        status="Your weight was relatively stable. Logged intake is a rough maintenance proxy. The spread shows day-to-day intake variation, not a prescribed range.",
    )


def report(entries, studio, prefs, profile, ending, prices):
    end = date.fromisoformat(ending)
    groups = defaultdict(list)
    for e in entries:
        if e["date"] <= ending:
            groups[e["date"]].append(e)
    settings = prefs["settings"]
    prices = {**prices, **settings.get("prices", {})}
    weights = studio["days"]
    month = [d for d in groups if d.startswith(ending[:7])]
    rows = [e for d in month for e in groups[d]]
    costs = [prices[e["food_name"]] * e["quantity"] / 100 for e in rows if e["food_name"] in prices]
    totals = {d: sum(e["calories"] for e in groups[d]) for d in month}

    def average(weekend):
        subset = [v for d, v in totals.items() if (date.fromisoformat(d).weekday() >= 5) == weekend]
        return round(mean(subset)) if subset else None

    matched = [(v, weights[d]["weight"]) for d, v in totals.items() if weights.get(d, {}).get("weight")]
    corr = None
    if len(matched) >= 7:
        cal, kg = zip(*matched)
        if len(set(cal)) > 1 and len(set(kg)) > 1:
            corr = round(correlation(cal, kg), 2)
    micros = {}
    for key in ("iron", "calcium"):
        known = [settings.get(key, {}).get(e["food_name"]) for e in rows]
        micros[key] = dict(
            mg=round(sum(n * e["quantity"] / 100 for n, e in zip(known, rows) if n is not None), 1),
            count=sum(n is not None for n in known),
        )
    return dict(
        energy=energy(groups, weights, end, profile, settings),
        days=len(month),
        entries=len(rows),
        weekend=average(True),
        weekday=average(False),
        correlation=corr,
        pairs=len(matched),
        cost=round(sum(costs), 2),
        priced=len(costs),
        micros=micros,
        samples=any(e["source"] == "demo" for e in rows),
    )
