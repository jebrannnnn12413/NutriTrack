"""A second opinion for Food-101 using a local CLIP text/image similarity model."""

from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image, ImageOps

from ai.config import get_secret
from vision.food_recognition import MODEL, classify, decode_photo, load_model

# CLIP can consider a dish even when it is missing from Food-101's fixed labels.
DISHES = """chapati roti|paratha|naan|masala dosa|idli|poha|upma|dal tadka|rajma|chole
paneer tikka|palak paneer|butter chicken|chicken biryani|rice biryani|samosa|rice and dal
Indian thali with multiple dishes|khichdi|lassi|gulab jamun|kheer|momos|tandoori chicken
boiled eggs|oatmeal|grilled chicken breast|white rice|brown rice|banana|apple fruit
orange fruit|mango|almonds|walnuts|milk|yogurt|potatoes|broccoli|bread|tofu
mixed fruit bowl|mixed salad|a meal with several different foods|pizza|pasta|sandwich"""
REJECT = [
    "a computer screen with text",
    "a laptop or phone",
    "a portrait of a person",
    "a pet animal",
    "an outdoor landscape",
    "furniture in a room",
    "a document or drawing",
    "an empty plate",
    "an inedible object",
    "a keyboard",
    "a car or vehicle",
]
LOCK = Lock()


def normalized(matrix):
    return matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-9)


@lru_cache(maxsize=1)
def food_model():
    return load_model(get_secret("FOOD_MODEL_PATH", MODEL))


@lru_cache(maxsize=1)
def resources():
    import onnxruntime as ort

    ort.disable_telemetry_events()
    folder = get_secret("CLIP_MODEL_PATH")

    def asset(file):
        if folder:
            return str(Path(folder) / file)
        from huggingface_hub import hf_hub_download

        return hf_hub_download("Xenova/clip-vit-base-patch32", filename=file)

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2

    def network(kind):
        path = asset(f"onnx/{kind}_model_quantized.onnx")
        return ort.InferenceSession(path, options, providers=["CPUExecutionProvider"])

    return network, asset


@lru_cache(maxsize=1)
def vision_model():
    network, _ = resources()
    return network("vision")


@lru_cache(maxsize=1)
def second_model():
    from tokenizers import Tokenizer

    network, asset = resources()
    names = DISHES.replace("\n", "|").split("|")
    names += [name.replace("_", " ") for name in food_model()[1].config.id2label.values()]
    names = list(dict.fromkeys(names))
    prompts = ["a close-up food photo of " + dish for dish in names] + [
        "a photo of " + obj for obj in REJECT
    ]
    tokenizer = Tokenizer.from_file(asset("tokenizer.json"))
    tokenizer.enable_padding(pad_id=49407, pad_token="<|endoftext|>")
    encoder = network("text")
    vectors = []
    for i in range(0, len(prompts), 12):
        tokens = tokenizer.encode_batch(prompts[i : i + 12])
        ids = np.array([t.ids for t in tokens], dtype=np.int64)
        vectors.append(encoder.run(None, {"input_ids": ids})[0])
    return vision_model(), names + REJECT, normalized(np.vstack(vectors))


def second_opinion(image):
    encoder, labels, texts = second_model()
    # Compare a centre crop and a full view to reduce dependence on framing.
    crop = ImageOps.fit(image, (224, 224), method=Image.Resampling.BICUBIC)
    views = np.array([np.asarray(crop), np.asarray(image.resize((224, 224)))], dtype=np.float32) / 255
    pixels = (views - [0.48145466, 0.4578275, 0.40821073]) / [0.26862954, 0.26130258, 0.27577711]
    features = encoder.run(None, {"pixel_values": pixels.transpose(0, 3, 1, 2).astype("float32")})[0]
    scores = (normalized(features) @ texts.T).mean(axis=0)
    return [(labels[i], float(scores[i])) for i in np.argsort(-scores)[:5]]


def reconcile(first, second):
    """Use agreement for ranking. A CLIP similarity is not a probability."""
    if second and second[0][0] in REJECT:
        return dict(
            status="unsupported",
            choices=[],
            message="This may not show food. Try a closer photo in daylight or choose a food manually.",
        )
    main, score = first[0]
    if not second:
        return dict(
            status="single",
            choices=[main] if score >= 0.65 else [],
            message="The second check is unavailable. Review manually or use a clearer photo.",
        )
    best, similarity = second[0]
    if similarity < 0.18 or (score < 0.1 and similarity < 0.22):
        return dict(
            status="unclear",
            choices=[],
            message="I couldn’t identify this reliably. Try a close-up of one item.",
        )
    if any(term in best for term in ("several", "thali", "rice and dal")):
        return dict(
            status="mixed",
            choices=[],
            message="This looks like a mixed plate. Log the ingredients separately or photograph one dish.",
        )
    if "biryani" in best and len(second) > 1 and "biryani" in second[1][0]:
        return dict(
            status="review",
            choices=["biryani"],
            message="This may be biryani. Confirm the ingredients and use a matching recipe before logging.",
        )
    agree = main == best and score >= 0.20 and similarity >= 0.22
    # If neither model supports the other and CLIP has a near tie, abstain.
    margin = similarity - second[1][1] if len(second) > 1 else 0.0
    if not agree and (margin < 0.012 or similarity < 0.245):
        return dict(
            status="unclear",
            choices=[],
            message="The models cannot narrow this down. Try one dish against a plain background or choose it manually.",
        )
    choices = [best]
    return dict(
        status="agreement" if agree else "review",
        choices=choices,
        message=(
            "Both models suggest the same dish. Check the recipe and portion."
            if agree
            else "The match is uncertain. Choose a suggestion only if it looks right, or enter the food yourself."
        ),
    )


def identify(data):
    image = decode_photo(data)
    if min(image.size) < 60 or np.asarray(image.convert("L")).std() < 8:
        return dict(
            status="unclear",
            choices=[],
            message="Use a larger, well-lit photo with visible food details.",
        )
    with LOCK:
        first = classify(image, food_model())
        try:
            second = second_opinion(image)
        except Exception as exc:
            print("CLIP unavailable:", type(exc).__name__, flush=True)
            second = []
    return reconcile(first, second)
