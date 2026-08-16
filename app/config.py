from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: Path
    api_key: str | None
    llm_mode: str
    openai_api_key: str | None
    openai_base_url: str
    openai_model: str
    openai_timeout_seconds: float
    candidate_limit: int
    max_output_chars: int = 240_000
    dense_mode: str = "off"
    dense_model: str = "BAAI/bge-small-en-v1.5"
    dense_cache_dir: Path = Path("data/fastembed-cache")
    dense_candidate_limit: int = 256
    dense_min_similarity: float = 0.40
    rrf_k: int = 60
    result_limit: int = 100
    evidence_gate: str = "off"
    temporal_state_mode: str = "off"
    derived_memory_mode: str = "off"
    path_validation_mode: str = "off"
    procedural_mode: str = "off"
    capability_router_mode: str = "deterministic"
    active_search_mode: str = "off"

    @classmethod
    def from_env(cls) -> "Settings":
        mode = os.getenv("AML_LLM_MODE", "off").strip().lower()
        if mode not in {"off", "best_effort", "required"}:
            raise ValueError("AML_LLM_MODE must be off, best_effort, or required")
        dense_mode = os.getenv("AML_DENSE_MODE", "best_effort").strip().lower()
        if dense_mode not in {"off", "best_effort", "required"}:
            raise ValueError("AML_DENSE_MODE must be off, best_effort, or required")
        evidence_gate = os.getenv("AML_EVIDENCE_GATE", "off").strip().lower()
        if evidence_gate not in {
            "off", "attribute", "dense_floor", "disclosure", "deterministic",
        }:
            raise ValueError(
                "AML_EVIDENCE_GATE must be off, attribute, dense_floor, disclosure, "
                "or deterministic"
            )
        temporal_state_mode = os.getenv(
            "AML_TEMPORAL_STATE_MODE", "off"
        ).strip().lower()
        if temporal_state_mode not in {
            "off", "effective", "chronology", "state", "deterministic",
        }:
            raise ValueError(
                "AML_TEMPORAL_STATE_MODE must be off, effective, chronology, state, "
                "or deterministic"
            )
        derived_memory_mode = os.getenv(
            "AML_DERIVED_MEMORY_MODE", "off"
        ).strip().lower()
        if derived_memory_mode not in {"off", "index", "projection", "deterministic"}:
            raise ValueError(
                "AML_DERIVED_MEMORY_MODE must be off, index, projection, or deterministic"
            )
        path_validation_mode = os.getenv(
            "AML_PATH_VALIDATION_MODE", "off"
        ).strip().lower()
        if path_validation_mode not in {
            "off", "connectivity", "adjacency", "deterministic",
        }:
            raise ValueError(
                "AML_PATH_VALIDATION_MODE must be off, connectivity, adjacency, or "
                "deterministic"
            )
        procedural_mode = os.getenv("AML_PROCEDURAL_MODE", "off").strip().lower()
        if procedural_mode not in {"off", "scope", "ordering", "deterministic"}:
            raise ValueError(
                "AML_PROCEDURAL_MODE must be off, scope, ordering, or deterministic"
            )
        capability_router_mode = os.getenv(
            "AML_CAPABILITY_ROUTER_MODE", "deterministic"
        ).strip().lower()
        if capability_router_mode not in {"off", "deterministic"}:
            raise ValueError(
                "AML_CAPABILITY_ROUTER_MODE must be off or deterministic"
            )
        active_search_mode = os.getenv("AML_ACTIVE_SEARCH_MODE", "off").strip().lower()
        if active_search_mode not in {"off", "one", "deterministic"}:
            raise ValueError(
                "AML_ACTIVE_SEARCH_MODE must be off, one, or deterministic"
            )
        return cls(
            database_path=Path(os.getenv("AML_DATABASE_PATH", "data/memory.db")),
            api_key=os.getenv("AML_API_KEY") or None,
            llm_mode=mode,
            openai_api_key=os.getenv("OPENAI_API_KEY") or None,
            openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            openai_timeout_seconds=float(os.getenv("OPENAI_TIMEOUT_SECONDS", "90")),
            candidate_limit=max(100, int(os.getenv("AML_CANDIDATE_LIMIT", "400"))),
            max_output_chars=max(32_000, int(os.getenv("AML_MAX_OUTPUT_CHARS", "240000"))),
            dense_mode=dense_mode,
            dense_model=os.getenv("AML_DENSE_MODEL", "BAAI/bge-small-en-v1.5").strip(),
            dense_cache_dir=Path(os.getenv("AML_DENSE_CACHE_DIR", "data/fastembed-cache")),
            dense_candidate_limit=max(32, int(os.getenv("AML_DENSE_CANDIDATE_LIMIT", "256"))),
            dense_min_similarity=min(
                0.95,
                max(0.0, float(os.getenv("AML_DENSE_MIN_SIMILARITY", "0.40"))),
            ),
            rrf_k=max(1, int(os.getenv("AML_RRF_K", "60"))),
            result_limit=min(100, max(1, int(os.getenv("AML_RESULT_LIMIT", "100")))),
            evidence_gate=evidence_gate,
            temporal_state_mode=temporal_state_mode,
            derived_memory_mode=derived_memory_mode,
            path_validation_mode=path_validation_mode,
            procedural_mode=procedural_mode,
            capability_router_mode=capability_router_mode,
            active_search_mode=active_search_mode,
        )
