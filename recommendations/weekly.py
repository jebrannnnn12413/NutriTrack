"""Compare two seven-day windows, excluding missing days from averages."""

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

from ai import structured

PROMPT = """Write a personal weekly recap based only on the supplied observations. Return JSON
{"summary":"one clear observation","next":"one practical diary or meal planning action"}.
Keep each field under thirty words. No digits, numbers, calorie prescriptions, medical conclusions,
weight advice or judgements. Missing records mean unknown intake. Do not mention unobserved habits."""


def review(entries, studio, profile, end, cloud=False):
    days = [(date.fromisoformat(end) - timedelta(days=i)).isoformat() for i in range(14)]
    logs = defaultdict(list)
    for item in entries:
        if item["date"] in days:
            logs[item["date"]].append(item)
    current = [d for d in days[:7] if d in logs]
    previous = [d for d in days[7:] if d in logs]
    result = dict(
        provider="local",
        can_generate=len(current) >= 3,
        facts=[],
        sample=any(e["source"] == "demo" for rows in logs.values() for e in rows),
    )
    if not current:
        return dict(
            result,
            summary="No meals logged for this week.",
            next="Add a meal to start a weekly review.",
        )
    daily = {d: sum(e["calories"] for e in rows) for d, rows in logs.items()}
    protein = {d: sum(e["protein"] for e in logs[d]) for d in current}
    recorded = len(current)
    target = profile["protein_target"]
    hit = sum(p >= target for p in protein.values())
    facts = result["facts"]
    facts.append(
        f"Meals recorded on {recorded} of 7 days. Average energy was {mean(daily[d] for d in current):,.0f} kcal per logged day."
    )
    if recorded >= 3 and len(previous) >= 3:
        diff = mean(daily[d] for d in current) - mean(daily[d] for d in previous)
        facts.append(
            f"Change in daily average from the previous week ({len(previous)} logged days) was {diff:+,.0f} kcal."
        )
    facts.append(
        f"Average protein was {mean(protein.values()):.1f} g. You reached your {target:g} g target on {hit} of {recorded} logged days."
    )
    water = [studio["days"].get(d, {}).get("water") for d in days[:7]]
    water = [value for value in water if value is not None]
    if water:
        facts.append(
            f"Water averaged {mean(water):,.0f} ml across {len(water)} recorded days. Your goal was met on {sum(x >= studio['water_goal'] for x in water)}."
        )
    slots = defaultdict(set)
    for d in current:
        for row in logs[d]:
            if row["time"]:
                hour = int(row["time"][:2])
                period = (
                    "Breakfast"
                    if hour < 11
                    else "Lunch"
                    if hour < 15
                    else "Snack"
                    if hour < 18
                    else "Dinner"
                )
                slots[period].add(d)
    if slots:
        typical = max(slots, key=lambda k: len(slots[k]))
        facts.append(
            f"{typical} appeared in your diary on {len(slots[typical])} of {recorded} logged days."
        )
    if recorded < 3:
        summary = "This week has too few records for a reliable comparison."
        action = "Try recording one regular meal each day, then check back after a few days."
    elif hit < recorded / 2:
        summary = "Your recorded protein was below your chosen target on most logged days."
        action = (
            "Use the protein option in Meal ideas to compare meals that fit your available ingredients."
        )
    elif len(water) < recorded:
        summary = "You tracked meals more often than water this week."
        action = "Use the water buttons on Overview when you record your next meal."
    elif recorded == 7:
        summary = "You recorded food every day this week."
        action = "Bookmark a meal you often repeat so you can log it in one step next week."
    else:
        summary = "You met your protein target on at least half of your logged days."
        action = "Save a favourite meal as a recipe and schedule it for a busy day."
    result.update(summary=summary, next=action)
    if cloud and recorded >= 3:

        def validate(reply):
            return {
                "summary": structured.sentence(reply["summary"]),
                "next": structured.sentence(reply["next"]),
            }

        structured.generate(result, PROMPT, facts, validate)
    return result
