"""Load the Eedi taxonomy and retrieve misconception candidates locally.

SentenceTransformer embeddings are used when the model is available locally. A deterministic
token-overlap fallback keeps the CLI usable offline for the committed demo fixture; neither path
makes an API call.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from .models import Misconception


class Taxonomy:
    def __init__(self, misconceptions: list[Misconception]) -> None:
        if not misconceptions:
            raise ValueError("A taxonomy needs at least one misconception.")
        self.misconceptions = misconceptions
        self._model: object | None = None
        self._embeddings: list[list[float]] | None = None
        self._token_sets = [self._tokens(item.text) for item in misconceptions]

    @classmethod
    def load(cls, path: Path) -> "Taxonomy":
        """Load the Eedi misconception list and build/cache the embedding index."""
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
                raise ValueError(
                    f"{path} needs misconception_id and misconception text columns."
                )
            misconceptions.append(Misconception(str(misconception_id), str(text)))
        return cls(misconceptions)

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", text.lower()))

    def _load_embedding_model(self) -> None:
        if self._embeddings is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer

            model: Any = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
            self._model = model
            self._embeddings = [
                [float(value) for value in vector]
                for vector in model.encode(
                    [item.text for item in self.misconceptions], normalize_embeddings=True
                )
            ]
        except (ImportError, OSError):
            self._model = None

    def retrieve(self, query: str, k: int = 10) -> list[Misconception]:
        """Top-k candidate misconceptions for a query string, by cosine similarity."""
        return [item for item, _ in self.retrieve_scored(query, k)]

    def retrieve_scored(self, query: str, k: int = 10) -> list[tuple[Misconception, float]]:
        """Return local top-k candidates and similarity scores, highest score first."""
        if not query.strip():
            raise ValueError("Cannot retrieve a misconception for an empty query.")
        if k < 1:
            raise ValueError("k must be at least 1.")
        self._load_embedding_model()
        if self._embeddings is not None and self._model is not None:
            model: Any = self._model
            query_embedding = [
                float(value)
                for value in model.encode([query], normalize_embeddings=True)[0]
            ]
            scores = [
                sum(value * query_embedding[index] for index, value in enumerate(embedding))
                for embedding in self._embeddings
            ]
        else:
            query_tokens = self._tokens(query)
            scores = [
                len(query_tokens & tokens) / max(1, len(query_tokens | tokens))
                for tokens in self._token_sets
            ]
        indexes = sorted(range(len(scores)), key=lambda index: -scores[index])[:k]
        return [(self.misconceptions[index], scores[index]) for index in indexes]
