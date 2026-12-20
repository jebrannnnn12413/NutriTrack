"""Extract one column of an English nutrition panel. Unknown amounts stay blank."""

import re

NAMES = {
    "calories": r"energy|calories|kcal",
    "carbs": r"(?:total )?carb(?:ohydrate)?s?",
    "fat": r"(?:total )?fat(?:s)?",
    "protein": r"proteins?",
    "fibre": r"(?:dietary )?fib(?:re|er)",
    "sugar": r"(?:total )?sugars?",
    "sodium": r"sodium",
}
AMOUNT = re.compile(r"(?<![\d.])(\d+(?:[.,]\d+)?)\s*(kcal|kj|mg|g|%|cal)?", re.I)


def read_line(line, key, column):
    matches = [m for m in AMOUNT.finditer(line) if m[2] != "%"]
    if key == "calories":
        kcal = [m for m in matches if m[2] in ("kcal", "cal")]
        if kcal:
            matches = kcal
        elif "kj" in line:
            return None
    if len(matches) <= column:
        return None
    m = matches[column]
    if line[: m.start()].rstrip().endswith(("<", ">", "-")):
        return None
    value = float(m[1].replace(",", "."))
    unit = m[2] or ("mg" if re.search(r"\bmg\b", line) else "")
    if key == "sodium":
        return round(
            value * 1000 if unit == "g" or (not unit and re.search(r"\bg\b", line)) else value, 2
        )
    if key != "calories" and unit == "mg":
        value /= 1000
    return value


def parse(text, grams, column=0):
    if not isinstance(text, str) or len(text) > 12000 or column not in (0, 1, 2):
        raise ValueError("Choose a single nutrition panel and a valid column.")
    weight = float(grams)
    if not 0.1 <= weight <= 5000:
        raise ValueError("Enter the grams for the selected column.")
    if re.search(r"(?:\bper|/)\s*\d+\s*ml\b", text, re.I):
        raise ValueError("This appears to use millilitres. Use a panel with a known weight in grams.")
    draft = {}
    for line in text.lower().splitlines():
        line = " ".join(line.strip(" |•:-").split())
        line = re.sub(r"(?<=[a-z])(?=\d)", " ", line)
        for key, pattern in NAMES.items():
            if key in draft or not re.match(r"(?:" + pattern + r")\b", line):
                continue
            value = read_line(line, key, column)
            if value is None:
                continue
            normalized = round(value * 100 / weight, 2)
            limit = {"calories": 900, "sodium": 100000}.get(key, 100)
            if normalized <= limit:
                draft[key] = normalized
    if not draft:
        raise ValueError("No readable amounts in this column. Check the text or enter values manually.")
    if weight != 100:
        draft["serving_g"] = weight
    return draft
