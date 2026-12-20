"""Verify Studio offline without touching the user's diary or contacting external services."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with TemporaryDirectory() as folder:
    os.environ["NUTRITRACK_DB"] = str(Path(folder) / "demo.db")
    from studio import app

    client = app.test_client()
    headers = {"X-NutriTrack": "studio"}
    response = client.post("/api/access", json={"mode": "demo"}, headers=headers)
    assert response.status_code == 200, response.json
    state = client.get("/api/state").json
    print("Sample records", len(state["entries"]))
    assert len(state["studio"]["recipes"]) == 6 and len(state["studio"]["plans"]) == 6
    print("Demo recipes", len(state["studio"]["recipes"]))
    print("USDA catalogue", state["catalog_size"])
    print("Nutrition notes", state["notes"])
    print("Gemini key configured", state["ai"])
    print("USDA online key configured", state["usda"])
    for question in ["protein today", "vegetarian protein sources", "calories in 200 g cooked quinoa"]:
        result = client.post("/api/ask", json={"question": question}, headers=headers)
        assert result.status_code == 200 and result.json["content"], result.json
        print(question, "->", result.json["note"].encode("ascii", "replace").decode())
    assert client.post("/api/logout", json={}, headers=headers).status_code == 200
    print("Studio core passed. Use scripts/check_integrations.py for optional model checks.")
