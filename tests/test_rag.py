import json
import os

from ai import rag_pipeline as rag
from ai import retriever
from ai.retriever import KnowledgeBase, NumpyIndex
from tests.fakes import HashingEmbedder

SHIPPED_KB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "nutrition_knowledge"
)

PROTEIN_DOC = """---
title: Protein basics
organization: Test Org
url: https://example.org/protein
topic: macronutrients
---
# Protein
Protein builds **muscle**. Lentils, paneer and soya chunks are good vegetarian protein sources.
Adults need about 0.8 grams of protein per kilogram of body weight.
"""
SALT_DOC = """---
title: Salt and sodium
organization: Test Org
---
Eating too much salt raises blood pressure. Adults should keep salt below five grams per day.
Pickles, papad and packaged snacks contain a lot of sodium.
"""
WATER_DOC = """---
title: Hydration
organization: Test Org
---
Water keeps the body hydrated. Drink water regularly, and more in hot weather or during exercise.
"""


def make_kb_folder(tmp_path):
    folder = tmp_path / "kb"
    folder.mkdir()
    (folder / "protein.md").write_text(PROTEIN_DOC, encoding="utf-8")
    (folder / "salt.md").write_text(SALT_DOC, encoding="utf-8")
    (folder / "water.txt").write_text(WATER_DOC, encoding="utf-8")
    return folder


def test_parse_document_header_and_defaults():
    doc = rag.parse_document(PROTEIN_DOC, "protein.md")
    assert (
        doc["title"] == "Protein basics"
        and doc["organization"] == "Test Org"
        and doc["url"] == "https://example.org/protein"
    )
    assert (
        doc["topic"] == "macronutrients"
        and doc["doc_id"] == "protein"
        and doc["text"].startswith("# Protein")
    )
    plain = rag.parse_document("Just text.", "my-notes_file.md")
    assert (
        plain["title"] == "My Notes File"
        and plain["organization"] == "Unknown source"
        and plain["url"] == ""
    )


def test_clean_text_removes_markdown_but_keeps_paragraphs():
    cleaned = rag.clean_text("# Title\n\nSome **bold** text with `code`.\n\n\n\n- a bullet   point\n")
    assert (
        "#" not in cleaned and "*" not in cleaned and "`" not in cleaned and "a bullet point" in cleaned
    )
    assert "\n\n" in cleaned and "\n\n\n" not in cleaned


def test_chunking_respects_size_and_overlaps():
    sentences = ["Sentence number %d has exactly eight words in it." % number for number in range(30)]
    chunks = rag.chunk_text(" ".join(sentences), max_words=40, overlap_words=10)
    assert len(chunks) > 3
    for chunk in chunks:
        assert len(chunk.split()) <= 40 + 10
    for earlier, later in zip(chunks, chunks[1:]):
        last_sentence = earlier.split(". ")[-1].strip().rstrip(".")
        assert last_sentence in later
    everything = " ".join(chunks)
    for sentence in sentences:
        assert sentence.rstrip(".") in everything
    assert rag.chunk_text("Short text.") == ["Short text."] and rag.chunk_text("") == []


def test_load_documents_skips_empty_and_unsupported_files(tmp_path):
    folder = make_kb_folder(tmp_path)
    (folder / "empty.md").write_text("---\ntitle: Empty\n---\n", encoding="utf-8")
    (folder / "image.png").write_bytes(b"\x89PNG")
    (folder / ".hidden.md").write_text("secret", encoding="utf-8")
    documents, problems = rag.load_documents(str(folder))
    assert sorted(d["doc_id"] for d in documents) == ["protein", "salt", "water"]
    assert len(problems) == 1 and "empty.md" in problems[0]
    assert rag.load_documents(str(tmp_path / "nope")) == ([], [])


def test_build_chunks_remember_their_source(tmp_path):
    documents, _ = rag.load_documents(str(make_kb_folder(tmp_path)))
    chunks = rag.build_chunks(documents)
    assert all(c["chunk_id"] == c["doc_id"] + "#" + str(c["position"]) for c in chunks)
    protein = [c for c in chunks if c["doc_id"] == "protein"][0]
    assert protein["title"] == "Protein basics" and protein["url"] == "https://example.org/protein"
    assert rag.chunk_text_for_embedding(protein).startswith("Protein basics. ")


def test_fingerprint_changes_when_documents_change(tmp_path):
    folder = make_kb_folder(tmp_path)
    first = rag.documents_fingerprint(str(folder))
    assert first == rag.documents_fingerprint(str(folder))
    (folder / "salt.md").write_text(SALT_DOC + "More text.", encoding="utf-8")
    second = rag.documents_fingerprint(str(folder))
    assert second != first
    (folder / "new.md").write_text("New document", encoding="utf-8")
    assert rag.documents_fingerprint(str(folder)) != second


def test_numpy_index_ranks_by_inner_product_and_roundtrips(tmp_path):
    import numpy as np

    index = NumpyIndex(2)
    index.add(np.array([[1.0, 0.0], [0.0, 1.0], [0.8, 0.6]], dtype="float32"))
    results = index.search(np.array([1.0, 0.0], dtype="float32"), 2)
    assert [position for position, _ in results] == [0, 2] and abs(results[0][1] - 1.0) < 1e-6
    path = str(tmp_path / "index.npy")
    index.save(path)
    assert NumpyIndex.load(path).search(np.array([0.0, 1.0], dtype="float32"), 1)[0][0] == 1
    assert retriever.choose_index_class(prefer_faiss=False) is NumpyIndex


