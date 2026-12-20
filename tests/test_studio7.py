"""End-to-end checks with a temporary database and local substitutes for online models."""

import sqlite3
import time
from datetime import date, timedelta
from io import BytesIO

import pytest

from database import db, models, personal, planning
from modules.trends import report
from scripts.diary_backup import copy_database, restore
from tests.test_studio import HEADERS, client, post, signed_in  # noqa: F401
from vision import plate


@pytest.mark.parametrize(
    "text,grams",
    [
        ("Aaj maine 2 rotis, ek katori dal aur chai pi", [80, 150, 150]),
        ("मैंने २ रोटी और एक कटोरी दाल खाई", [80, 150]),
        ("Breakfast: 2 boiled eggs and half a banana", [100, 60]),
        ("100g paneer, 0.25 kg chicken biryani", [100, 250]),
    ],
)
def test_language(signed_in, user_id, text, grams):
    result = post(signed_in, "parse", text=text)
    assert result.status_code == 200
    assert [x["grams"] for x in result.json["items"]] == grams
    assert models.load_log(user_id) == []


def payload(client, text="yesterday lunch 2 rotis"):
    ref = client.get("/api/state").json["personal"]["ref"]
    data = post(client, "parse", text=text).json
    return dict(data, ref=ref, token="demo-repeat-test")


def test_memory_and_retry(signed_in, user_id, other_user_id):
    data = payload(signed_in)
    data["items"][0].update(grams=90, remember=True, prediction="naan", feedback=True)
    assert post(signed_in, "commit", **data).status_code == 200
    assert post(signed_in, "commit", **data).json["message"] == "Already logged."
    assert len(models.load_log(user_id)) == 1
    assert post(signed_in, "parse", text="3 roti").json["items"][0]["grams"] == 135
    repeat = post(signed_in, "parse", text="repeat yesterday's lunch").json
    assert repeat["items"][0]["grams"] == 90 and repeat["date"] == date.today().isoformat()
    assert personal.load(user_id)["feedback"][0]["count"] == 1
    assert not personal.load(other_user_id)["feedback"]
    with pytest.raises(ValueError):
        personal.commit(other_user_id, data, False)
    assert not models.load_log(other_user_id)
    assert post(signed_in, "memory", clear=True).status_code == 200
    assert not personal.load(user_id)["portions"] and not personal.load(user_id)["feedback"]


def test_atomic(signed_in, user_id):
    data = payload(signed_in)
    data["items"].append(dict(name="missing", grams=30))
    assert post(signed_in, "commit", **data).status_code == 400
    assert not models.load_log(user_id)
    data["items"].pop()
    assert post(signed_in, "commit", **data).status_code == 200
    assert len(models.load_log(user_id)) == 1
    for text in ["0 roti", "9" * 410 + " roti", "no such food"]:
        assert post(signed_in, "parse", text=text).status_code == 400


def test_preferences_and_lab(signed_in, user_id):
    data = payload(signed_in, "100g paneer")
    post(signed_in, "commit", **data)
    assert (
        post(
            signed_in,
            "memory",
            avoid="egg",
            allergies="milk",
            likes="paneer",
            prices={"Paneer": 40},
            calcium={"Paneer": 210},
        ).status_code
        == 200
    )
    filtered = personal.allowed(models.load_foods(user_id), personal.load(user_id)["settings"])
    assert "Paneer" in filtered[0]["food_name"]
    assert all(
        "milk" not in f["food_name"].lower() and "egg" not in f["food_name"].lower() for f in filtered
    )
    lab = signed_in.get("/api/lab?end=" + data["date"]).json
    assert lab["micros"]["calcium"] == {"count": 1, "mg": 210} and lab["micros"]["iron"]["count"] == 0
    assert lab["cost"] == 40 and "maintenance" not in lab["energy"]


