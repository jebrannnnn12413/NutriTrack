"""Rebuild data/usda.csv using the official USDA FoodData Central SR Legacy CSV ZIP.
Run python scripts/build_food_index.py path/to/archive.zip from the project root.
"""

import csv
import sys
from io import TextIOWrapper
from zipfile import ZipFile

FIELDS = {
    "1008": "calories",
    "1003": "protein",
    "1005": "carbs",
    "1004": "fat",
    "1079": "fibre",
    "2000": "sugar",
    "1093": "sodium",
}


def rows(archive, file):
    member = next(n for n in archive.namelist() if n.split("/")[-1] == file)
    with TextIOWrapper(archive.open(member), encoding="utf-8-sig") as stream:
        yield from csv.DictReader(stream)


def build(path):
    with ZipFile(path) as archive:
        foods = {
            r["fdc_id"]: dict(external_id=r["fdc_id"], description=r["description"])
            for r in rows(archive, "food.csv")
            if r["data_type"] == "sr_legacy_food"
        }
        for row in rows(archive, "food_nutrient.csv"):
            key = FIELDS.get(row["nutrient_id"])
            if key and row["fdc_id"] in foods and row["amount"]:
                foods[row["fdc_id"]][key] = float(row["amount"])
    with open("data/usda.csv", "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["external_id", "description", *FIELDS.values()])
        writer.writeheader()
        for food in foods.values():
            if 0 <= food.get("calories", -1) <= 900 and all(
                0 <= food.get(k, -1) <= 100 for k in ("protein", "carbs", "fat")
            ):
                writer.writerow(food)


if __name__ == "__main__":
    build(sys.argv[1])
