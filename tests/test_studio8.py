"""Studio 8 regressions. No external network or model credentials required."""

from datetime import date, timedelta

from database import models, personal, planning
from modules.patterns import describe
from tests.test_studio import client, post, signed_in  # noqa: F401


def test_preview_locks_budget_and_existing_slots(signed_in, user_id):
    today = date.today().isoformat()
    personal.update(user_id, dict(avoid="Chicken,egg", budget=90))
    food = models.get_food(user_id, "Paneer")
    models.add_log_entry(user_id, today, food, 100, "09:30", "manual")
    result = post(signed_in, "adapt", start=today, days=3, budget=305, focus="balanced")
    assert result.status_code == 200
    assert not planning.snapshot(user_id)["plans"]
    days = result.json["days"]
    assert days[0]["occupied"] == ["Breakfast"] and days[0]["spent"] == 44
    selected = []
    for day in days:
        assert sum(x["cost"] for x in day["choices"]) + day["spent"] <= 305.01
        for item in day["choices"]:
            assert "Chicken" not in item["name"] and "Egg" not in item["name"]
            assert item["cost"] <= 90
            selected.append(dict(day=day["day"], meal=item["meal"], ingredients=item["ingredients"]))
    assert len(selected) >= 5
    assert post(signed_in, "schedule", plans=selected, budget=1).status_code == 400
    assert not planning.snapshot(user_id)["plans"]
    assert post(signed_in, "schedule", plans=selected, budget=305).status_code == 200
    assert post(signed_in, "schedule", plans=selected, budget=305).status_code == 400
    assert len(planning.snapshot(user_id)["plans"]) == len(selected)
    assert len(models.load_log(user_id)) == 1


def test_change_entry(signed_in, user_id):
    day = (date.today() - timedelta(days=1)).isoformat()
    models.add_log_entry(user_id, day, models.get_food(user_id, "Roti (cooked)"), 40, "12:00", "manual")
    result = post(signed_in, "revise", text="Change yesterday's lunch to 3 rotis")
    assert result.json["change"]["grams"] == 120
    row = result.json["items"][0]
    assert row["quantity"] == 40
    form = dict(
        id=row["entry_id"], date=day, time=row["time"], food=row["food_name"], grams=120, previous=row
    )
    assert post(signed_in, "log", **form).status_code == 200
    assert post(signed_in, "log", **form).status_code == 400
    assert models.load_log(user_id)[0]["quantity"] == 120


def test_menu(signed_in, user_id):
    personal.update(user_id, dict(avoid="paneer"))
    r = post(signed_in, "menu", text="Paneer curry ₹140\nDal ₹90\nMystery dish")
    assert r.status_code == 200
    assert r.json["lines"][0]["price"] == 140
    assert not r.json["lines"][0]["allowed"]
    assert r.json["missing"] == ["Mystery dish"]
    assert not models.load_log(user_id)


def test_activity_is_atomic(signed_in, user_id, other_user_id):
    day = date.today().isoformat()
    valid = dict(date=day, steps=2300, sleep=7)
    assert post(signed_in, "activity", rows=[valid, dict(date=day, sleep=25)]).status_code == 400
    assert not signed_in.get("/api/activity").json["rows"]
    reply = post(signed_in, "activity", rows=[valid, dict(date=day, minutes=15)])
    assert reply.json["rows"] == [dict(day=day, steps=2300, sleep=7, minutes=15)]
    post(signed_in, "logout")
    post(signed_in, "access", mode="login", username="bob", password="password2")
    assert not signed_in.get("/api/activity").json["rows"]


def test_local_patterns():
    day = date.today()
    rows = [
        dict(
            date=(day - timedelta(days=i)).isoformat(),
            time="08:00" if i % 2 else "19:00",
            source="manual",
            calories=5000 if i == 0 else 2000 + i,
            protein=90,
        )
        for i in range(28)
    ]
    data = describe(rows, day.isoformat())
    assert data["unusual"][0]["day"] == day.isoformat()
    assert sum(r["days"] for r in data["groups"]) == 28 and data["errors"]["days"] == 14
    assert not describe(rows[:13], day.isoformat())["groups"]


