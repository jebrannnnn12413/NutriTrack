"""Read-only USDA SR Legacy catalogue. Every number is per 100 g."""

import csv
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "usda.csv"


def tokens(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]


@lru_cache(maxsize=1)
def catalog():
    records = []
    with DATA.open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            title = row["description"]
            for key in ("calories", "protein", "carbs", "fat", "fibre", "sugar", "sodium"):
                row[key] = float(row[key]) if row[key] else None
            name = "".join(c if c.isalnum() or c in "()-/'&., " else " " for c in title)
            row.update(food_name=" ".join(name.split())[:60], brand="SR Legacy", source="usda")
            records.append((tokens(title), row))
    return records


def search(text, limit=25):
    query = set(tokens(text))
    if not query:
        return []
    results = []
    for words, row in catalog():
        if query.issubset(words):
            # Prefer the named ingredient at the start over long branded recipes.
            rank = (words[0] not in query, len(words), row["description"])
            results.append((rank, row))
    return [r for _, r in sorted(results, key=lambda pair: pair[0])[:limit]]


def ask(question):
    """Remove question words, preserving meaningful qualifiers like cooked and dry."""
    skip = set(
        tokens(
            "how much many the in what is are a an does and of for per from have has contain contains give show me please tell food serving nutritional nutrition facts values amount gram grams g kg kcal calories calorie protein carbohydrates carbs fat macros fibre fiber"
        )
    )
    question = re.sub(r"\b\d+(?:\.\d+)?\s*(kg|g|grams?)\b", " ", question)
    keywords = [w for w in tokens(question) if w not in skip and not w.isdigit()]
    if not keywords or len(keywords) > 9:
        return []
    matches = search(" ".join(keywords), 10)
    direct = [
        row
        for row in matches
        if any(token in keywords for token in tokens(row["description"].split(",")[0]))
    ]
    return (direct or matches)[:3]


def citation(food):
    return dict(
        title=food["description"],
        organization="USDA FoodData Central · SR Legacy",
        url="https://fdc.nal.usda.gov/food-details/" + food["external_id"] + "/nutrients",
    )
