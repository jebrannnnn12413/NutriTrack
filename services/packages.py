"""Read a package code and prepare a product for manual review."""

import math
import re
from functools import lru_cache

import requests

from vision.food_recognition import decode_photo


def barcode(value):
    code = re.sub(r"[\s-]", "", str(value))
    if not re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", code) or not int(code):
        raise ValueError("Enter the 8, 12, 13 or 14 digits printed under the barcode.")
    checksum = sum(int(n) * (3 if i % 2 else 1) for i, n in enumerate(reversed(code)))
    if checksum % 10:
        raise ValueError("The check digit doesn't match. Check the printed number.")
    return "0" + code if len(code) == 12 else code


def from_photo(raw):
    import zxingcpp

    image = decode_photo(raw)
    results = zxingcpp.read_barcodes(image, formats=zxingcpp.EANUPC)
    codes = {
        barcode(r.text) for r in results if r.format in (zxingcpp.EAN8, zxingcpp.EAN13, zxingcpp.UPCA)
    }
    if len(codes) != 1:
        raise ValueError("Crop the photo to one EAN or UPC-A barcode, or type the digits below.")
    return codes.pop()


def product_details(product):
    name = product.get("product_name_en") or product.get("product_name") or ""
    brand = product.get("brands", "").split(",")[0].strip()
    if brand and brand.casefold() not in name.casefold():
        name = f"{brand} {name}"
    name = re.sub(r"[^\w()/'&., -]|_", "", name).strip()[:60]
    draft = {"food_name": name, "category": "Packaged"}
    units = " ".join(
        str(product.get(k, ""))
        for k in ("quantity", "serving_size", "product_quantity_unit", "serving_quantity_unit")
    )
    if re.search(r"(?<![a-z])(?:ml|cl|dl|l|litres?|liters?|fl oz)\b", units, re.I):
        return draft, "This package may use volume. Only enter values for a known weight in grams."
    nutrients = product.get("nutriments") or {}
    for key, field in {
        "calories": "energy-kcal",
        "carbs": "carbohydrates",
        "protein": "proteins",
        "fat": "fat",
        "fibre": "fiber",
        "sugar": "sugars",
        "sodium": "sodium",
    }.items():
        value = nutrients.get(field + "_100g")
        if isinstance(value, (int, float)) and math.isfinite(value) and value >= 0:
            draft[key] = round(value * (1000 if key == "sodium" else 1), 2)
    return (
        draft,
        "Confirm the package uses per 100 g values. Check every field and choose a dietary category.",
    )


@lru_cache(maxsize=128)
def lookup(code):
    fields = "product_name,product_name_en,brands,nutriments,quantity,serving_size,product_quantity_unit,serving_quantity_unit"
    try:
        response = requests.get(
            f"https://world.openfoodfacts.org/api/v2/product/{barcode(code)}.json",
            params={"fields": fields},
            headers={"User-Agent": "NutriTrackStudio/5.0 (local personal food diary)"},
            timeout=(3, 7),
            allow_redirects=False,
        )
        if response.status_code == 404:
            return {}, "No matching product. Scan its nutrition panel or enter the values."
        response.raise_for_status()
        product = response.json().get("product")
        if not product:
            return {}, "No matching product. Scan its nutrition panel or enter the values."
        return product_details(product)
    except (requests.RequestException, ValueError, TypeError, AttributeError) as exc:
        raise ValueError(
            "Open Food Facts could not be reached. Check the connection or scan the label."
        ) from exc
