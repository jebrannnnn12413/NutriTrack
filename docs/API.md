# Studio HTTP API

Run `python studio.py` and use `http://127.0.0.1:8501` from the same device. This API is intended for the Studio UI on a trusted local machine. Sessions use a signed, HTTP-only cookie. Preserve that cookie between requests and send `X-NutriTrack: studio` on every POST. The API rejects cross-site POST requests. JSON is the default. Files use multipart form data. The server limits total requests to 11 MiB and plate images to 10 MiB.

## Try a safe preview

This example uses a disposable demo account. Signing out removes the demo data.

```python
import requests

base = "http://127.0.0.1:8501/api/"
with requests.Session() as app:
    app.headers["X-NutriTrack"] = "studio"
    app.post(base + "access", json={"mode": "demo"}).raise_for_status()
    try:
        state = app.get(base + "state").json()
        draft = app.post(
            base + "parse",
            json={
                "text": "Lunch mein 2 roti aur ek katori dal",
                "date": state["date"],
                "time": "13:00",
            },
        )
        draft.raise_for_status()
        print(draft.json())
        print(app.get(base + "reference").json()["routes"])
    finally:
        app.post(base + "logout")
```

## Write a reviewed meal

`POST /api/parse` matches known food names, aliases and quantities. Check for omitted foods, incorrect preparation, units and grams. Review the returned date and time. The parser never writes a diary record. To confirm, POST the following shape to `/api/commit` with your own date, the authenticated account's `state.personal.ref`, and a new UUID for the submission.

```json
{
  "ref": "replace-with-account-reference",
  "date": "2026-12-01", "time": "13:00",
  "token": "replace-with-unique-uuid",
  "items": [
    {"name":"Roti (cooked)", "grams":80, "count":2, "unit":"piece", "remember":true},
    {"name":"Dal (cooked)", "grams":150}
  ]
}
```

The server accepts 1–30 items, each 0.1–5000 g. It checks ownership, recalculates nutrients and commits all rows in one transaction. Reuse the same token when retrying the same confirmed operation. A repeated token returns “Already logged.” Adding `prediction`, `engine` and `feedback: true` to a reviewed item records the label pair. Omitting the feedback flag leaves no correction record.

## Other endpoints

Use `GET /api/reference` after login for the current machine-readable method and path list. All paths below start with `/api/`.

| Method | Path | Payload or result |
|---|---|---|
| POST | access, logout | Access accepts mode demo, register or login. Login needs username and password. Registration adds display_name and confirm. |
| GET | state | Server day, profile, foods, diary, planning data, personal settings and connection flags. Signed-out clients receive signed_out. |
| POST | memory | Replace custom settings. Merge the previous settings when preserving omitted values. Keys include likes, avoid, allergies, routine, budget, target, prices, iron and calcium. Amounts use INR or mg per 100 g keyed by exact food name. resetPortions removes learned sizes. clear removes preferences, prices, minerals, sizes and photo feedback. |
| GET | lab?end=YYYY-MM-DD | Month to date and a 28-day weight window. Unavailable correlations are null. Check energy.status before displaying optional estimates. |
| POST | plate | Multipart file and provider local or gemini. The cloud choice uploads the image to Google. Returns HTTP 202 and a job identifier. |
| GET | plate/{job} | Poll once per second. HTTP 202 means pending. A successful result includes engine, seconds and regions with box in percent [left, top, width, height], labels and suggested library matches. Reading consumes the result. |
| POST | ask, check | Send question, history, cloud and semantic to ask. Check performs a real Gemini request using the server credential. Examine provider and fallback on each response. |
| POST | food, log, settings, tracker, recipe | Account-specific library, diary, profile, hydration, weight and planning forms. See studio.py and database/planning.py for action-specific fields. |
| POST | photo, barcode, label, usda | Single-food scan, barcode, nutrition text and catalogue tools. |
| POST | meals, week | Ingredient matching and weekly review with optional cloud explanations. |
| GET | insights, forecast, ideas | Diary analysis, calorie forecasting and suggestions. |
| GET / POST | export/{kind}, import/{kind} | Download account CSV or upload a reviewed CSV from Settings. |

JSON errors include an `error` field. Handle 400 for invalid data, 401 for expired sessions, 403 for rejected writes, 404 for unavailable jobs, 413 for large bodies and 429 for a busy scanner. Plate jobs use two threads in one server process. A per-account cap of two active scans and a global cap of twelve jobs limit queued work. A new submission discards old completed jobs. Restarting loses pending jobs.

Studio logs the endpoint, elapsed milliseconds and status. Inspect `Server-Timing` in the browser network panel. Request bodies, raw photos and API credentials are excluded from the timing log.

