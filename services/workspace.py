"""Routes for quick entry, personalisation and long-running image scans."""

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import monotonic
from uuid import uuid4

from flask import Blueprint, current_app, g, jsonify, request, session

from ai.llm_client import LLMError
from database import models, personal, planning
from modules import trends
from recommendations.meals import GROUPS
from services.quicklog import parse
from vision import plate
from vision.food_recognition import PhotoError

routes = Blueprint("workspace", __name__)
pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="plate")
jobs = {}
guard = Lock()
logger = logging.getLogger("nutritrack")
PRICES = {k: p for group in GROUPS.values() for k, p in group.items()}


@routes.post("/api/memory")
def memory():
    personal.update(g.uid, request.get_json())
    return jsonify(message="Preferences updated.")


@routes.post("/api/parse")
def preview():
    prefs = personal.load(g.uid)
    return jsonify(
        parse(request.get_json(), models.load_foods(g.uid), prefs["portions"], models.load_log(g.uid))
    )


@routes.post("/api/commit")
def meal():
    return jsonify(message=personal.commit(g.uid, request.get_json(), session.get("demo", False)))


@routes.get("/api/lab")
def lab():
    end = planning.on_day(request.args["end"])
    return jsonify(
        trends.report(
            models.load_log(g.uid),
            planning.snapshot(g.uid),
            personal.load(g.uid),
            models.get_profile(g.uid),
            end,
            PRICES,
        )
    )


@routes.post("/api/plate")
def submit():
    raw = request.files["file"].read()
    if not raw or len(raw) > 10485760:
        raise ValueError("Choose an image up to 10 MB.")
    feedback = personal.load(g.uid)["feedback"]
    foods = models.load_foods(g.uid)
    provider = request.form.get("provider")
    detector = provider if provider in ("indian", "gemini") else "local"
    if detector == "gemini" and request.form.get("intent") == "fridge":
        detector = "fridge"
    with guard:
        for key, (_, started, future) in list(jobs.items()):
            if future.done() and monotonic() - started > 300:
                jobs.pop(key)
        if (
            len(jobs) >= 12
            or sum(owner == g.uid and not f.done() for owner, _, f in jobs.values()) >= 2
        ):
            return jsonify(error="The scanner is busy. Try again shortly."), 429
        key = uuid4().hex
        jobs[key] = (g.uid, monotonic(), pool.submit(plate.identify, raw, detector, foods, feedback))
    return jsonify(job=key), 202


@routes.get("/api/plate/<key>")
def result(key):
    with guard:
        if key not in jobs or jobs[key][0] != g.uid:
            return jsonify(error="Scan expired."), 404
        _, started, future = jobs[key]
        if not future.done():
            return jsonify(pending=True), 202
        del jobs[key]
    try:
        output = future.result()
    except (PhotoError, LLMError):
        raise
    except Exception as error:
        logger.warning(json.dumps(dict(event="plate_failed", kind=type(error).__name__)))
        raise ValueError(
            "Recognition unavailable. Check model setup or select foods manually."
        ) from error
    output["seconds"] = round(monotonic() - started, 2)
    logger.info(
        json.dumps(
            dict(
                event="plate_done",
                engine=output["engine"],
                regions=len(output["regions"]),
                seconds=output["seconds"],
            )
        )
    )
    return jsonify(output)


@routes.get("/api/reference")
def reference():
    return jsonify(
        routes=sorted(
            [
                dict(path=rule.rule, methods=sorted(rule.methods - {"OPTIONS", "HEAD"}))
                for rule in current_app.url_map.iter_rules()
                if rule.rule.startswith("/api/")
            ],
            key=lambda r: r["path"],
        )
    )
