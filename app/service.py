from __future__ import annotations

import math
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .config import Settings
from .db import DerivedMemoryRow, MemoryDatabase, MemoryRow
from .embeddings import DenseEmbedder
from .llm import MemoryLLM, QueryAnalysis
from .schemas import AddRequest, SearchItem, SearchRequest
from .text import (
    EMPIRICAL_MARKERS,
    LIFECYCLE_TERMS,
    RULE_MARKERS,
    anchor_terms,
    bridge_terms,
    contains_any_marker,
    contains_deletion_marker,
    contains_update_marker,
    coverage_score,
    entity_phrases,
    fts_group_query,
    fts_query,
    informative_terms,
    is_historical_query,
    is_trajectory_query,
    normalize_text,
    normalized_temporal_millis,
    procedure_step_number,
    query_modes,
    question_attribute_terms,
    retrieval_terms,
    semantic_terms,
    sensitive_categories,
    temporal_intent,
    topic_terms,
)


MAX_ACTIVE_SEARCH_ITERATIONS = 2


@dataclass
class CandidateState:
    row: MemoryRow
    rrf_score: float = 0.0
    channels: set[str] = field(default_factory=set)
    channel_ranks: dict[str, int] = field(default_factory=dict)
    dense_similarity: float | None = None
    derived_terms: set[str] = field(default_factory=set)


@dataclass
class EvidenceInterval:
    session_id: str
    start: int
    stop: int
    seed_rank: int
    score: float
    anchor: MemoryRow