def test_search_finds_the_right_document_and_refuses_unrelated_questions(tmp_path):
    kb = KnowledgeBase(
        str(make_kb_folder(tmp_path)), str(tmp_path / "index"), HashingEmbedder(), NumpyIndex
    )
    results = kb.search("How much salt per day is safe?")
    assert results and results[0]["doc_id"] == "salt" and results[0]["score"] >= retriever.MIN_SCORE
    assert kb.search("good vegetarian protein sources")[0]["doc_id"] == "protein"
    assert kb.search("who won the cricket match yesterday") == []
    assert len(kb.search("protein salt water", top_k=2, min_score=-1)) == 2


def test_index_is_saved_reused_and_rebuilt_only_when_needed(tmp_path):
    folder = make_kb_folder(tmp_path)
    index_folder = str(tmp_path / "index")
    first = HashingEmbedder()
    kb = KnowledgeBase(str(folder), index_folder, first, NumpyIndex)
    assert kb.status()["index_ready"] is False and kb.status()["documents"] == 3
    kb.ensure_ready()
    assert kb.status()["index_ready"] is True and os.path.exists(
        os.path.join(index_folder, "index.npy")
    )
    meta = json.load(open(os.path.join(index_folder, "meta.json")))
    assert (
        meta["chunks"] == kb.status()["chunks"]
        and meta["documents"] == 3
        and meta["backend"] == "numpy"
    )

    second = HashingEmbedder()
    kb2 = KnowledgeBase(str(folder), index_folder, second, NumpyIndex)
    kb2.ensure_ready()
    assert second.calls == 0 and kb2.search("salt")[0]["doc_id"] == "salt"
    assert second.calls == 1

    (folder / "extra.md").write_text(
        "---\ntitle: Extra\n---\nSugar and sweets are free sugars.", encoding="utf-8"
    )
    third = HashingEmbedder()
    kb3 = KnowledgeBase(str(folder), index_folder, third, NumpyIndex)
    kb3.ensure_ready()
    assert third.calls == 1 and kb3.status()["documents"] == 4 and kb3.meta["documents"] == 4

    class OtherEmbedder(HashingEmbedder):
        name = "another-model"

    fourth = OtherEmbedder()
    KnowledgeBase(str(folder), index_folder, fourth, NumpyIndex).ensure_ready()
    assert fourth.calls == 1


def test_damaged_index_is_rebuilt_and_an_empty_folder_is_reported(tmp_path):
    folder = make_kb_folder(tmp_path)
    index_folder = tmp_path / "index"
    KnowledgeBase(str(folder), str(index_folder), HashingEmbedder(), NumpyIndex).ensure_ready()
    (index_folder / "chunks.json").write_text("{ not json", encoding="utf-8")
    again = HashingEmbedder()
    kb = KnowledgeBase(str(folder), str(index_folder), again, NumpyIndex)
    assert kb.search("salt")[0]["doc_id"] == "salt" and again.calls >= 1
    empty = tmp_path / "empty"
    empty.mkdir()
    try:
        KnowledgeBase(str(empty), str(tmp_path / "idx2"), HashingEmbedder(), NumpyIndex).build()
        assert False, "an error was expected"
    except ValueError as error:
        assert "no usable documents" in str(error)


def test_the_shipped_knowledge_base_is_complete_and_has_source_metadata():
    documents, problems = rag.load_documents(SHIPPED_KB)
    assert problems == [] and len(documents) >= 15
    topics = " ".join(d["doc_id"] for d in documents)
    for needed in (
        "protein",
        "carbohydrates",
        "fats",
        "fibre",
        "vitamins",
        "hydration",
        "salt",
        "sugars",
        "vegetarian-protein",
        "indian",
        "glossary",
        "guidelines",
        "portions",
        "calories",
        "professional",
    ):
        assert needed in topics, needed
    for document in documents:
        assert document["title"] and document["organization"] != "Unknown source", document["doc_id"]
        assert document["url"] == "" or document["url"].startswith("https://"), document["doc_id"]
        assert len(document["text"].split()) > 80, document["doc_id"]
    chunks = rag.build_chunks(documents)
    assert 30 <= len(chunks) <= 90 and max(len(c["text"].split()) for c in chunks) <= 130


def test_shipped_knowledge_base_retrieval_pipeline_finds_the_expected_documents(tmp_path):
    """This checks the pipeline with a simple word-matching embedder. It does NOT measure real semantic quality."""
    kb = KnowledgeBase(SHIPPED_KB, str(tmp_path / "index"), HashingEmbedder(), NumpyIndex)
    expected = {
        "What are good vegetarian protein sources?": "vegetarian-protein-sources",
        "How much salt per day is too much?": "salt-and-sodium",
        "How many litres of water should I drink?": "hydration",
        "What is dietary fibre?": "fibre",
        "How much free sugar is recommended?": "sugars",
    }
    for question, doc_id in expected.items():
        found = [c["doc_id"] for c in kb.search(question, top_k=3, min_score=0.1)]
        assert doc_id in found, (question, found)
