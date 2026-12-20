"""Encode nutrition passages and search queries."""

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class EmbeddingUnavailable(Exception):
    """The embedding model cannot be used (library missing, or the model could not be downloaded)."""


class SentenceTransformerEmbedder:
    def __init__(self, model_name=None):
        from ai.config import get_secret

        self.name = model_name or get_secret("EMBEDDING_MODEL_PATH", DEFAULT_MODEL)
        self._model = None

    def _load(self):
        if self._model is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as error:
            raise EmbeddingUnavailable(
                "The sentence-transformers library is not installed. Run: pip install -r requirements-ai.txt"
            ) from error
        try:
            self._model = SentenceTransformer(self.name)
        except Exception as error:
            raise EmbeddingUnavailable(
                "The embedding model '"
                + self.name
                + "' could not be loaded. The first run needs an internet "
                "connection to download it."
            ) from error

    def embed(self, texts):
        """Return a 2D float32 array with one normalised (length 1) vector per text."""
        self._load()
        vectors = self._model.encode(
            list(texts), normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )
        return vectors.astype("float32")
