import json
from datetime import date, timedelta
from io import BytesIO

import pytest
import requests
import zxingcpp
from PIL import Image

from ai import structured
from ai.llm_client import LLMError
from database import models, planning
from recommendations import meals
from services import labels, packages
from tests.test_studio import client, post, signed_in  # noqa: F401


def test_photo_and_barcode_check_digits():
    im = Image.fromarray(zxingcpp.create_barcode("4006381333931", zxingcpp.EAN13).to_image(scale=4))
    out = BytesIO()
    im.save(out, format="PNG")
    assert packages.from_photo(out.getvalue()) == "4006381333931"
    assert packages.barcode("036000291452") == "0036000291452"
    assert packages.barcode("96385074") == "96385074"
    for code in ("4006381333930", "123", "00000000", "1234567X"):
        with pytest.raises(ValueError):
            packages.barcode(code)


def test_local_code_and_account_isolation(signed_in, other_user_id, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("unexpected request"))
    code = "4006381333931"
    assert post(signed_in, "barcode", code=code).json == dict(code=code)
    data = dict(
        food_name="Granola",
        category="Packaged",
        diet_type="vegetarian",
        calories=350,
        fat=10,
        carbs=55,
        protein=10,
        barcode=code,
    )
    assert post(signed_in, "food", **data).status_code == 200
    assert post(signed_in, "barcode", code=code, online=True).json["saved"]["food_name"] == "Granola"
    assert post(signed_in, "food", **dict(data, food_name="Another")).status_code == 400
    post(signed_in, "logout")
    post(signed_in, "access", mode="login", username="bob", password="password2")
    assert post(signed_in, "barcode", code=code).json == dict(code=code)


def test_lookup_is_an_unsaved_draft(signed_in, monkeypatch):
    packages.lookup.cache_clear()

    class Response:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "product": {
                    "product_name": "Example",
                    "nutriments": {"sodium_100g": 0.8, "energy-kcal_100g": 187},
                }
            }

    def get(url, **kwargs):
        assert "4006381333931" in url and kwargs["timeout"] and not kwargs["allow_redirects"]
        return Response()

    monkeypatch.setattr(requests, "get", get)
    data = post(signed_in, "barcode", code="4006381333931", online=True).json
    assert data["draft"] == dict(food_name="Example", category="Packaged", sodium=800, calories=187)
    assert not any(f["food_name"] == "Example" for f in signed_in.get("/api/state").json["foods"])
    packages.lookup.cache_clear()


def test_volume_and_online_outage(monkeypatch):
    draft, _ = packages.product_details(dict(quantity="500ml", nutriments={"fat_100g": 5}))
    assert "fat" not in draft

    def offline(*a, **k):
        raise requests.Timeout()

    monkeypatch.setattr(requests, "get", offline)
    with pytest.raises(ValueError, match="Open Food Facts"):
        packages.lookup("96385074")


def test_ocr_serving_and_units():
    text = "Energy 420 kJ / 100 kcal\nProtein12 g\nSaturated fat 1 g\nTotal fat 2 g 3%\nSodium 0,12 g\nAdded sugars 9 g"
    assert labels.parse(text, 50) == dict(calories=200, protein=24, fat=4, sodium=240, serving_g=50)
    assert labels.parse("Protein 12 g 6 g 9%\nDietary fiber 8 4", 50, 1) == dict(
        protein=12, fibre=8, serving_g=50
    )
    assert labels.parse("Energy 2180 kJ\nFat <0.5 g\nSodium (mg) 50", 100) == dict(sodium=50)


@pytest.mark.parametrize(
    "text,weight",
    [
        ("not a label", 100),
        ("Protein 15 g", 0),
        ("Per 100 ml\nEnergy 80 kcal\nProtein 5 g", 100),
        ("Protein 20 g", float("nan")),
    ],
)
def test_ocr_invalid(text, weight):
    with pytest.raises(ValueError):
        labels.parse(text, weight)


def test_pantry_goals_and_cost(signed_in):
    prices = {"Paneer": 44, "White rice (cooked)": 5}
    data = dict(prices=prices, target=500, budget=65)
    result = post(signed_in, "meals", **data).json
    assert result["provider"] == "local"
    for meal in result["meals"]:
        assert 400 <= meal["calories"] <= 600
        assert (
            meal["cost"]
            == round(sum(x["grams"] * prices[x["name"]] / 100 for x in meal["ingredients"]), 2)
            <= 65
        )
    assert post(signed_in, "meals", **dict(data, budget=1)).status_code == 400
    assert post(signed_in, "meals", **dict(data, prices={"Paneer": 2, "Ghost": 0})).status_code == 400


def test_diet_filter(user_id):
    foods = models.load_foods(user_id)
    assert not any(row["name"] == "Paneer" for row in meals.pantry(foods, "vegan"))
    with pytest.raises(ValueError):
        meals.build(
            foods,
            dict(diet_type="vegan"),
            dict(prices={"Paneer": 44, "Banana": 8}, target=350, budget=70),
        )


def fake_model(monkeypatch, answer):
    calls = []

    class Model:
        model = "test-model"

        def generate(self, instruction, prompt):
            calls.append(json.loads(prompt))
            if isinstance(answer, Exception):
                raise answer
            return json.dumps(answer)

    monkeypatch.setattr(structured, "create_llm_client", lambda: (Model(), ""))
    return calls


