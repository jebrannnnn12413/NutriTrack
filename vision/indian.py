"""Optional fifteen-dish linear classifier on frozen Food-101 ViT image embeddings."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parents[1] / "data" / "indian.json"
LABELS = [
    "Biryani",
    "Chole bhature",
    "Dabeli",
    "Dal",
    "Dhokla",
    "Dosa",
    "Jalebi",
    "Kathi roll",
    "Kofta",
    "Naan",
    "Pakora",
    "Paneer",
    "Pani puri",
    "Pav bhaji",
    "Vada pav",
]


def embed(images):
    from vision.scanner import food_model

    processor, model = food_model()
    import torch

    with torch.inference_mode():
        batch = processor(images=images, size={"height": 112, "width": 112}, return_tensors="pt")
        v = model.vit(**batch, interpolate_pos_encoding=True).last_hidden_state[:, 0].cpu().numpy()
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


@lru_cache(maxsize=1)
def weights():
    doc = json.loads(MODEL.read_text())
    if doc["labels"] != LABELS:
        raise ValueError(
            "The Indian model uses a different label order. Update the model and app together."
        )
    return np.asarray(doc["weights"]), np.asarray(doc["bias"]), doc["report"]


def classify(image):
    if not MODEL.exists():
        raise ValueError("Indian dish model missing. Use the local plate scanner instead.")
    if min(image.size) < 80 or np.asarray(image.convert("L")).std() < 8:
        return []
    w, b, report = weights()
    scores = embed([image])[0] @ w.T + b
    if not np.isfinite(scores).all():
        return []
    order = np.argsort(-scores)
    if scores[order[0]] < report["min_score"] or scores[order[0]] - scores[order[1]] < report["margin"]:
        return []
    return [
        dict(
            labels=[LABELS[i] for i in order[:3]],
            box=[0, 0, 100, 100],
            quality="Single dish · restricted to 15 classes",
        )
    ]
