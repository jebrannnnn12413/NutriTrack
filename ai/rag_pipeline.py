"""Build and search the nutrition reference index."""

import hashlib
import os
import re

CHUNK_WORDS = 110
OVERLAP_WORDS = 25
SUPPORTED_EXTENSIONS = (".md", ".txt")


def parse_document(text, filename):
    """Split the optional header from the body. Returns a dictionary describing the document."""
    metadata = {}
    body = text
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
    if match:
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                metadata[key.strip().lower()] = value.strip()
        body = match.group(2)
    name = os.path.splitext(filename)[0]
    return {
        "doc_id": name,
        "title": metadata.get("title", name.replace("-", " ").replace("_", " ").title()),
        "organization": metadata.get("organization", "Unknown source"),
        "url": metadata.get("url", ""),
        "topic": metadata.get("topic", ""),
        "text": body,
    }


def clean_text(text):
    """Remove markdown symbols and extra spaces. Paragraphs (blank lines) are kept."""
    text = re.sub(r"[#*`>]+", "", text)
    text = re.sub(r"^\s*[-+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def list_document_files(folder):
    if not os.path.isdir(folder):
        return []
    names = []
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith(SUPPORTED_EXTENSIONS) and not name.startswith("."):
            names.append(name)
    return names


def load_documents(folder):
    """Read every document in the folder. Returns (documents, list_of_problem_messages)."""
    documents = []
    problems = []
    for name in list_document_files(folder):
        try:
            with open(os.path.join(folder, name), "r", encoding="utf-8-sig") as file:
                text = file.read()
        except (OSError, UnicodeDecodeError) as error:
            problems.append(name + ": could not be read (" + str(error)[:80] + ")")
            continue
        document = parse_document(text, name)
        document["text"] = clean_text(document["text"])
        if document["text"] == "":
            problems.append(name + ": the document is empty.")
            continue
        documents.append(document)
    return documents, problems


def split_sentences(text):
    sentences = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = " ".join(paragraph.split())
        if paragraph != "":
            sentences.extend(re.split(r"(?<=[.!?])\s+", paragraph))
    return sentences


def chunk_text(text, max_words=CHUNK_WORDS, overlap_words=OVERLAP_WORDS):
    """Pack whole sentences into chunks of about `max_words` words, with some overlap between chunks."""
    chunks = []
    current = []
    count = 0
    for sentence in split_sentences(text):
        words = len(sentence.split())
        if count + words > max_words and len(current) > 0:
            chunks.append(" ".join(current))
            tail = []
            tail_words = 0
            for previous in reversed(current):
                if tail_words + len(previous.split()) > overlap_words:
                    break
                tail.insert(0, previous)
                tail_words = tail_words + len(previous.split())
            current = tail
            count = tail_words
        current.append(sentence)
        count = count + words
    if len(current) > 0:
        chunks.append(" ".join(current))
    return chunks


def build_chunks(documents):
    """Turn documents into a list of chunk dictionaries that remember where each chunk came from."""
    chunks = []
    for document in documents:
        pieces = chunk_text(document["text"])
        for position in range(len(pieces)):
            chunks.append(
                {
                    "chunk_id": document["doc_id"] + "#" + str(position + 1),
                    "doc_id": document["doc_id"],
                    "title": document["title"],
                    "organization": document["organization"],
                    "url": document["url"],
                    "topic": document["topic"],
                    "position": position + 1,
                    "text": pieces[position],
                }
            )
    return chunks


def chunk_text_for_embedding(chunk):
    """The title is added in front of the chunk so the meaning of short chunks stays clear."""
    return chunk["title"] + ". " + chunk["text"]


def documents_fingerprint(folder):
    """A short code that changes whenever a document (or the chunk settings) changes. Used to know when to rebuild."""
    digest = hashlib.sha256()
    digest.update(("chunk=" + str(CHUNK_WORDS) + "/" + str(OVERLAP_WORDS)).encode("utf-8"))
    for name in list_document_files(folder):
        digest.update(name.encode("utf-8"))
        try:
            with open(os.path.join(folder, name), "rb") as file:
                digest.update(file.read())
        except OSError:
            digest.update(b"unreadable")
    return digest.hexdigest()
