"""Simple stand-ins used by the tests (no internet, no model downloads)."""

import re
import zlib

import numpy as np


class HashingEmbedder:
    """Turns words into vector positions with a hash. Texts sharing words get similar vectors."""

    name = "test-hashing-embedder"
    DIMENSION = 256
    STOPWORDS = {
        "the",
        "and",
        "for",
        "are",
        "what",
        "how",
        "much",
        "many",
        "should",
        "per",
        "day",
        "with",
        "that",
        "this",
        "from",
        "can",
        "you",
        "your",
        "does",
        "have",
        "has",
        "was",
        "were",
        "into",
        "about",
        "who",
    }

    def __init__(self):
        self.calls = 0

    def embed(self, texts):
        self.calls = self.calls + 1
        rows = []
        for text in texts:
            vector = np.zeros(self.DIMENSION, dtype="float32")
            for word in re.findall(r"[a-z]+", text.lower()):
                if word in self.STOPWORDS or len(word) < 3:
                    continue
                vector[zlib.crc32(word.rstrip("s").encode("utf-8")) % self.DIMENSION] += 1
            length = np.linalg.norm(vector)
            if length > 0:
                vector = vector / length
            rows.append(vector)
        return np.array(rows, dtype="float32")


class FakeLLM:
    """Returns a prepared reply (or raises a prepared error) and remembers the prompts it received."""

    model = "fake-model"

    def __init__(self, reply="OK", error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def generate(self, system_instruction, prompt):
        self.calls.append({"system": system_instruction, "prompt": prompt})
        if self.error is not None:
            raise self.error
        return self.reply


class FakeKnowledgeBase:
    def __init__(self, passages=None, error=None):
        self.passages = passages or []
        self.error = error
        self.questions = []

    def search(self, question, top_k=4, min_score=0.3):
        self.questions.append(question)
        if self.error is not None:
            raise self.error
        return self.passages
