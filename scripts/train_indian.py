"""Fit a small classification head. Use separate train and test image folders or parquet shards."""

import argparse
import json
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vision import indian


def subset(paths, n):
    if Path(paths[0]).is_dir():
        folder = Path(paths[0])
        files = [sorted((folder / str(j)).glob("*.jpg"))[:n] for j in range(15)]
        print("Used per class", list(map(len, files)), flush=True)
        if min(map(len, files)) < n:
            raise ValueError("Each dish needs more examples")
        return [f.read_bytes() for group in files for f in group], np.repeat(
            np.arange(15), list(map(len, files))
        )
    import pyarrow.parquet as pq

    groups = [[] for _ in indian.LABELS]
    for path in paths:
        t = pq.read_table(path)
        for idx, j in enumerate(t["label"].to_pylist()):
            if len(groups[j]) < n:
                groups[j].append(t["image"][idx].as_py()["bytes"])
        print("Per-class counts", [len(g) for g in groups], flush=True)
    if min(map(len, groups)) < n:
        raise ValueError("Missing labels. Include both shards.")
    return [raw for g in groups for raw in g], np.repeat(np.arange(len(groups)), n)


def run(files, n):
    photos, y = subset(files, n)
    vectors = []
    for start in range(0, len(y), 8):
        if start % 40 == 0:
            print("Encoded", start, "/", len(y), flush=True)
        batch = [
            ImageOps.exif_transpose(Image.open(BytesIO(raw))).convert("RGB")
            for raw in photos[start : start + 8]
        ]
        vectors.append(indian.embed(batch))
    return np.vstack(vectors), y, photos


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", nargs="+", required=True)
    parser.add_argument("--test", nargs="+", required=True)
    parser.add_argument("--size", type=int, default=16)
    parser.add_argument("--eval-size", type=int, default=7)
    args = parser.parse_args()
    import torch

    torch.set_num_threads(1)
    if min(args.size, args.eval_size) < 1:
        parser.error("Use at least one example per class in each split.")
    x, y, raw = run(args.train, args.size)
    t, u, examples = run(args.test, args.eval_size)
    if set(raw).intersection(examples):
        raise ValueError("A test photo also appears in training. Check the splits.")
    model = LogisticRegression(C=12, max_iter=400).fit(x, y)
    scores = model.decision_function(t)
    ranked = np.argsort(-scores, axis=1)
    predictions = ranked[:, 0]
    top1 = predictions == u
    top3 = (ranked[:, :3] == u[:, None]).any(axis=1)
    top = -np.sort(-scores, axis=1)
    gate = (top[:, 0] >= 1.8) & (top[:, 0] - top[:, 1] >= 0.55)
    metrics = dict(
        train=len(y),
        test=len(u),
        correct=int(sum(top1)),
        top3=int(sum(top3)),
        answered=int(sum(gate)),
        accepted_correct=int(sum(top1 & gate)),
        min_score=1.8,
        margin=0.55,
    )
    doc = dict(
        report=metrics,
        weights=model.coef_.round(7).tolist(),
        bias=model.intercept_.round(7).tolist(),
        labels=indian.LABELS,
    )
    indian.MODEL.write_text(json.dumps(doc, separators=(",", ":")))
    print(metrics)


if __name__ == "__main__":
    main()
