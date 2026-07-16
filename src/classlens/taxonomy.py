"""Load the Eedi taxonomy and maintain a model-keyed local embedding index."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .models import Misconception


DEFAULT_EMBEDDING_MODEL = "BAAI/bge-large-en-v1.5"
EMBEDDING_CACHE_DIRECTORY = Path(".cache/embeddings")
QUERY_INSTRUCTIONS = {
    "BAAI/bge-base-en-v1.5": "Represent this sentence for searching relevant passages: ",
    "BAAI/bge-large-en-v1.5": "Represent this sentence for searching relevant passages: ",
}
TRUST_REMOTE_CODE_MODELS = {"jinaai/jina-embeddings-v5-text-small-retrieval"}
RRF_RANK_CONSTANT = 60


class Taxonomy:
    """Eedi labels plus a cached local sentence-transformer index."""

    def __init__(
        self, misconceptions: list[Misconception], *, embedding_model: str = DEFAULT_EMBEDDING_MODEL
    ) -> None:
        if not misconceptions:
            raise ValueError("A taxonomy needs at least one misconception.")
        self.misconceptions = misconceptions
        self.embedding_model_name = embedding_model
        self._model: object | None = None
        self._embeddings: Any | None = None
        self._token_sets = [self._tokens(item.text) for item in misconceptions]
        self._lexical_vectorizer: Any | None = None
        self._lexical_matrix: Any | None = None

    @classmethod
    def load(cls, path: Path, *, embedding_model: str = DEFAULT_EMBEDDING_MODEL) -> "Taxonomy":
        """Load labels from CSV or JSONL and configure the requested local embedding model."""
        if not path.exists():
            raise FileNotFoundError(
                f"Eedi taxonomy not found at {path}. See data/README.md for download instructions."
            )
        if path.suffix.lower() == ".jsonl":
            with path.open("r", encoding="utf-8") as handle:
                rows = [json.loads(line) for line in handle if line.strip()]
        else:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
        misconceptions: list[Misconception] = []
        for row in rows:
            normalized = {"".join(char for char in key.lower() if char.isalnum()): value for key, value in row.items()}
            misconception_id = normalized.get("misconceptionid") or normalized.get("id")
            text = normalized.get("misconceptionname") or normalized.get("text") or normalized.get("misconception")
            if not misconception_id or not text:
                raise ValueError(f"{path} needs misconception_id and misconception text columns.")
            misconceptions.append(Misconception(str(misconception_id), str(text)))
        return cls(misconceptions, embedding_model=embedding_model)

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", text.lower()))

    def _embedding_cache_path(self) -> Path:
        """Return a cache path that cannot mix indexes from different models or taxonomies."""
        corpus_hash = hashlib.sha256(
            "\n".join(f"{item.misconception_id}\t{item.text}" for item in self.misconceptions).encode("utf-8")
        ).hexdigest()[:16]
        model_hash = hashlib.sha256(self.embedding_model_name.encode("utf-8")).hexdigest()[:12]
        return EMBEDDING_CACHE_DIRECTORY / f"eedi-{model_hash}-{corpus_hash}.npy"

    def _load_embedding_model(self) -> None:
        """Load an already-downloaded model and build or reuse its local corpus index."""
        if self._embeddings is not None:
            return
        try:
            import numpy as np
            from sentence_transformers import SentenceTransformer

            model: Any = SentenceTransformer(
                self.embedding_model_name,
                local_files_only=True,
                trust_remote_code=self.embedding_model_name in TRUST_REMOTE_CODE_MODELS,
            )
            cache_path = self._embedding_cache_path()
            if cache_path.exists():
                self._embeddings = np.load(cache_path)
            else:
                embeddings = model.encode(
                    [item.text for item in self.misconceptions],
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                np.save(cache_path, embeddings)
                self._embeddings = embeddings
            self._model = model
        except (ImportError, OSError):
            self._model = None
            self._embeddings = None

    def _query_for_model(self, query: str) -> str:
        """Apply the model-card retrieval instruction to queries, never taxonomy passages."""
        return f"{QUERY_INSTRUCTIONS.get(self.embedding_model_name, '')}{query}"

    def retrieve(self, query: str, k: int = 25) -> list[Misconception]:
        """Return local top-k candidate misconceptions."""
        return [item for item, _ in self.retrieve_scored(query, k)]

    def retrieve_scored(self, query: str, k: int = 25) -> list[tuple[Misconception, float]]:
        """Return dense local top-k candidates; retain this API for the existing baseline."""
        return self.retrieve_dense_scored(query, k)

    def retrieve_dense_scored(self, query: str, k: int = 25) -> list[tuple[Misconception, float]]:
        """Return dense local candidates, with token overlap only as an offline fallback."""
        if not query.strip():
            raise ValueError("Cannot retrieve a misconception for an empty query.")
        if k < 1:
            raise ValueError("k must be at least 1.")
        self._load_embedding_model()
        if self._embeddings is not None and self._model is not None:
            model: Any = self._model
            query_embedding = model.encode(
                [self._query_for_model(query)], normalize_embeddings=True, show_progress_bar=False
            )[0]
            scores = self._embeddings @ query_embedding
        else:
            query_tokens = self._tokens(query)
            scores = [len(query_tokens & tokens) / max(1, len(query_tokens | tokens)) for tokens in self._token_sets]
        indexes = sorted(range(len(scores)), key=lambda index: -float(scores[index]))[:k]
        return [(self.misconceptions[index], float(scores[index])) for index in indexes]

    def _load_lexical_index(self) -> None:
        """Build the small TF-IDF label index locally; it is deterministic and API-free."""
        if self._lexical_matrix is not None:
            return
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
        except ImportError:
            self._lexical_vectorizer = None
            self._lexical_matrix = None
            return
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self._lexical_matrix = vectorizer.fit_transform(item.text for item in self.misconceptions)
        self._lexical_vectorizer = vectorizer

    def retrieve_lexical_scored(self, query: str, k: int = 25) -> list[tuple[Misconception, float]]:
        """Return TF-IDF lexical candidates for exact misconception-label terminology."""
        if not query.strip():
            raise ValueError("Cannot retrieve a misconception for an empty query.")
        if k < 1:
            raise ValueError("k must be at least 1.")
        self._load_lexical_index()
        if self._lexical_vectorizer is not None and self._lexical_matrix is not None:
            query_vector = self._lexical_vectorizer.transform([query])
            scores = (self._lexical_matrix @ query_vector.T).toarray().ravel()
        else:
            query_tokens = self._tokens(query)
            scores = [len(query_tokens & tokens) / max(1, len(query_tokens | tokens)) for tokens in self._token_sets]
        indexes = sorted(range(len(scores)), key=lambda index: -float(scores[index]))[:k]
        return [(self.misconceptions[index], float(scores[index])) for index in indexes]

    @staticmethod
    def fuse_ranked_candidates(
        candidate_pools: list[list[tuple[Misconception, float]]], *, k: int
    ) -> list[tuple[Misconception, float]]:
        """Fuse local rank lists with deterministic reciprocal-rank fusion."""
        if k < 1:
            raise ValueError("k must be at least 1.")
        scores: dict[str, float] = {}
        misconceptions: dict[str, Misconception] = {}
        for candidate_pool in candidate_pools:
            for rank, (misconception, _) in enumerate(candidate_pool, start=1):
                misconception_id = misconception.misconception_id
                misconceptions[misconception_id] = misconception
                scores[misconception_id] = scores.get(misconception_id, 0.0) + 1.0 / (
                    RRF_RANK_CONSTANT + rank
                )
        ranked_ids = sorted(scores, key=lambda item_id: (-scores[item_id], item_id))
        return [(misconceptions[item_id], scores[item_id]) for item_id in ranked_ids[:k]]

    def retrieve_hybrid_scored(self, query: str, k: int = 25) -> list[tuple[Misconception, float]]:
        """Fuse dense and lexical local retrieval into a fixed-size candidate pool."""
        pool_depth = min(len(self.misconceptions), max(50, k))
        return self.fuse_ranked_candidates(
            [
                self.retrieve_dense_scored(query, pool_depth),
                self.retrieve_lexical_scored(query, pool_depth),
            ],
            k=k,
        )
