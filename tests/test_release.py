"""Regression tests for the catalogue, forecasting and image recognition."""

from datetime import date
from io import BytesIO

import pytest
import requests
from PIL import Image

from ai.llm_client import translate_error
from database import models
from ml.calorie_prediction import run_pipeline
from services import nutrition_api as usda
from tests.test_chatbot import FakeLLM, ask
from tests.test_ml import synthetic_log
from vision import food_recognition as vision


def item():
    nutrients = [
        (1008, "KCAL", 125),
        (1003, "G", 10),
        (1004, "G", 5),
        (1005, "G", 10),
        (1093, "MG", 21),
        (1079, "G", 2),
    ]
    return {
        "description": "Example dish",
        "fdcId": 42,
        "foodNutrients": [{"nutrientId": n, "unitName": u, "value": v} for n, u, v in nutrients],
    }


def test_usda_to_log_and_account_isolation(user_id, other_user_id, monkeypatch):
    def request(url, params, headers, timeout, allow_redirects):
        assert headers["X-Api-Key"] == "test" and params["query"] == "dish"
        assert not allow_redirects and timeout

        class Response:
            status_code = 200

            def json(self):
                return {"foods": [item(), {}, None]}

        return Response()

    monkeypatch.setattr(requests, "get", request)
    (result,) = usda.search_foods(" dish ", "test")
    assert result["sugar"] is None and result["sodium"] == 21
    food, errors = usda.prepare_import(
        result, "Example dish", "Lunch", "vegan", models.load_foods(user_id)
    )
    assert not errors and models.add_food(user_id, food)[0]
    saved = models.get_food(user_id, "Example dish")
    assert saved["external_id"] == "42" and saved["source"] == "usda"
    assert models.get_food(other_user_id, "Example dish") is None
    assert usda.prepare_import(result, "Another name", "Lunch", "vegan", [saved])[1]
    assert models.add_log_entry(user_id, "2026-12-01", saved, 150)[0]
    (row,) = models.load_log(user_id)
    assert row["calories"] == 187.5 and row["protein"] == 15 and row["fibre"] == 3


@pytest.mark.parametrize("code", [401, 403, 429, 500, 200])
def test_usda_errors(monkeypatch, code):
    class Response:
        status_code = code

        def json(self):
            return {"foods": "bad"}

    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: Response())
    with pytest.raises(usda.SearchError) as error:
        usda.search_foods("chickpea", "hidden-token")
    assert "hidden-token" not in str(error.value)


def test_failure_does_not_expose_secrets(monkeypatch):
    def offline(*args, **kwargs):
        raise requests.Timeout("private-token")

    monkeypatch.setattr(requests, "get", offline)
    for key in ("", "private-token"):
        with pytest.raises(usda.SearchError) as error:
            usda.search_foods("chickpea", key)
        assert "private-token" not in str(error.value)
    assert "private-token" not in translate_error(ValueError("private-token")).message


def test_usda_units_and_missing_values():
    food = item()
    food["foodNutrients"][0]["unitName"] = "kJ"
    assert usda.normalize_food(food) is None
    food["foodNutrients"].append({"nutrientId": 2047, "unitName": "kcal", "value": 124})
    assert usda.normalize_food(food)["calories"] == 124
    food["foodNutrients"][2]["value"] = float("nan")
    assert usda.normalize_food(food) is None


def test_photo_decoding_and_limits(monkeypatch):
    buf = BytesIO()
    Image.new("L", (12, 12)).save(buf, format="PNG")
    assert vision.decode_photo(buf.getvalue()).mode == "RGB"
    monkeypatch.setattr(vision, "MAX_PIXELS", 100)
    for data in (b"", b"not a photo", buf.getvalue()):
        with pytest.raises(vision.PhotoError):
            vision.decode_photo(data)


def test_confidence_and_matches():
    assert vision.needs_review([("pizza", 0.31)])
    assert vision.needs_review([("pizza", 0.51), ("pie", 0.43)])
    assert not vision.needs_review([("pizza", 0.91)])
    assert vision.related_foods("rice", ["Rice (cooked)", "Licorice"]) == ["Rice (cooked)"]
    assert not vision.related_foods("pizza", ["White bread"])


def test_explicit_yesterday_and_user_supplied_number():
    response = ask("Was I missing 99 g of protein yesterday?", FakeLLM("You needed 99 g yesterday."))
    assert response["facts"]["comparison_label"] == "yesterday"
    assert "82.1" in response["text"] and "99 g" not in response["text"]
    assert not response["used_llm"]


def test_numbers_shown_by_python_with_qualitative_explanation():
    answer = ask(
        "How much protein did I eat yesterday?", FakeLLM("Your recorded protein was below your target.")
    )
    assert answer["used_llm"] and "17.9 g" in answer["text"] and "Explanation" in answer["text"]


def test_future_meals_excluded():
    df = synthetic_log(days=35, start=date(2026, 10, 1))
    result = run_pipeline(df, as_of=date(2026, 10, 25))
    assert result["status"] == "insufficient_data" and result["info"]["real_days"] == 25
