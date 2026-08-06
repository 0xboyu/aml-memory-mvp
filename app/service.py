from __future__ import annotations

import math
from datetime import datetime, timezone

from .config import Settings
from .db import MemoryDatabase, MemoryRow
from .llm import MemoryLLM
from .schemas import AddRequest, SearchItem, SearchRequest
from .text import asks_for_temporal_evidence, coverage_score, fts_query, lexical_terms, normalize_text


class MemoryService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.database = MemoryDatabase(settings.database_path)
        self.llm = MemoryLLM(settings)

    def initialize(self) -> None:
        self.database.initialize()

    def add(self, request: AddRequest) -> None:
        annotations = self.llm.annotate_messages(request.messages)
        self.database.add(request, annotations)

    def search(self, request: SearchRequest) -> list[SearchItem]:
        analysis = self.llm.analyze_query(request.query, request.options)
        combined = request.query
        if request.options:
            combined += " " + " ".join(request.options)
        if analysis.terms:
            combined += " " + " ".join(analysis.terms)
        terms = lexical_terms(combined, limit=48)
        query = fts_query(terms)

        candidates: list[MemoryRow] = []
        if query:
            try:
                candidates = self.database.search(
                    request.user_id,
                    query,
                    self.settings.candidate_limit,
                )
            except Exception:
                candidates = []
        if len(candidates) < request.top_k:
            seen = {row.id for row in candidates}
            for row in self.database.recent(request.user_id, self.settings.candidate_limit):
                if row.id not in seen:
                    candidates.append(row)
                    seen.add(row.id)

        query_terms = set(lexical_terms(request.query, limit=48))
        temporal = asks_for_temporal_evidence(request.query)
        timestamps = [row.occurred_at for row in candidates if row.occurred_at is not None]
        minimum = min(timestamps) if timestamps else 0
        maximum = max(timestamps) if timestamps else 0

        scored: list[tuple[float, MemoryRow]] = []
        normalized_query = normalize_text(request.query)
        for rank, row in enumerate(candidates):
            rank_score = 1.0 / (1.0 + rank)
            coverage = coverage_score(query_terms, f"{row.content} {row.search_text}")
            phrase = 0.15 if normalized_query and normalized_query in normalize_text(row.content) else 0.0
            time_score = 0.0
            if temporal and row.occurred_at is not None and maximum > minimum:
                time_score = 0.05 * ((row.occurred_at - minimum) / (maximum - minimum))
            score = 0.55 * coverage + 0.30 * rank_score + phrase + time_score
            if not math.isfinite(score):
                score = 0.0
            scored.append((score, row))

        scored.sort(key=lambda item: (item[0], item[1].occurred_at or 0), reverse=True)
        output: list[SearchItem] = []
        for score, row in scored[: request.top_k]:
            if row.occurred_at is not None:
                created_at = datetime.fromtimestamp(row.occurred_at / 1000, tz=timezone.utc)
            else:
                created_at = datetime.fromisoformat(row.created_at)
            evidence = f"[{row.role}] {row.content}"
            output.append(
                SearchItem(
                    id=row.id,
                    content=evidence,
                    score=round(max(0.0, min(1.0, score)), 6),
                    created_at=created_at,
                )
            )
        return output