def test_diagnostics(signed_in, monkeypatch):
    from ai import coach

    monkeypatch.setattr(coach, "create_llm_client", lambda: (None, "No credentials"))
    result = signed_in.get("/api/health")
    assert result.json["database"] and "api_key" not in result.get_data(as_text=True).lower()
    r = post(signed_in, "probe")
    assert r.status_code == 200 and r.json["reason"] == "No credentials"


def test_recovery_revokes_sessions(signed_in, user_id):
    from studio import app

    second = app.test_client()
    issued = post(signed_in, "settings", action="create_code", current="password1")
    assert issued.status_code == 200
    args = dict(
        mode="recover",
        username="alice",
        code=issued.json["code"],
        password="changed561",
        confirm="changed561",
    )
    assert post(second, "access", **args).status_code == 200
    assert signed_in.get("/api/state").json == {"signed_out": True}
    assert post(second, "access", **args).status_code == 400
    assert (
        post(second, "access", mode="login", username="alice", password="changed561").status_code == 200
    )


def test_encrypted_snapshot(database, user_id):
    import sqlite3

    import pytest
    from cryptography.fernet import Fernet, InvalidToken

    from scripts.protected_backup import decrypt, snapshot

    key = Fernet.generate_key()
    file = snapshot(database / "test.db", database / "out", key)
    assert b"SQLite format" not in file.read_bytes()
    with pytest.raises(InvalidToken):
        decrypt(file, database / "bad.db", Fernet.generate_key())
    restored = decrypt(file, database / "restored.db", key)
    with sqlite3.connect(restored) as conn:
        assert conn.execute("SELECT username FROM users").fetchone()[0] == "alice"


def test_alias_retrieval():
    from ai.search import retrieve

    for question, word in [
        ("why is my food cost missing", "cost"),
        ("mess thali", "thali"),
        ("offline diary", "offline"),
        ("fridge scan", "fridge"),
    ]:
        assert word in retrieve(question)[0][0]["title"].lower()


def test_indian_classifier_rejects_ambiguous_and_damaged_inputs(monkeypatch):
    import numpy as np
    from PIL import Image

    from vision import indian

    weights, bias, report = indian.weights()
    assert weights.shape == (len(indian.LABELS), 768)
    assert bias.shape == (15,)
    assert report["answered"] <= report["test"]
    image = Image.fromarray(np.tile(np.arange(200, dtype=np.uint8), (200, 1)))
    assert indian.classify(Image.new("RGB", (160, 160))) == []
    assert indian.classify(image.resize((40, 40))) == []
    monkeypatch.setattr(indian, "weights", lambda: (np.eye(3), np.zeros(3), report))
    scores = np.array([[2.2, 1.3, 0.2]])
    monkeypatch.setattr(indian, "embed", lambda _: scores)
    assert indian.classify(image)[0]["labels"] == indian.LABELS[:3]
    for ambiguous in ([1.5, 0.3, 0.1], [2.3, 2.1, 0.2], [np.nan, 2.2, 0]):
        scores[0] = ambiguous
        assert indian.classify(image) == []


def test_fridge_only_uses_cloud_with_explicit_provider(signed_in, monkeypatch):
    from concurrent.futures import Future
    from io import BytesIO

    from services import workspace

    seen = []

    def submit(fn, raw, detector, foods, feedback):
        seen.append(detector)
        job = Future()
        job.set_result(dict(engine=detector, regions=[]))
        return job

    monkeypatch.setattr(workspace.pool, "submit", submit)
    monkeypatch.setattr(workspace, "jobs", {})
    for provider in ("local", "unknown", "gemini"):
        request = signed_in.post(
            "/api/plate",
            data=dict(provider=provider, intent="fridge", file=(BytesIO(b"image"), "test.jpg")),
            headers={"X-NutriTrack": "studio"},
        )
        assert request.status_code == 202
        assert signed_in.get("/api/plate/" + request.json["job"]).status_code == 200
    assert seen == ["local", "local", "fridge"]


def test_menu_keeps_decimal_rupee_prices(signed_in):
    result = post(signed_in, "menu", text="Dal₹ 99.50\nRoti Rs.12\nBiryani")
    assert [row["price"] for row in result.json["lines"][:2]] == [99.5, 12]
