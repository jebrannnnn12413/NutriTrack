"""Explore the structure of recorded days without inferring unobserved meals."""

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, median

import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from recommendations.adaptive import slot


def describe(records, end):
    first = (date.fromisoformat(end) - timedelta(days=89)).isoformat()
    grouped = defaultdict(list)
    for row in records:
        if first <= row["date"] <= end:
            grouped[row["date"]].append(row)
    dates = sorted(grouped)
    points = []
    for day in dates:
        items = grouped[day]
        energy = sum(e["calories"] for e in items)
        evening = sum(e["calories"] for e in items if slot(e["time"]) == "Dinner")
        points.append(
            [
                energy,
                sum(e["protein"] for e in items),
                100 * evening / max(1, energy),
                len(set(slot(e["time"]) for e in items)),
            ]
        )
    report = dict(
        days=len(dates),
        groups=[],
        unusual=[],
        demo=any(e["source"] == "demo" for d in dates for e in grouped[d]),
    )
    if len(dates) < 14:
        return report
    series = np.array(points)
    center = median(series[:, 0])
    spread = median(abs(series[:, 0] - center))
    for i, row in enumerate(points):
        if abs(row[0] - center) > max(3 * 1.4826 * spread, 0.30 * center, 1):
            report["unusual"].append(dict(day=dates[i], kcal=round(row[0]), gap=round(row[0] - center)))
    report["median"] = round(center)
    k = min(3 if len(points) >= 28 else 2, len(np.unique(series, axis=0)))
    if k == 1:
        return report
    scaled = StandardScaler().fit_transform(series)
    assignments = KMeans(n_clusters=k, n_init=8, random_state=8).fit_predict(scaled)
    for i in range(k):
        subset = series[assignments == i]
        kcal, protein, late, count = np.mean(subset, axis=0)
        report["groups"].append(
            dict(
                days=len(subset),
                kcal=round(kcal),
                protein=round(protein),
                evening=round(late),
                slots=round(count, 1),
                dates=[day for day, j in zip(dates, assignments) if j == i],
            )
        )
    report["groups"].sort(key=lambda x: x["evening"])
    # Rolling forecasts use only previous days. Compare two transparent baselines.
    errors = []
    for i in range(7, len(points)):
        day = date.fromisoformat(dates[i])
        same = [
            points[j][0] for j in range(i) if date.fromisoformat(dates[j]).weekday() == day.weekday()
        ]
        if len(same) < 2:
            continue
        errors.append(
            (abs(points[i][0] - mean(series[i - 7 : i, 0])), abs(points[i][0] - mean(same[-4:])))
        )
    if errors:
        report["errors"] = {
            "days": len(errors),
            "recent": round(mean(x for x, y in errors)),
            "weekday": round(mean(y for x, y in errors)),
        }
    return report
