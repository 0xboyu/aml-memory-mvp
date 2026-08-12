from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Iterable

from .config import Settings


LOGGER = logging.getLogger(__name__)


class DenseUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class EncodedVector:
    model: str
    dimension: int
    data: bytes


class DenseEmbedder:
    """Lazy, CPU-only FastEmbed wrapper with a deterministic lexical fallback path."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._model = None
        self._failed = False
        self._lock = threading.RLock()

    @property
    def enabled(self) -> bool:
        return self.settings.dense_mode != "off"

    @property
    def ready(self) -> bool:
        return self._model is not None

    def _handle_failure(self, exc: Exception) -> None:
        self._model = None
        if self.settings.dense_mode == "required":
            raise DenseUnavailable(f"dense embedding backend failed: {exc}") from exc
        if not self._failed:
            LOGGER.warning("Optional dense embedding backend disabled: %s", exc)
        self._failed = True

    def _get_model(self):
        if not self.enabled or self._failed:
            return None
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from fastembed import TextEmbedding

                self.settings.dense_cache_dir.mkdir(parents=True, exist_ok=True)
                self._model = TextEmbedding(
                    model_name=self.settings.dense_model,
                    cache_dir=str(self.settings.dense_cache_dir),
                    threads=4,
                )
            except Exception as exc:  # pragma: no cover - backend/platform specific
                self._handle_failure(exc)
                return None
            return self._model

    @staticmethod
    def _normalize(vector):
        import numpy as np

        result = np.asarray(vector, dtype=np.float32)
        norm = float(np.linalg.norm(result))
        if norm > 0:
            result = result / norm
        return result

    def encode_documents(self, texts: Iterable[str]) -> list[EncodedVector]:
        materialized = list(texts)
        if not materialized:
            return []
        model = self._get_model()
        if model is None:
            return []
        try:
            with self._lock:
                vectors = [self._normalize(vector) for vector in model.passage_embed(materialized)]
            return [
                EncodedVector(
                    model=self.settings.dense_model,
                    dimension=int(vector.shape[0]),
                    data=vector.tobytes(),
                )
                for vector in vectors
            ]
        except Exception as exc:  # pragma: no cover - backend/platform specific
            self._handle_failure(exc)
            return []

    def encode_query(self, text: str):
        model = self._get_model()
        if model is None:
            return None
        try:
            with self._lock:
                vector = next(iter(model.query_embed([text])))
            return self._normalize(vector)
        except Exception as exc:  # pragma: no cover - backend/platform specific
            self._handle_failure(exc)
            return None
