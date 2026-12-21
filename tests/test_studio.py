"""Studio route and assistant checks. No keys, downloads or network required."""

from datetime import date
from io import BytesIO

import pytest

from ai.search import note_count, retrieve
from database import models
from vision.scanner import REJECT, reconcile

HEADERS = {"X-NutriTrack": "studio"}


def post(client, path, **data):
    return client.post("/api/" + path, json=data, headers=HEADERS)


@pytest.fixture
def client(database):
    from studio import app

    return app.test_client()


@pytest.fixture
def signed_in(client, user_id):
    assert (
        post(client, "access", mode="login", username="alice", password="password1").status_code == 200
    )
    return client


def ask(client, question, previous=None):
    history = [{"role": "user", "content": previous}] if previous else []
    result = post(client, "ask", question=question, history=history)
    assert result.status_code == 200
    return result.json


def test_public_welcome_assets_do_not_create_an_account(client):
    from html.parser import HTMLParser

    class WelcomeAssets(HTMLParser):
        def __init__(self):
            super().__init__()
            self.urls = []

        def handle_starttag(self, tag, attrs):
            if tag in ("link", "script", "img"):
                target = "href" if tag == "link" else "src"
                url = dict(attrs).get(target)
                if url:
                    self.urls.append(url)

    parser = WelcomeAssets()
    parser.feed(client.get("/").get_data(as_text=True))
    assert any("/welcome.js" in url for url in parser.urls)
    assert any("/welcome.css" in url for url in parser.urls)
    for url in [*parser.urls, "/static/fraunces-italic.woff2", "/static/bowl.webp"]:
        assert url.startswith("/static/")
        with client.get(url) as response:
            assert response.status_code == 200, url
    assert client.get("/api/state").json == {"signed_out": True}
    assert models.count_users() == 0


def test_access_control(client):
    assert client.get("/api/state").json == {"signed_out": True}
    assert client.get("/api/ideas").status_code == 401
    assert client.post("/api/access", json={"mode": "demo"}).status_code == 403
    assert (
        post(
            client,
            "access",
            mode="register",
            username="Leela",
            password="Testing123",
            confirm="Testing123",
            display_name="Leela",
        ).status_code
        == 200
    )
    assert client.get("/api/state").json["entries"] == []


def test_demo(client):
    assert post(client, "access", mode="demo").status_code == 200
    state = client.get("/api/state").json
    assert state["demo"] and state["entries"] and all(e["source"] == "demo" for e in state["entries"])
    answer = ask(client, "How much protein have I had today?")["content"]
    assert "80.5 g" in answer and "sample" in answer
    assert "Today" in ask(client, "What about carbs?", "What did I log today?")["content"]
    assert client.get("/api/forecast").json["status"] != "ok"
    assert client.get("/api/insights?day=" + state["date"] + "&period=7").status_code == 200
    assert post(client, "logout").status_code == 200 and models.count_users() == 0


def test_log_and_chat(signed_in):
    c = signed_in
    day = date.today().isoformat()
    assert "no entries" in ask(c, "What did I eat for lunch today?")["content"]
    entry = dict(food="Paneer", grams="150", date=day, time="12:15")
    assert post(c, "log", **entry).status_code == 200
    assert "444 kcal" in ask(c, "Calories from paneer at lunch today?")["content"]
    assert "no entries" in ask(c, "What did I eat at dinner today?")["content"]
    row = c.get("/api/state").json["entries"][0]
    assert post(c, "log", id=row["entry_id"], **dict(entry, grams=100)).status_code == 200
    assert "296 kcal" in ask(c, "Calories on " + day)["content"]
    assert b"Paneer" in c.get("/api/export/log").data
    assert post(c, "log", id=row["entry_id"], delete=True).status_code == 200
    assert post(c, "log", **dict(entry, grams=-1)).status_code == 400


def test_settings_and_ideas(signed_in):
    c = signed_in
    fields = dict(
        display_name="Alice",
        calorie_goal="2000",
        carbs_goal="250",
        fat_goal="60",
        protein_goal="100",
        diet_type="vegan",
    )
    assert post(c, "settings", **fields).status_code == 200
    assert (
        post(
            c,
            "settings",
            **fields,
            preview=True,
            age="22",
            sex="female",
            height_cm="170",
            weight_kg="65",
            goal="maintain",
            activity_level="moderate",
        ).status_code
        == 200
    )
    result = c.get("/api/ideas?focus=protein").json["singles"]
    assert result and all(x["food_name"] != "Paneer" for x in result)
    assert "chicken" not in ask(c, "What should I eat for dinner?")["content"].lower()


def test_catalogue_import(signed_in):
    c = signed_in
    result = post(c, "usda", query="cooked quinoa").json["items"][0]
    assert result["external_id"] == "168917" and result["calories"] == 120
    record = dict(item=result, name="Quinoa (cooked)", category="Grains", diet="vegan")
    assert post(c, "usda", **record).status_code == 200
    assert post(c, "usda", **record).status_code == 400
    assert "240 kcal" in ask(c, "calories in 200g quinoa?")["content"]


def test_food_questions(signed_in):
    c = signed_in
    r = ask(c, "How many calories in 200g cooked quinoa?")
    assert "240 kcal" in r["content"] and len(r["sources"]) == 1
    assert "Tofu" in ask(c, "protein in 200g tofu")["content"]
    assert "46.5 g" in ask(c, "protein in 150g chicken")["content"]
    assert "raw" in ask(c, "what about 150g?", "protein in 100g raw chicken")["content"]
    assert "Dal" in ask(c, "compare paneer and dal")["content"]
    assert "weight in grams" in ask(c, "calories in 2 eggs")["content"]
    assert "clinician" in ask(c, "What do I eat for kidney disease?")["content"]
    assert "verify that food" not in ask(c, "Is protein important for muscle gain?")["content"]
    assert "reliable match" in ask(c, "what is the capital of Spain?")["content"]


@pytest.mark.parametrize(
    "topic,expected",
    [
        ("vegetarian protein", "Vegetarian"),
        ("good sources of iron", "Iron"),
        ("hostel meal ideas", "hostel"),
        ("what is fibre", "fibre"),
    ],
)
def test_local_search(topic, expected):
    assert note_count() >= 54
    matches, mode = retrieve(topic)
    assert expected in matches[0]["title"] and mode == "Local search"


def test_reject_bad_photo(signed_in):
    result = signed_in.post(
        "/api/photo", data={"file": (BytesIO(b"not a photo"), "meal.jpg")}, headers=HEADERS
    )
    assert result.status_code == 400


def test_agree_and_abstain():
    first = [("pizza", 0.91)]
    assert reconcile(first, [("pizza", 0.29), ("bread", 0.22)])["status"] == "agreement"
    assert not reconcile(first, [(REJECT[0], 0.38)])["choices"]
    assert not reconcile(first, [("rice", 0.25), ("biriyani", 0.249)])["choices"]
    assert not reconcile([("pizza", 0.13)], [])["choices"]
    assert reconcile(first, [("chicken biryani", 0.33), ("rice biryani", 0.32)])["choices"] == [
        "biryani"
    ]
