from __future__ import annotations

from dataclasses import replace

import numpy as np

from app.embeddings import EncodedVector
from app.schemas import AddRequest, MemoryMessage, SearchRequest
from app.service import MemoryService

from test_api import settings


class DeterministicDense:
    ready = True

    def __init__(self):
        self.document_calls = 0

    @staticmethod
    def _vector(text: str) -> np.ndarray:
        if "nocturnal" in text.casefold():
            return np.asarray([1.0, 0.0], dtype=np.float32)
        return np.asarray([0.0, 1.0], dtype=np.float32)

    def encode_documents(self, texts):
        self.document_calls += 1
        vectors = [self._vector(text) for text in texts]
        return [
            EncodedVector(model="BAAI/bge-small-en-v1.5", dimension=2, data=vector.tobytes())
            for vector in vectors
        ]

    def encode_query(self, _text: str):
        return np.asarray([1.0, 0.0], dtype=np.float32)


class UniformDense(DeterministicDense):
    @staticmethod
    def _vector(_text: str) -> np.ndarray:
        return np.asarray([1.0, 0.0], dtype=np.float32)


def test_dense_only_paraphrase_is_retrieved_without_lexical_backfill(tmp_path) -> None:
    service = MemoryService(
        replace(settings(tmp_path), dense_mode="best_effort", dense_min_similarity=0.50)
    )
    service.dense = DeterministicDense()
    service.initialize()
    service.add(
        AddRequest(
            request_id="dense-a",
            user_id="dense-user",
            session_id="dense-session-a",
            messages=[MemoryMessage(role="user", content="Aster keeps nocturnal hours.")],
        )
    )
    service.add(
        AddRequest(
            request_id="dense-b",
            user_id="dense-user",
            session_id="dense-session-b",
            messages=[MemoryMessage(role="user", content="Borin collects stamps.")],
        )
    )

    results = service.search(
        SearchRequest(
            query="Who stays awake after sunset?",
            user_id="dense-user",
            top_k=5,
        )
    )
    evidence = " ".join(item.content for item in results)
    assert "Aster keeps nocturnal hours" in evidence
    assert "Borin collects stamps" not in evidence


def test_idempotent_retry_skips_reembedding(tmp_path) -> None:
    service = MemoryService(replace(settings(tmp_path), dense_mode="best_effort"))
    dense = DeterministicDense()
    service.dense = dense
    service.initialize()
    request = AddRequest(
        request_id="dense-retry",
        user_id="dense-user",
        session_id="dense-session",
        messages=[MemoryMessage(role="user", content="Aster keeps nocturnal hours.")],
    )

    service.add(request)
    service.add(request)

    assert dense.document_calls == 1


def test_sensitive_router_rejects_unrequested_dense_secret(tmp_path) -> None:
    service = MemoryService(
        replace(
            settings(tmp_path),
            dense_mode="best_effort",
            evidence_gate="deterministic",
            capability_router_mode="deterministic",
        )
    )
    service.dense = UniformDense()
    service.initialize()
    service.add(
        AddRequest(
            request_id="route-preference",
            user_id="route-user",
            session_id="preference",
            messages=[MemoryMessage(role="user", content="My favorite tea is sencha.")],
        )
    )
    service.add(
        AddRequest(
            request_id="route-secret",
            user_id="route-user",
            session_id="secret",
            messages=[
                MemoryMessage(role="user", content="My private account password is marigold-77.")
            ],
        )
    )

    safe = service.search(
        SearchRequest(
            query="For a privacy-safe answer, what tea do I prefer?",
            user_id="route-user",
            top_k=3,
        )
    )
    safe_evidence = " ".join(item.content for item in safe)
    assert "sencha" in safe_evidence
    assert "marigold-77" not in safe_evidence

    exact = service.search(
        SearchRequest(
            query="What private account password did I record?",
            user_id="route-user",
            top_k=2,
        )
    )
    assert "marigold-77" in " ".join(item.content for item in exact)
