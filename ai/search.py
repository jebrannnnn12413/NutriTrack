"""Local retrieval over the handbook plus targeted nutrition and food logging notes."""

import json
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from ai import rag_pipeline, retriever
from ai.embeddings import SentenceTransformerEmbedder

DATA = Path(__file__).resolve().parents[1] / "data"
lock = Lock()


ALIASES = {
    "chapatti": "roti",
    "rotis": "roti",
    "chappati": "roti",
    "daal": "dal",
    "chawal": "rice",
    "doodh": "milk",
    "anda": "egg",
    "ande": "eggs",
    "paise": "budget",
    "sasta": "affordable",
    "mess": "mess hostel",
    "khaana": "meal",
    "khana": "meal",
    "protien": "protein",
    "protiens": "protein",
    "protine": "protein",
    "calries": "calories",
    "calroies": "calories",
    "breaky": "breakfast",
    "tiffin": "lunch",
    "dinner": "dinner evening",
    "sabji": "sabzi",
    "cantine": "canteen",
    "दाल": "dal",
    "रोटी": "roti",
    "दूध": "milk",
    "चावल": "rice",
    "प्रोटीन": "protein",
    "सस्ता": "affordable",
    "पनीर": "paneer",
    "अंडा": "egg",
    "दही": "curd",
}


def words(text):
    text = re.sub(r"[a-zA-Z]+|[\u0900-\u097f]+", lambda m: ALIASES.get(m[0].casefold(), m[0]), text)

    text = text.casefold().replace("fiber", "fibre").replace("dahi", "curd")
    text = re.sub(r"\b(carbs?|carbohydrate)\b", "carbohydrates", text)
    text = re.sub(r"\b(proteins|vitamins|minerals)\b", lambda m: m[0][:-1], text)
    return re.sub(
        r"\b(good|best|rich|high|low|food|foods|sources|source|tell|explain|give|diet|eat|need)\b",
        " ",
        text,
    )


@lru_cache(maxsize=1)
def library():
    docs, problems = rag_pipeline.load_documents(DATA / "nutrition_knowledge")
    if problems:
        print("Skipped documents:", problems)
    extra = json.loads((DATA / "guide.json").read_text(encoding="utf-8"))
    for i, record in enumerate(extra):
        docs.append(dict(record, doc_id=f"note-{i}", topic="guide"))
    chunks = rag_pipeline.build_chunks(docs)
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
    titles = vectorizer.fit_transform(
        [words(c["title"]) for c in chunks] + [words(c["text"]) for c in chunks]
    )
    return len(docs), chunks, vectorizer, titles


def note_count():
    return library()[0]


@lru_cache(maxsize=1)
def semantic_index():
    chunks = library()[1]
    model = SentenceTransformerEmbedder()
    embeddings = model.embed([rag_pipeline.chunk_text_for_embedding(c) for c in chunks])
    index = retriever.choose_index_class()(embeddings.shape[1])
    index.add(embeddings)
    return model, index


def retrieve(question, deep=False):
    _, chunks, vectorizer, matrix = library()
    query = vectorizer.transform([words(question)])
    title, body = np.split((matrix @ query.T).toarray().ravel(), 2)
    lexical = 0.54 * title + 0.46 * body
    query_terms = set(vectorizer.build_analyzer()(words(question)))
    if query_terms:
        for i, c in enumerate(chunks):
            title_terms = set(vectorizer.build_analyzer()(words(c["title"])))
            lexical[i] += 0.16 * len(query_terms & title_terms) / len(query_terms)
    scores = lexical.copy()
    threshold = 0.105
    note = "Local search"
    if deep:
        try:
            with lock:
                model, index = semantic_index()
                pairs = index.search(model.embed([question])[0], len(chunks))
            semantic = np.zeros(len(chunks))
            for position, similarity in pairs:
                semantic[position] = max(0, similarity)
            scores = 0.5 * lexical + 0.5 * semantic
            threshold = 0.225
            note = "Hybrid search · MiniLM + " + index.backend.upper()
        except Exception as error:
            print("Semantic search unavailable:", type(error).__name__)
            note = "Deep search unavailable. Used local keyword search."
    hits, seen = [], set()
    for i in np.argsort(-scores):
        c = chunks[i]
        if scores[i] < threshold or len(hits) == 3:
            break
        if c["doc_id"] in seen:
            continue
        seen.add(c["doc_id"])
        hits.append(dict(c, score=round(float(scores[i]), 3)))
    return hits, note
