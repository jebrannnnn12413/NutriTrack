"""Exercise Studio's real chat routes using a stand-in for the Google SDK."""

import pytest

from ai import coach
from tests.test_llm_client import ApiError, FakeModels, Response, make_client
from tests.test_studio import post


@pytest.fixture
def chat(database, monkeypatch):
    import studio

    client = studio.app.test_client()
    assert post(client, "access", mode="demo").status_code == 200
    models = FakeModels(Response("Pair dal with rice and a side of curd."))
    llm = make_client(models)
    monkeypatch.setattr(studio, "create_llm_client", lambda: (llm, ""))
    monkeypatch.setattr(coach, "create_llm_client", lambda: (llm, ""))
    return client, models


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Compare paneer and dal", "Paneer"),
        ("Calories in 200g cooked quinoa?", "240 kcal"),
        ("How much protein have I had today?", "80.5 g"),
        ("What should I eat for dinner?", "options"),
        ("How much protein should I eat?", "daily targets"),
        ("Which foods are rich in iron?", "NIH Office"),
        ("calories in 175g mysterything?", "No verified local match"),
    ],
)
def test_one_gemini_route(chat, question, expected):
    client, models = chat
    answer = post(client, "ask", cloud=True, question=question).json
    assert len(models.calls) == 1
    assert expected in models.calls[0]["contents"]
    assert answer["provider"] == "gemini" and answer["model"] == "test-model"
    assert models.response.text == answer["content"] and not answer["fallback"]
    assert not answer["cited"]


def test_connection_test_is_separate(chat):
    client, models = chat
    assert post(client, "check").json["model"] == "test-model"
    for cloud in (False, "false", None):
        result = post(client, "ask", question="Which foods are rich in iron?", cloud=cloud).json
        assert result["provider"] == "local" and "Lentils" in result["content"]
    assert len(models.calls) == 1


def test_diary_citations_and_history(chat):
    client, models = chat
    models.response = Response("Try dal [s1]. You logged 80.5 g of protein. [S98]")
    r = post(
        client,
        "ask",
        cloud=True,
        question="How can I increase my protein today?",
        history=[{"role": "user", "content": "I prefer dal"}],
    ).json
    assert "I prefer dal" in models.calls[0]["contents"]
    assert r["provider"] == "gemini" and r["cited"] and r["sources"][0]["label"] == "S1"
    assert "80.5 g" in r["facts"] and "S98" not in r["content"]


def test_retry_and_fallback(chat):
    client, models = chat
    models.response = Response("You ate 9100 kcal.")
    result = post(client, "ask", question="How much did I eat today?", cloud=True).json
    assert result["provider"] == "local" and "unsupported" in result["fallback"]
    assert "9100" not in result["content"] and len(models.calls) == 2


def test_retry_recovers(chat):
    client, models = chat
    responses = iter(["You ate 9100 kcal.", "Your lunch contributed most of your energy."])
    models.generate_content = lambda **kwargs: Response(next(responses))
    result = post(client, "ask", question="How much did I eat today?", cloud=True).json
    assert result["provider"] == "gemini" and "lunch" in result["content"]


def test_quota_error(chat):
    client, models = chat
    models.error = ApiError("over quota, private error details", 429)
    r = post(client, "ask", question="Compare paneer and dal", cloud=True).json
    assert r["provider"] == "local" and "quota" in r["fallback"]
    assert "private" not in str(r) and len(models.calls) == 1


def test_no_key(chat, monkeypatch):
    client, models = chat
    monkeypatch.setattr(coach, "create_llm_client", lambda: (None, "Missing key"))
    r = post(client, "ask", question="protein in paneer", cloud=True).json
    assert r["provider"] == "local" and r["fallback"] == "Missing key" and not models.calls


def test_medical_stays_local(chat):
    client, models = chat
    r = post(client, "ask", question="A diet for my kidney disease", cloud=True).json
    assert not models.calls and "Safety" in r["note"] and r["provider"] == "local"


def test_quantity_units_cannot_change():
    assert not coach.check_text("You had 80.5 kcal", "Protein 80.5 g", [])[0]
    assert coach.check_text("You had 80.5 grams", "Protein 80.5 g", [])[0]
    assert coach.check_text("Discuss vitamin B12.", "", [])[0]


def test_meal_ideas_use_preferences(chat):
    client, models = chat
    result = post(client, "ask", cloud=True, question="Give me a vegan dinner idea").json
    assert result["provider"] == "gemini"
    assert "Preference · vegan" in models.calls[0]["contents"]
    assert "Remaining today" in result["facts"]