def test_weight_trend():
    end = date(2026, 1, 28)
    entries = []
    days = {}
    for i in range(28):
        d = (end - timedelta(days=i)).isoformat()
        entries.append(dict(date=d, calories=2000 + i, food_name="a", quantity=10, source="manual"))
        days[d] = {"weight": 60 + i * 0.005 + i % 2 * 0.02}
    profile = dict(age=26, goal="maintain")

    def lab():
        return report(entries, {"days": days}, {"settings": {}}, profile, end.isoformat(), {})

    baseline = lab()
    assert baseline["energy"]["maintenance"] == 2014
    assert baseline["energy"]["band"] > 0 and 59 < baseline["energy"]["projected"] < 61
    assert baseline["pairs"] == 28 and baseline["correlation"] > 0.9
    profile["age"] = 17
    assert "maintenance" not in lab()["energy"]
    profile["age"] = 26
    entries[0]["source"] = "demo"
    assert "maintenance" not in lab()["energy"]
    entries[0]["source"] = "manual"
    days[end.isoformat()]["weight"] = 76
    assert "maintenance" not in lab()["energy"]
    entries.clear()
    assert "maintenance" not in lab()["energy"]


def test_plate_private_job(signed_in, other_user_id, monkeypatch):
    from studio import app

    monkeypatch.setattr(plate, "identify", lambda *args: dict(engine="mock", regions=[]))
    key = signed_in.post("/api/plate", data={"file": (BytesIO(b"test"), "dish.jpg")}, headers=HEADERS)
    assert key.status_code == 202
    path = "/api/plate/" + key.json["job"]
    second = app.test_client()
    assert post(second, "access", mode="login", username="bob", password="password2").status_code == 200
    assert second.get(path).status_code == 404
    for _ in range(100):
        result = signed_in.get(path)
        if result.status_code != 202:
            break
        time.sleep(0.01)
    assert result.json["engine"] == "mock"
    assert signed_in.get(path).status_code == 404


def test_backup_and_schema(database, user_id):
    path = database / "test.db"
    copy = copy_database(path, database / "saved.db")
    personal.update(user_id, dict(budget=45))
    previous = restore(copy, path)
    assert previous.is_file()
    assert not personal.load(user_id)["settings"]
    with pytest.raises(ValueError):
        restore(database / "missing.db", path)
    with sqlite3.connect(path) as c:
        c.execute("PRAGMA user_version=1")
    db.initialize_database()
    planning.initialize()
    assert models.get_user(user_id)
    with db.connection() as c:
        assert c.execute("PRAGMA user_version").fetchone()[0] == 2
        c.execute("PRAGMA user_version=99")
    with pytest.raises(RuntimeError):
        db.initialize_database()


def test_reference(signed_in):
    resp = signed_in.get("/api/reference")
    assert resp.headers["Cache-Control"] == "no-store"
    assert "dur=" in resp.headers["Server-Timing"]
    assert "/api/plate/<key>" in {r["path"] for r in resp.json["routes"]}
    assert "/api/" not in signed_in.get("/sw.js").get_data(as_text=True)


def test_cloud_regions_and_feedback(monkeypatch):
    from types import SimpleNamespace

    from PIL import Image

    def generate(**kwargs):
        assert kwargs["model"] == "test-model"
        return SimpleNamespace(
            text='[{"label":"dal","box_2d":[100,200,500,900]}, {"label":"bad","box_2d":[0,300,170,10]}]'
        )

    model = SimpleNamespace(
        model="test-model", _client=SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    )
    monkeypatch.setattr(plate, "create_llm_client", lambda: (model, None))
    file = BytesIO()
    Image.new("RGB", (256, 256), "yellow").save(file, "PNG")
    foods = [{"food_name": "Dal (cooked)"}, {"food_name": "Rajma (boiled)"}]
    corrections = [dict(prediction="dal", selected="Rajma (boiled)", count=2)]
    data = plate.identify(file.getvalue(), True, foods, corrections)
    assert len(data["regions"]) == 1
    row = data["regions"][0]
    assert row["box"] == [20, 10, 70, 40]
    assert row["matches"] == ["Rajma (boiled)", "Dal (cooked)"]
