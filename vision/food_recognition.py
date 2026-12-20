"""CPU inference with a Food-101 Vision Transformer. Photos stay in memory."""

import re
from io import BytesIO

from PIL import Image, ImageOps

MODEL = "nateraw/vit-base-food101"
MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 20_000_000
LOW_SCORE = 0.50


class PhotoError(Exception):
    """A recoverable upload, model or inference problem."""


def decode_photo(data):
    if not data or len(data) > MAX_BYTES:
        raise PhotoError("Choose a non-empty image up to 10 MB.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > MAX_PIXELS or getattr(image, "is_animated", False):
                raise PhotoError("Use one still photo up to 20 megapixels.")
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((1280, 1280))
            image.info.clear()
            return image
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise PhotoError("This file could not be read. Try a different JPEG, PNG or WebP.") from exc


def load_model(location=MODEL):
    try:
        from transformers import ViTForImageClassification, ViTImageProcessor

        processor = ViTImageProcessor.from_pretrained(location)
        model = ViTForImageClassification.from_pretrained(location, use_safetensors=True)
        return processor, model.eval()
    except ImportError as exc:
        raise PhotoError(
            "Install requirements-vision.txt and restart NutriTrack to enable recognition."
        ) from exc
    except Exception as exc:
        raise PhotoError(
            "Could not load Food-101. Check your model installation and internet connection "
            "for the first download, then retry."
        ) from exc


def classify(image, resources):
    processor, model = resources
    try:
        import torch

        with torch.inference_mode():
            inputs = processor(images=image, return_tensors="pt")
            logits = model(**inputs).logits[0]
            scores, indices = logits.softmax(dim=0).topk(3)
            return [
                (model.config.id2label[index].replace("_", " "), score)
                for index, score in zip(indices.tolist(), scores.tolist())
            ]
    except Exception as exc:
        raise PhotoError(
            "The model could not analyse this photo. Retry or choose a food manually."
        ) from exc


def needs_review(predictions):
    return (
        not predictions
        or predictions[0][1] < LOW_SCORE
        or (len(predictions) > 1 and predictions[0][1] - predictions[1][1] < 0.15)
    )


def related_foods(label, names):
    """Rank whole-word matches only. A partial match never selects a food."""
    terms = set(re.findall(r"\w+", label.casefold().replace("_", " ")))

    def rank(name):
        tokens = set(re.findall(r"\w+", name.casefold()))
        return len(tokens & terms) / max(1, len(tokens | terms))

    return sorted([name for name in names if rank(name)], key=rank, reverse=True)