def test_gemini_recipe_respects_amounts(monkeypatch, signed_in):
    calls = fake_model(
        monkeypatch, dict(index=0, name="Paneer bowl", method="Serve the paneer over the rice.", cost=0)
    )
    data = dict(target=500, budget=80, prices={"Paneer": 44, "White rice (cooked)": 5})
    local = post(signed_in, "meals", **data).json
    assert not calls
    result = post(signed_in, "meals", **data, gemini=True).json
    assert result["provider"] == "gemini" and result["meals"][0]["name"] == "Paneer bowl"
    assert result["meals"][0]["cost"] == local["meals"][0]["cost"] > 0


@pytest.mark.parametrize(
    "reply",
    [
        dict(index=-1),
        dict(index=999),
        dict(index=0, name="1000 kcal", method="Wrong"),
        LLMError("quota", "Quota reached"),
    ],
)
def test_gemini_bad_result_keeps_local(signed_in, monkeypatch, reply):
    fake_model(monkeypatch, reply)
    result = post(
        signed_in,
        "meals",
        target=500,
        budget=80,
        prices={"Paneer": 44, "White rice (cooked)": 5},
        gemini=True,
    ).json
    assert result["provider"] == "local" and result["meals"] and result["fallback"]


def test_week_bounds_and_minimal_cloud_context(monkeypatch, signed_in, user_id):
    calls = fake_model(
        monkeypatch, dict(summary="Your meal records vary.", next="Save a regular breakfast.")
    )
    end = date.today()
    assert post(signed_in, "week", end=end.isoformat(), gemini=True).json["facts"] == []
    for i in (0, 1, 6, 7, 8, 13, 14):
        d = (end - timedelta(days=i)).isoformat()
        models.add_log_entry(
            user_id, d, models.get_food(user_id, "Paneer"), 100 if i < 7 else 50, "12:00"
        )
    planning.track(user_id, dict(date=end.isoformat(), water=700, weight=65.55))
    local = post(signed_in, "week", end=end.isoformat()).json
    assert not calls and "3 of 7" in local["facts"][0] and "+148 kcal" in local["facts"][1]
    result = post(signed_in, "week", end=end.isoformat(), gemini=True).json
    assert result["provider"] == "gemini" and result["facts"] == local["facts"] == calls[0]
    for private in ("Paneer", "65.55", "Alice"):
        assert private not in str(calls)
    assert post(signed_in, "week", end=(end + timedelta(days=1)).isoformat()).status_code == 400


def test_new_routes_are_private(client):
    for name in ("label", "barcode", "meals", "week"):
        assert post(client, name).status_code == 401


def test_recipe_notes_upgrade_and_repeat_startup(database, user_id):
    from database import db

    with db.connection() as c:
        c.execute("ALTER TABLE recipes DROP COLUMN method")
        c.execute(
            "INSERT INTO recipes(uid,name,ingredients) VALUES(?,?,?)", (user_id, "Old dish", "[]")
        )
    planning.initialize()
    planning.initialize()
    recipe = planning.snapshot(user_id)["recipes"][0]
    assert recipe["name"] == "Old dish" and recipe["method"] == ""
    planning.make_recipe(
        user_id,
        dict(
            name=recipe["name"],
            id=recipe["id"],
            items=[dict(food="Paneer", grams=85)],
            method="Slice the paneer.",
        ),
    )
    assert planning.snapshot(user_id)["recipes"][0]["method"] == "Slice the paneer."


def test_new_account_and_demo_routes(client):
    post(
        client,
        "access",
        mode="register",
        username="nora",
        confirm="password1",
        password="password1",
        display_name="Nora",
    )
    assert client.get("/api/state").json["entries"] == []
    assert client.get("/api/ideas").status_code == 200
    assert client.get("/api/forecast").json["status"] == "insufficient_data"
    post(client, "settings", action="demo")
    assert client.get("/api/forecast?demo=yes").json["status"] == "ok"
    assert client.get("/api/ideas").status_code == 200
    assert post(client, "logout").status_code == 200
    assert client.get("/api/state").json["signed_out"]


def test_import_requires_review(signed_in, user_id):
    item = post(signed_in, "usda", query="quinoa cooked").json["items"][0]
    assert models.get_food(user_id, "Quinoa sample") is None
    response = post(signed_in, "usda", item=item, name="Quinoa sample", category="Grains", diet="vegan")
    assert response.status_code == 200
    assert models.get_food(user_id, "Quinoa sample")["source"] == "usda"


def test_forecast_recomputes_after_date_edit(signed_in, user_id):
    for i in range(28):
        models.add_log_entry(
            user_id,
            (date.today() - timedelta(days=i)).isoformat(),
            models.get_food(user_id, "Paneer"),
            100 + i,
            "13:00",
        )
    assert signed_in.get("/api/forecast").json["status"] == "ok"
    row = models.load_log(user_id)[0]
    post(
        signed_in,
        "log",
        id=row["entry_id"],
        date=date.today().isoformat(),
        time="13:00",
        grams=100,
        food="Paneer",
    )
    assert signed_in.get("/api/forecast").json["status"] == "insufficient_data"