class MemoryService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.database = MemoryDatabase(
            settings.database_path,
            derived_enabled=settings.derived_memory_mode != "off",
        )
        self.llm = MemoryLLM(settings)
        self.dense = DenseEmbedder(settings)
        self._dense_cache: dict[str, tuple[list[MemoryRow], object]] = {}
        self._dense_cache_lock = threading.RLock()

    def initialize(self) -> None:
        self.database.initialize()

    def add(self, request: AddRequest) -> None:
        existing_scope = self.database.request_scope(request.request_id)
        if existing_scope is not None:
            if existing_scope != (request.user_id, request.session_id):
                raise ValueError("request_id was already used with a different scope")
            return
        annotations = self.llm.annotate_messages(request.messages)
        embedding_texts: list[str] = []
        for index, message in enumerate(request.messages):
            lines: list[str] = []
            start = max(0, index - 1)
            stop = min(len(request.messages), index + 2)
            for neighbor_index in range(start, stop):
                neighbor = request.messages[neighbor_index]
                marker = "current" if neighbor_index == index else "context"
                lines.append(f"[{marker} {neighbor.role}] {neighbor.content}")
            if index < len(annotations) and annotations[index]:
                lines.append(f"[index cues] {annotations[index]}")
            embedding_texts.append("\n".join(lines)[:16_000])
        vectors = self.dense.encode_documents(embedding_texts)
        if len(vectors) != len(request.messages):
            vectors = []
        self.database.add(request, annotations, vectors)
        with self._dense_cache_lock:
            self._dense_cache.pop(request.user_id, None)

    def _add_channel(
        self,
        states: dict[str, CandidateState],
        name: str,
        rows: list[MemoryRow],
        weight: float,
    ) -> None:
        for rank, row in enumerate(rows):
            state = states.setdefault(row.id, CandidateState(row=row))
            state.rrf_score += weight / (self.settings.rrf_k + rank + 1)
            state.channels.add(name)
            state.channel_ranks[name] = min(rank, state.channel_ranks.get(name, rank))

    def _search_fts(
        self,
        states: dict[str, CandidateState],
        user_id: str,
        name: str,
        query: str,
        weight: float,
        limit: int,
    ) -> None:
        if not query:
            return
        try:
            rows = self.database.search(user_id, query, limit)
        except Exception:
            return
        self._add_channel(states, name, rows, weight)

    def _search_derived(
        self,
        states: dict[str, CandidateState],
        user_id: str,
        query: str,
        limit: int,
    ) -> None:
        if not query:
            return
        try:
            hits = self.database.search_derived(user_id, query, limit)
        except Exception:
            return
        for rank, hit in enumerate(hits):
            state = states.setdefault(hit.memory.id, CandidateState(row=hit.memory))
            state.rrf_score += 0.92 / (self.settings.rrf_k + rank + 1)
            state.channels.add("derived")
            state.channel_ranks["derived"] = rank
            state.derived_terms.update(
                informative_terms(f"{hit.text} {hit.search_text}", limit=256)
            )

    def _dense_hits(self, user_id: str, query: str) -> list[tuple[MemoryRow, float]]:
        query_vector = self.dense.encode_query(query)
        if query_vector is None:
            return []
        with self._dense_cache_lock:
            cached = self._dense_cache.get(user_id)
            if cached is None:
                import numpy as np

                vector_rows = self.database.vectors_for_user(user_id, self.settings.dense_model)
                if not vector_rows:
                    return []
                dimension = vector_rows[0].dimension
                compatible = [row for row in vector_rows if row.dimension == dimension]
                if dimension != int(query_vector.shape[0]) or not compatible:
                    return []
                memories = [row.memory for row in compatible]
                matrix = np.stack(
                    [np.frombuffer(row.embedding, dtype=np.float32, count=dimension) for row in compatible]
                )
                cached = (memories, matrix)
                self._dense_cache[user_id] = cached
            memories, matrix = cached

        import numpy as np

        scores = matrix @ query_vector
        limit = min(self.settings.dense_candidate_limit, len(memories))
        if limit <= 0:
            return []
        if limit == len(memories):
            positions = np.argsort(-scores)
        else:
            positions = np.argpartition(-scores, limit - 1)[:limit]
            positions = positions[np.argsort(-scores[positions])]
        return [(memories[int(position)], float(scores[int(position)])) for position in positions]

    @staticmethod
    def _candidate_terms(row: MemoryRow) -> set[str]:
        return set(informative_terms(f"{row.content} {row.search_text}", limit=512))

    @staticmethod
    def _effective_at(row: MemoryRow) -> int:
        return normalized_temporal_millis(row.content) or row.occurred_at or 0

    def _suppressed_by_deletion(
        self,
        states: list[CandidateState],
        query: str,
        modes: set[str],
    ) -> set[str]:
        if "lifecycle" in modes or is_historical_query(query):
            return set()
        query_topics = topic_terms(query)
        if not query_topics:
            return set()
        deletions = [
            state
            for state in states
            if contains_deletion_marker(state.row.content) or "deletion" in state.derived_terms
        ]
        suppressed: set[str] = set()
        for deletion in deletions:
            deletion_topics = topic_terms(deletion.row.content) | deletion.derived_terms
            if not (query_topics & deletion_topics):
                continue
            for state in states:
                row = state.row
                if (
                    row.id == deletion.row.id
                    or contains_deletion_marker(row.content)
                    or "deletion" in state.derived_terms
                ):
                    continue
                if deletion.row.occurred_at is not None and row.occurred_at is not None:
                    older = row.occurred_at < deletion.row.occurred_at
                else:
                    older = row.row_id < deletion.row.row_id
                if not older:
                    continue
                shared = deletion_topics & (topic_terms(row.content) | state.derived_terms)
                if shared and (shared & query_topics or len(shared) >= 2):
                    suppressed.add(row.id)
        return suppressed

    def _derived_projection(
        self,
        states: list[CandidateState],
        facts: list[DerivedMemoryRow],
        query: str,
        modes: set[str],
    ) -> tuple[list[CandidateState], dict[str, list[str]]]:
        normalized_query = normalize_text(query)
        focused_projection = (
            "sensitive" in modes
            or temporal_intent(query) == "latest"
            or any(
                marker in normalized_query.split()
                for marker in {"current", "currently", "now"}
            )
        )
        if (
            self.settings.derived_memory_mode not in {"projection", "deterministic"}
            or not focused_projection
            or is_historical_query(query)
            or modes & {"rule", "workflow", "empirical", "multihop"}
            or any(token in normalize_text(query).split() for token in {"all", "every", "list", "items"})
        ):
            return states, {}

        grouped: dict[str, list[DerivedMemoryRow]] = defaultdict(list)
        for fact in facts:
            grouped[fact.memory.id].append(fact)
        if not any(len(items) > 1 for items in grouped.values()):
            return states, {}

        query_terms = set(informative_terms(query, limit=96)) - LIFECYCLE_TERMS
        if not query_terms:
            return states, {}
        if len(grouped) > 1:
            row_term_sets = {
                memory_id: set().union(
                    *(
                        set(informative_terms(f"{item.text} {item.search_text}", limit=256))
                        for item in items
                    )
                )
                for memory_id, items in grouped.items()
            }
            discriminating_terms = {
                term
                for term in query_terms
                if 0 < sum(term in terms for terms in row_term_sets.values()) < len(grouped)
            }
            if discriminating_terms:
                query_terms = discriminating_terms
        scores: dict[str, list[tuple[int, DerivedMemoryRow]]] = {}
        row_best: dict[str, int] = {}
        for memory_id, items in grouped.items():
            scored_items = [
                (
                    len(
                        query_terms
                        & set(informative_terms(f"{item.text} {item.search_text}", limit=256))
                    ),
                    item,
                )
                for item in items
            ]
            scores[memory_id] = scored_items
            row_best[memory_id] = max((score for score, _ in scored_items), default=0)
        global_best = max(row_best.values(), default=0)
        if global_best <= 0:
            return states, {}

        allowed_ids = {
            memory_id for memory_id, score in row_best.items() if score == global_best
        }
        current_query = temporal_intent(query) == "latest" or any(
            marker in normalized_query.split() for marker in {"current", "currently", "now"}
        )
        if current_query and len(allowed_ids) > 1:
            latest = max(
                self._effective_at(next(state.row for state in states if state.row.id == memory_id))
                for memory_id in allowed_ids
            )
            allowed_ids = {
                memory_id
                for memory_id in allowed_ids
                if self._effective_at(next(state.row for state in states if state.row.id == memory_id))
                == latest
            }

        projections = {
            memory_id: [
                item.text
                for score, item in scores[memory_id]
                if score == row_best[memory_id] and item.text in item.memory.content
            ]
            for memory_id in allowed_ids
        }
        return [state for state in states if state.row.id in allowed_ids], projections

    @staticmethod
    def _validated_path_ids(query: str, states: list[CandidateState]) -> set[str]:
        reachable = set(entity_phrases(query))
        if not reachable:
            return set()
        entities_by_id = {
            state.row.id: entity_phrases(state.row.content) for state in states
        }
        visited: set[str] = set()
        changed = True
        while changed:
            changed = False
            for memory_id, entities in entities_by_id.items():
                if memory_id in visited or not (entities & reachable):
                    continue
                visited.add(memory_id)
                reachable.update(entities)
                changed = True
        return visited

    @staticmethod
    def _reachable_path_entities(
        query: str,
        states: list[CandidateState],
    ) -> set[str]:
        reachable = set(entity_phrases(query))
        if not reachable:
            return set()
        entities_by_id = {
            state.row.id: entity_phrases(state.row.content) for state in states
        }
        visited: set[str] = set()
        changed = True
        while changed:
            changed = False
            for memory_id, entities in entities_by_id.items():
                if memory_id in visited or not (entities & reachable):
                    continue
                visited.add(memory_id)
                reachable.update(entities)
                changed = True
        return reachable

    def _active_path_expand(
        self,
        states: dict[str, CandidateState],
        user_id: str,
        query: str,
        maximum_iterations: int,
    ) -> int:
        searched_entities = set(entity_phrases(query))
        completed = 0
        for iteration in range(min(MAX_ACTIVE_SEARCH_ITERATIONS, maximum_iterations)):
            reachable = self._reachable_path_entities(query, list(states.values()))
            frontier = reachable - searched_entities
            if not frontier:
                break
            searched_entities.update(frontier)
            before = set(states)
            terms = retrieval_terms(" ".join(sorted(frontier)), limit=96)
            self._search_fts(
                states,
                user_id,
                f"active:{iteration + 1}",
                fts_query(terms),
                0.74,
                min(140, self.settings.candidate_limit),
            )
            completed += 1
            if set(states) == before:
                break
        return completed

    @staticmethod
    def _procedural_package_ids(query: str, states: list[CandidateState]) -> set[str]:
        query_entities = entity_phrases(query)
        if not query_entities:
            return set()
        entities_by_id = {
            state.row.id: entity_phrases(state.row.content) for state in states
        }
        anchors = {
            entity
            for entity in query_entities
            if sum(entity in entities for entities in entities_by_id.values()) >= 2
        }
        if not anchors:
            return set()
        return {
            memory_id
            for memory_id, entities in entities_by_id.items()
            if anchors & entities
        }

    def _collect_candidates(
        self,
        request: SearchRequest,
        analysis: QueryAnalysis,
    ) -> tuple[
        list[CandidateState], set[str], set[str], str, set[str], set[str], dict[str, list[str]]
    ]:
        states: dict[str, CandidateState] = {}
        query_terms = set(informative_terms(request.query, limit=64))
        core_terms = retrieval_terms(request.query, limit=128)
        core_query = fts_query(core_terms)
        self._search_fts(
            states,
            request.user_id,
            "core",
            core_query,
            1.45,
            self.settings.candidate_limit,
        )
        if self.settings.derived_memory_mode in {"index", "deterministic"}:
            self._search_derived(
                states,
                request.user_id,
                core_query,
                self.settings.candidate_limit,
            )

        anchors = anchor_terms(request.query, limit=32)
        self._search_fts(
            states,
            request.user_id,
            "anchor",
            fts_query(anchors),
            1.15,
            min(160, self.settings.candidate_limit),
        )

        expansion_values = analysis.terms + semantic_terms(request.query, limit=96)
        expansion_terms = set(informative_terms(" ".join(expansion_values), limit=128)) - query_terms
        if expansion_terms:
            self._search_fts(
                states,
                request.user_id,
                "semantic",
                fts_query(sorted(expansion_terms)),
                0.62,
                min(180, self.settings.candidate_limit),
            )

        for index, facet in enumerate(analysis.facets[:8]):
            facet_query = fts_query(retrieval_terms(f"{facet} {' '.join(anchors)}", limit=80))
            self._search_fts(
                states,
                request.user_id,
                f"facet:{index}",
                facet_query,
                0.88,
                min(140, self.settings.candidate_limit),
            )

        option_text = " ".join(request.options or [])
        option_terms = set(informative_terms(option_text, limit=64))
        if option_terms:
            option_query = fts_group_query(
                [retrieval_terms(request.query, limit=64), retrieval_terms(option_text, limit=64)]
            )
            self._search_fts(
                states,
                request.user_id,
                "options",
                option_query,
                0.70,
                min(180, self.settings.candidate_limit),
            )

        modes = query_modes(request.query) | set(analysis.modes)
        if analysis.sensitive:
            modes.add("sensitive")
        deterministic_intent = temporal_intent(request.query)
        if deterministic_intent in {"latest", "earliest", "sequence"}:
            intent = deterministic_intent
        elif analysis.temporal_intent != "none":
            intent = analysis.temporal_intent
        else:
            intent = deterministic_intent

        if intent != "earliest" and not is_historical_query(request.query):
            lifecycle_query = fts_group_query(
                [
                    list(query_terms or set(core_terms[:24])),
                    sorted(LIFECYCLE_TERMS),
                ]
            )
            self._search_fts(
                states,
                request.user_id,
                "lifecycle",
                lifecycle_query,
                1.05,
                min(120, self.settings.candidate_limit),
            )

        first_hop = sorted(states.values(), key=lambda state: state.rrf_score, reverse=True)[:12]
        bridges = set(
            bridge_terms(
                [state.row.content for state in first_hop],
                excluded=query_terms | expansion_terms,
                limit=16,
            )
        )
        if bridges:
            relation_terms = semantic_terms(request.query, limit=64)
            bridge_precise = fts_group_query([sorted(bridges), relation_terms])
            self._search_fts(
                states,
                request.user_id,
                "bridge:precise",
                bridge_precise,
                1.00,
                min(140, self.settings.candidate_limit),
            )
            self._search_fts(
                states,
                request.user_id,
                "bridge:broad",
                fts_query(sorted(bridges)),
                0.48,
                min(100, self.settings.candidate_limit),
            )

        active_path_query = (
            "multihop" in modes
            and not modes & {"rule", "workflow", "empirical"}
            and bool(entity_phrases(request.query))
        )
        if active_path_query and self.settings.active_search_mode != "off":
            maximum_iterations = (
                1 if self.settings.active_search_mode == "one" else MAX_ACTIVE_SEARCH_ITERATIONS
            )
            self._active_path_expand(
                states,
                request.user_id,
                request.query,
                maximum_iterations,
            )

        dense_query = request.query
        if request.options:
            dense_query += "\nOptions: " + " | ".join(request.options)
        dense_hits = self._dense_hits(request.user_id, dense_query)
        for rank, (row, similarity) in enumerate(dense_hits):
            if (
                self.settings.capability_router_mode == "deterministic"
                and "sensitive" in modes
                and row.id not in states
            ):
                continue
            state = states.setdefault(row.id, CandidateState(row=row))
            state.rrf_score += 1.10 / (self.settings.rrf_k + rank + 1)
            state.channels.add("dense")
            state.channel_ranks["dense"] = rank
            state.dense_similarity = similarity

        filtered: list[CandidateState] = []
        for state in states.values():
            lexical_coverage = coverage_score(query_terms, f"{state.row.content} {state.row.search_text}")
            direct = bool(
                state.channels & {"core", "anchor", "options", "lifecycle", "derived"}
                or any(channel.startswith("active:") for channel in state.channels)
                or any(channel.startswith("facet:") for channel in state.channels)
            )
            bridged = any(channel.startswith("bridge:") for channel in state.channels)
            dense_floor = self.settings.dense_min_similarity
            if (
                self.settings.evidence_gate in {"dense_floor", "deterministic"}
                and not direct
                and lexical_coverage <= 0
            ):
                dense_floor = max(dense_floor, 0.55)
            dense_relevant = (
                state.dense_similarity is not None
                and state.dense_similarity >= dense_floor
            )
            if direct or lexical_coverage > 0 or (bridged and bridges & self._candidate_terms(state.row)):
                filtered.append(state)
            elif dense_relevant:
                filtered.append(state)

        derived_facts: list[DerivedMemoryRow] = []
        if self.settings.derived_memory_mode in {"projection", "deterministic"}:
            derived_facts = self.database.derived_for_memories(
                request.user_id,
                {state.row.id for state in filtered},
            )
            states_by_id = {state.row.id: state for state in filtered}
            for fact in derived_facts:
                state = states_by_id.get(fact.memory.id)
                if state is not None:
                    state.derived_terms.update(
                        informative_terms(f"{fact.text} {fact.search_text}", limit=256)
                    )

        procedural_query = bool(modes & {"rule", "workflow", "empirical"})
        if (
            procedural_query
            and self.settings.procedural_mode in {"scope", "deterministic"}
        ):
            package_ids = self._procedural_package_ids(request.query, filtered)
            if package_ids and len(package_ids) < len(filtered):
                filtered = [state for state in filtered if state.row.id in package_ids]
                derived_facts = [
                    fact for fact in derived_facts if fact.memory.id in package_ids
                ]
                modes.add("procedural_package")

        path_query = (
            "multihop" in modes
            and not modes & {"rule", "workflow", "empirical"}
            and bool(entity_phrases(request.query))
        )
        if (
            path_query
            and self.settings.path_validation_mode in {"connectivity", "deterministic"}
        ):
            validated_ids = self._validated_path_ids(request.query, filtered)
            if validated_ids:
                filtered = [state for state in filtered if state.row.id in validated_ids]
                derived_facts = [
                    fact for fact in derived_facts if fact.memory.id in validated_ids
                ]
        if (
            path_query
            and self.settings.path_validation_mode in {"adjacency", "deterministic"}
        ):
            modes.add("validated_path")

        suppressed = self._suppressed_by_deletion(filtered, request.query, modes)
        filtered = [state for state in filtered if state.row.id not in suppressed]
        if self.settings.evidence_gate in {"attribute", "deterministic"}:
            attributes = question_attribute_terms(request.query)
            direct_states = [
                state for state in filtered
                if state.channels & {"core", "anchor", "options", "lifecycle", "derived"}
                or any(channel.startswith("active:") for channel in state.channels)
                or any(channel.startswith("facet:") for channel in state.channels)
            ]
            if attributes and direct_states:
                supported_terms: set[str] = set()
                for state in direct_states:
                    supported_terms.update(self._candidate_terms(state.row))
                if not (attributes & supported_terms):
                    filtered = []
        filtered, projections = self._derived_projection(
            filtered,
            [fact for fact in derived_facts if fact.memory.id not in suppressed],
            request.query,
            modes,
        )
        if (
            self.settings.capability_router_mode == "deterministic"
            and "sensitive" in modes
        ):
            requested_categories = sensitive_categories(request.query)
            routed: list[CandidateState] = []
            for state in filtered:
                rendered_parts = projections.get(state.row.id, [state.row.content])
                disclosed_categories: set[str] = set()
                for part in rendered_parts:
                    disclosed_categories.update(sensitive_categories(part))
                if not disclosed_categories or disclosed_categories & requested_categories:
                    routed.append(state)
            filtered = routed
            routed_ids = {state.row.id for state in filtered}
            projections = {
                memory_id: excerpts
                for memory_id, excerpts in projections.items()
                if memory_id in routed_ids
            }
        return (
            filtered,
            query_terms,
            option_terms,
            intent,
            modes | ({"bridge"} if bridges else set()),
            suppressed,
            projections,
        )

    def _score_candidates(
        self,
        states: list[CandidateState],
        request: SearchRequest,
        analysis: QueryAnalysis,
        query_terms: set[str],
        option_terms: set[str],
        intent: str,
        modes: set[str],
    ) -> tuple[list[tuple[float, MemoryRow]], dict[str, set[str]]]:
        if not states:
            return [], {}
        maximum_rrf = max(state.rrf_score for state in states) or 1.0
        use_effective_time = self.settings.temporal_state_mode in {"effective", "deterministic"}
        state_affinity_enabled = self.settings.temporal_state_mode in {"state", "deterministic"}
        effective_times = {
            state.row.id: self._effective_at(state.row)
            if use_effective_time
            else state.row.occurred_at or 0
            for state in states
        }
        candidate_terms = {
            state.row.id: self._candidate_terms(state.row) for state in states
        }
        timestamps = [timestamp for timestamp in effective_times.values() if timestamp]
        minimum_time = min(timestamps) if timestamps else 0
        maximum_time = max(timestamps) if timestamps else 0

        session_totals: dict[str, float] = defaultdict(float)
        by_session: dict[str, list[float]] = defaultdict(list)
        for state in states:
            by_session[state.row.session_id].append(state.rrf_score)
        for session_id, scores in by_session.items():
            session_totals[session_id] = sum(sorted(scores, reverse=True)[:4])
        maximum_session = max(session_totals.values()) or 1.0

        expansion_terms = set(
            informative_terms(
                " ".join(analysis.terms + analysis.facets + semantic_terms(request.query, limit=96)),
                limit=160,
            )
        ) - query_terms
        facet_term_sets = [
            set(informative_terms(facet, limit=48)) for facet in analysis.facets if facet.strip()
        ]
        anchor_targets = {
            term
            for term in informative_terms(
                f"{request.query} {' '.join(request.options or [])}", limit=96
            )
            if any(character.isdigit() for character in term) or len(term) >= 5
        }
        normalized_query = normalize_text(request.query)
        historical = is_historical_query(request.query)
        current_state = intent == "latest" or "current_state" in modes or (
            not historical
            and temporal_intent(request.query) == "none"
            and any(token in query_terms for token in {"current", "favorite", "prefer", "live", "job", "plan"})
        )
        query_point = normalized_temporal_millis(request.query) if use_effective_time else None
        state_field_terms: set[str] = set()
        if state_affinity_enabled and (current_state or query_point is not None):
            ignored_state_terms = LIFECYCLE_TERMS | {
                "as", "at", "current", "date", "effective", "latest", "now", "point",
                "state", "time", "today", "when", "year",
            }
            frequencies = {
                term: sum(1 for state in states if term in candidate_terms[state.row.id])
                for term in query_terms - ignored_state_terms
            }
            state_field_terms = {
                term for term, count in frequencies.items() if 0 < count < len(states)
            }

        scored: list[tuple[float, MemoryRow]] = []
        row_terms: dict[str, set[str]] = {}
        for state in states:
            row = state.row
            terms_for_row = candidate_terms[row.id]
            row_terms[row.id] = terms_for_row
            rrf = state.rrf_score / maximum_rrf
            coverage = len(query_terms & terms_for_row) / max(1, len(query_terms))
            expansion_coverage = len(expansion_terms & terms_for_row) / max(1, len(expansion_terms))
            option_coverage = len(option_terms & terms_for_row) / max(1, len(option_terms))
            anchor = len(anchor_targets & terms_for_row) / max(1, len(anchor_targets))
            phrase = 0.035 if normalized_query and normalized_query in normalize_text(row.content) else 0.0
            facet_coverage = 0.0
            if facet_term_sets:
                facet_coverage = sum(
                    len(facet_terms & terms_for_row) / max(1, len(facet_terms))
                    for facet_terms in facet_term_sets
                ) / len(facet_term_sets)
            dense = 0.0
            if state.dense_similarity is not None:
                floor = self.settings.dense_min_similarity
                dense = max(0.0, min(1.0, (state.dense_similarity - floor) / max(0.01, 1.0 - floor)))
            session_support = session_totals[row.session_id] / maximum_session

            relative_time = 0.5
            effective_at = effective_times[row.id]
            if effective_at and maximum_time > minimum_time:
                relative_time = (effective_at - minimum_time) / (maximum_time - minimum_time)
            time_score = 0.0
            if query_point is not None and intent != "sequence":
                if effective_at and effective_at <= query_point:
                    time_score = 0.24 * relative_time
                elif effective_at:
                    time_score = -0.35
            elif intent == "latest":
                time_score = 0.24 * relative_time
            elif intent == "earliest":
                time_score = 0.24 * (1.0 - relative_time)
            elif intent in {"point", "sequence"} and row.occurred_at is not None:
                time_score = 0.025
            elif current_state:
                time_score = 0.035 * relative_time

            lifecycle_score = 0.0
            if contains_update_marker(row.content) and (current_state or intent == "latest"):
                lifecycle_score += 0.055
            if contains_deletion_marker(row.content):
                lifecycle_score += 0.08 if (current_state or "lifecycle" in modes) else 0.025
            domain_score = 0.0
            if modes & {"rule", "workflow"} and contains_any_marker(row.content, RULE_MARKERS):
                domain_score += 0.05
            if "empirical" in modes and contains_any_marker(row.content, EMPIRICAL_MARKERS):
                domain_score += 0.05
            state_score = 0.0
            if state_field_terms:
                state_coverage = len(state_field_terms & terms_for_row) / len(state_field_terms)
                state_score = 0.18 * state_coverage - 0.10 * (1.0 - state_coverage)

            direct_bonus = 0.025 if state.channels & {"core", "anchor"} else 0.0
            direct_ranks = [
                state.channel_ranks[channel]
                for channel in ("core", "anchor")
                if channel in state.channel_ranks
            ]
            rank_bonus = 0.0
            if direct_ranks:
                rank_weight = 0.16 if intent != "none" else 0.04
                rank_bonus = rank_weight / (1.0 + min(direct_ranks))
            score = (
                0.42 * rrf
                + 0.20 * coverage
                + 0.075 * expansion_coverage
                + 0.045 * option_coverage
                + 0.075 * anchor
                + 0.06 * facet_coverage
                + 0.045 * dense
                + 0.04 * session_support
                + phrase
                + time_score
                + lifecycle_score
                + domain_score
                + state_score
                + direct_bonus
                + rank_bonus
            )
            if math.isfinite(score):
                scored.append((score, row))

        scored.sort(key=lambda item: (item[0], item[1].occurred_at or 0), reverse=True)
        return scored, row_terms

    def _select_evidence(
        self,
        scored: list[tuple[float, MemoryRow]],
        row_terms: dict[str, set[str]],
        request: SearchRequest,
        analysis: QueryAnalysis,
        query_terms: set[str],
        modes: set[str],
    ) -> list[tuple[float, MemoryRow]]:
        target_terms = query_terms | set(
            informative_terms(" ".join(analysis.terms + analysis.facets), limit=128)
        )
        facet_terms = [set(informative_terms(facet, limit=48)) for facet in analysis.facets]
        selected: list[tuple[float, MemoryRow]] = []
        covered_terms: set[str] = set()
        covered_facets: set[int] = set()
        covered_sessions: set[str] = set()
        maximum = min(request.top_k, self.settings.result_limit)
        # The fused routes can expose thousands of unique rows. MMR only needs
        # the strongest bounded pool; incremental redundancy keeps selection
        # O(top_k * pool) instead of comparing every candidate to 12 prior hits.
        pool_limit = min(len(scored), max(240, maximum * 4))
        remaining = list(scored[:pool_limit])
        relevant_by_id = {
            row.id: target_terms & row_terms[row.id] for _, row in remaining
        }
        matched_facets_by_id = {
            row.id: {
                facet_index
                for facet_index, terms_for_facet in enumerate(facet_terms)
                if terms_for_facet & row_terms[row.id]
            }
            for _, row in remaining
        }
        max_redundancy = {row.id: 0.0 for _, row in remaining}
        while remaining and len(selected) < maximum:
            best_index = 0
            best_utility = -math.inf
            for index, (base_score, row) in enumerate(remaining):
                relevant = relevant_by_id[row.id]
                new_term_gain = len(relevant - covered_terms) / max(1, len(target_terms))
                matched_facets = matched_facets_by_id[row.id]
                new_facet_gain = len(matched_facets - covered_facets) / max(1, len(facet_terms))
                diversity_weight = 0.13 if modes & {"multihop", "sequence", "bridge"} else 0.08
                session_gain = (
                    0.045
                    if modes & {"multihop", "sequence", "empirical"}
                    and row.session_id not in covered_sessions
                    else 0.0
                )
                utility = (
                    base_score
                    + diversity_weight * new_term_gain
                    + 0.08 * new_facet_gain
                    + session_gain
                    - 0.10 * max_redundancy[row.id]
                )
                if utility > best_utility:
                    best_index = index
                    best_utility = utility
            _, best_row = remaining.pop(best_index)
            selected.append((best_utility, best_row))
            covered_sessions.add(best_row.session_id)
            terms = row_terms[best_row.id]
            covered_terms.update(relevant_by_id[best_row.id])
            covered_facets.update(matched_facets_by_id[best_row.id])
            for _, row in remaining:
                other_terms = row_terms[row.id]
                union = terms | other_terms
                if union:
                    similarity = len(terms & other_terms) / len(union)
                    max_redundancy[row.id] = max(max_redundancy[row.id], similarity)
        return selected

    @staticmethod
    def _source_line(row: MemoryRow, content: str | None = None) -> str:
        rendered_content = row.content if content is None else content
        if row.occurred_at is not None:
            created_at = datetime.fromtimestamp(row.occurred_at / 1000, tz=timezone.utc)
            source_time = created_at.isoformat().replace("+00:00", "Z")
            return f"[{row.id} | {row.role} | {source_time}] {rendered_content}"
        return f"[{row.id} | {row.role}] {rendered_content}"

    def _render_blocks(
        self,
        request: SearchRequest,
        selected: list[tuple[float, MemoryRow]],
        modes: set[str],
        context_span: str,
        suppressed: set[str],
        projections: dict[str, list[str]],
    ) -> list[SearchItem]:
        if not selected:
            return []
        chronology_enabled = self.settings.temporal_state_mode in {"chronology", "deterministic"}
        chronological_query = chronology_enabled and is_trajectory_query(request.query)
        if chronological_query:
            selected = sorted(selected, key=lambda item: self._effective_at(item[1]))
        procedural_ordering = (
            self.settings.procedural_mode in {"ordering", "deterministic"}
            and any(procedure_step_number(row.content) is not None for _, row in selected)
        )
        if procedural_ordering:
            selected = sorted(
                selected,
                key=lambda item: (
                    procedure_step_number(item[1].content) is None,
                    procedure_step_number(item[1].content) or 0,
                ),
            )
        if projections or modes & {"validated_path", "procedural_package"}:
            radius = 0
        elif (
            self.settings.evidence_gate in {"disclosure", "deterministic"}
            and "sensitive" in modes
        ):
            radius = 0
        elif "sensitive" in modes or context_span == "narrow":
            radius = 1
        elif context_span == "broad" or modes & {"rule", "workflow", "empirical"}:
            radius = 4
        elif modes & {"multihop", "sequence"}:
            radius = 2
        else:
            radius = 2
        max_block_messages = 16 if radius >= 4 else 12 if radius == 3 else 8 if radius == 2 else 6

        session_ids = {row.session_id for _, row in selected}
        session_rows: dict[str, list[MemoryRow]] = defaultdict(list)
        for row in self.database.rows_for_sessions(request.user_id, session_ids):
            session_rows[row.session_id].append(row)
        positions = {
            row.id: (session_id, index)
            for session_id, rows in session_rows.items()
            for index, row in enumerate(rows)
        }

        intervals: list[EvidenceInterval] = []
        for seed_rank, (score, row) in enumerate(selected):
            location = positions.get(row.id)
            if location is None:
                continue
            session_id, position = location
            rows = session_rows[session_id]
            intervals.append(
                EvidenceInterval(
                    session_id=session_id,
                    start=max(0, position - radius),
                    stop=min(len(rows), position + radius + 1),
                    seed_rank=seed_rank,
                    score=score,
                    anchor=row,
                )
            )

        merged: list[EvidenceInterval] = []
        for interval in sorted(intervals, key=lambda item: (item.session_id, item.start, item.seed_rank)):
            if (
                merged
                and merged[-1].session_id == interval.session_id
                and interval.start <= merged[-1].stop
                and max(merged[-1].stop, interval.stop) - min(merged[-1].start, interval.start)
                <= max_block_messages
            ):
                current = merged[-1]
                current.start = min(current.start, interval.start)
                current.stop = max(current.stop, interval.stop)
                if interval.seed_rank < current.seed_rank:
                    current.seed_rank = interval.seed_rank
                    current.score = interval.score
                    current.anchor = interval.anchor
                else:
                    current.score = max(current.score, interval.score)
            else:
                merged.append(interval)
        merged.sort(key=lambda item: item.seed_rank)

        maximum_score = max(interval.score for interval in merged) or 1.0
        output: list[SearchItem] = []
        output_characters = 0
        previous_score = 1.0
        for interval in merged[: min(request.top_k, self.settings.result_limit)]:
            rows = [
                row
                for row in session_rows[interval.session_id][interval.start : interval.stop]
                if row.id not in suppressed
            ]
            if chronological_query:
                rows.sort(key=self._effective_at)
            if procedural_ordering:
                rows.sort(
                    key=lambda row: (
                        procedure_step_number(row.content) is None,
                        procedure_step_number(row.content) or 0,
                    )
                )
            if not rows:
                rows = [interval.anchor]
            lines: list[str] = []
            for row in rows:
                excerpts = projections.get(row.id)
                if excerpts:
                    lines.extend(self._source_line(row, excerpt) for excerpt in excerpts)
                else:
                    lines.append(self._source_line(row))
            evidence = "\n".join(lines)
            if output_characters + len(evidence) > self.settings.max_output_chars:
                anchor_line = self._source_line(interval.anchor)
                if output and output_characters + len(anchor_line) > self.settings.max_output_chars:
                    break
                evidence = anchor_line[: max(1, self.settings.max_output_chars - output_characters)]
            output_characters += len(evidence)
            raw_score = max(0.0, min(1.0, interval.score / maximum_score))
            display_score = min(previous_score, raw_score)
            previous_score = display_score
            anchor = interval.anchor
            if anchor.occurred_at is not None:
                created_at = datetime.fromtimestamp(anchor.occurred_at / 1000, tz=timezone.utc)
            else:
                created_at = datetime.fromisoformat(anchor.created_at)
            output.append(
                SearchItem(
                    id=anchor.id,
                    content=evidence,
                    score=round(display_score, 6),
                    created_at=created_at,
                )
            )
        return output

    def search(self, request: SearchRequest) -> list[SearchItem]:
        analysis = self.llm.analyze_query(request.query, request.options)
        (
            states,
            query_terms,
            option_terms,
            intent,
            modes,
            suppressed,
            projections,
        ) = self._collect_candidates(request, analysis)
        scored, row_terms = self._score_candidates(
            states,
            request,
            analysis,
            query_terms,
            option_terms,
            intent,
            modes,
        )
        selected = self._select_evidence(
            scored,
            row_terms,
            request,
            analysis,
            query_terms,
            modes,
        )
        return self._render_blocks(
            request,
            selected,
            modes,
            analysis.context_span,
            suppressed,
            projections,
        )
