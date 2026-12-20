"""Parse common English, Hindi and Hinglish meal descriptions into reviewable rows."""

import re
import unicodedata
from datetime import date, timedelta

from database.planning import on_day

ALIASES = {
    "Egg (boiled)": "egg|eggs|boiled eggs|boiled egg|anda|ande|अंडा|अंडे|उबले अंडे",
    "Roti (cooked)": "rotis|roti|chapati|chapatis|phulka|रोटी|रोटियां|रोटियाँ|चपाती",
    "Masala chai": "chai|tea|milk tea|चाय",
    "White rice (cooked)": "rice|chawal|चावल|भात",
    "Dal (cooked)": "dal|daal|दाल|dal tadka",
    "Rajma (boiled)": "rajma|राजमा",
    "Chole (boiled)": "chana|chole|छोले",
    "Paneer": "paneer|पनीर",
    "Milk (whole)": "milk|doodh|दूध",
    "Curd (whole milk)": "curd|dahi|दही|yogurt",
    "Banana": "bananas|kela|kele|केले|केला",
    "Apple": "apples|seb|सेब",
    "Paratha": "parathe|parathas|पराठा|पराठे",
    "Chicken breast (cooked)": "chicken breast|chicken|चिकन",
    "Rolled oats (raw)": "oats|oatmeal|ओट्स",
    "White bread": "bread|toast|ब्रेड",
    "Chicken biryani": "biryani|बिरयानी",
    "Almonds": "badam|बादाम",
    "Paneer curry": "paneer masala|paneer butter masala",
    "White rice (raw)": "raw rice",
    "Chicken breast (raw)": "raw chicken",
}
NUMBERS = (
    "half aadha आधा",
    "a an one ek एक",
    "two do दो",
    "three teen तीन",
    "four chaar char चार",
    "five paanch पांच पाँच",
    "six chhe छह",
    "seven saat सात",
    "eight aath आठ",
    "nine nau नौ",
    "ten das दस",
)
UNITS = {
    "g": "g gram grams gm gms ग्राम",
    "kg": "kg किलो",
    "piece": "piece pieces slices slice pc pcs",
    "bowl": "bowl bowls katori katoris कटोरी",
    "cup": "cup cups कप",
    "glass": "glass glasses गिलास",
    "plate": "plate plates प्लेट",
    "spoon": "tbsp spoon spoons चम्मच",
}
SIZES = {"bowl": 150, "cup": 150, "glass": 200, "plate": 250, "spoon": 15}
MEALS = [
    ("breakfast|nashta|नाश्ता|नाश्ते", "08:30"),
    ("lunch|dopahar|दोपहर", "13:00"),
    ("snack|snacks|शाम", "16:30"),
    ("dinner|raat|रात", "19:30"),
]


def normalize(s):
    s = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in s.lower())
    return " ".join(re.sub(r"[,!?।;:+]", " ", s).split())


def names_for(foods):
    names = {}
    for f in foods:
        name = f["food_name"]
        for alias in [name, *ALIASES.get(name, "").split("|")]:
            if alias:
                names[normalize(alias)] = name
        if "(raw)" not in name:
            names.setdefault(normalize(name.split(" (")[0]), name)
    return names


def parse(data, foods, portions, entries):
    text = normalize(data["text"][:800])
    text = re.sub(r"\bhalf (?:a|an) ", "half ", text)
    text = re.sub(r"(?<!\d)1/2(?!\d)", "0.5", text)
    if not text:
        raise ValueError("Describe the meal first.")
    day = on_day(data.get("date", date.today().isoformat()))
    time = next((t for pattern, t in MEALS if re.search(pattern, text)), data.get("time", "13:00"))
    repeat = bool(re.search(r"\b(repeat|again|same|copy)\b|दोबारा", text))
    past = bool(re.search(r"yesterday|\bkal\b|कल", text))
    if past or repeat:
        previous = (date.today() - timedelta(days=1)).isoformat()
        if repeat:

            def slot(t):
                return sum(int(t.split(":")[0] or 0) >= h for h in (11, 15, 18))

            rows = [
                dict(name=r["food_name"], grams=r["quantity"], hint="Yesterday")
                for r in entries
                if r["date"] == previous and slot(r["time"]) == slot(time)
            ]
            if not rows:
                raise ValueError("No entries for that meal yesterday.")
            return dict(items=rows, date=day, time=time)
        day = previous
    aliases = names_for(foods)
    by_name = {f["food_name"]: f for f in foods}
    units = {word: k for k, v in UNITS.items() for word in v.split()}
    amounts = {word: (i or 0.5) for i, words in enumerate(NUMBERS) for word in words.split()}

    def options(keys):
        return "|".join(re.escape(k) for k in sorted(keys, key=len, reverse=True))

    pattern = re.compile(
        r"(?<![\w\u0900-\u097f])(?:(\d+(?:\.\d+)?|"
        + options(amounts)
        + r")\s*)?(?:("
        + options(units)
        + r")\s+(?:of )?)?("
        + options(aliases)
        + r")(?![\w\u0900-\u097f])"
    )
    rows = []
    for match in pattern.finditer(text):
        amount, unit, label = match.groups()
        name = aliases[label]
        count = float(amounts.get(amount, amount or 1))
        unit = units.get(unit, "piece")
        key = name + "|" + unit
        scale = {"g": 1, "kg": 1000}.get(unit)
        base = scale or portions.get(key) or SIZES.get(unit) or by_name[name]["serving_g"] or 100
        if not 0.1 <= count * base <= 5000:
            raise ValueError("Check each amount. Use 0.1 to 5000 grams per food.")
        hint = "Entered" if scale else "Your portion" if key in portions else "Estimate"
        rows.append(dict(name=name, count=count, unit=unit, grams=round(count * base, 1), hint=hint))
    if not rows:
        raise ValueError(
            "No saved food matched. Add the food to your library or try “2 rotis and 1 katori dal”."
        )
    if len(rows) > 30:
        raise ValueError("Split this into smaller meals.")
    return dict(date=day, time=time, items=rows)
