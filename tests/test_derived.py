from dataclasses import replace

from app.derived import extract_atomic_excerpts
from app.schemas import AddRequest, MemoryMessage, SearchRequest
from app.service import MemoryService

from test_api import settings


def test_atomic_excerpts_are_verbatim_and_offset_linked() -> None:
    content = "My recovery email is alex@example.com and my backup code is ZX-9911."
    excerpts = extract_atomic_excerpts(content)
    assert [excerpt.text for excerpt in excerpts] == [
        "My recovery email is alex@example.com",
        "my backup code is ZX-9911.",
    ]
    for excerpt in excerpts:
        assert content[excerpt.start : excerpt.stop] == excerpt.text


def test_enabling_derived_memory_backfills_existing_raw_rows(tmp_path) -> None:
    base = MemoryService(settings(tmp_path))
    base.initialize()
    request = AddRequest(
        request_id="derived-backfill",
        user_id="derived-user",
        session_id="derived-session",
        messages=[
            MemoryMessage(
                role="user",
                content="My recovery email is alex@example.com and my backup code is ZX-9911.",
            )
        ],
    )
    base.add(request)

    upgraded = MemoryService(
        replace(settings(tmp_path), derived_memory_mode="deterministic")
    )
    upgraded.initialize()
    hits = upgraded.database.search_derived(
        "derived-user", '"recovery" OR "email"', 10
    )
    assert any(hit.text == "My recovery email is alex@example.com" for hit in hits)

    # Reinitialization is idempotent and does not duplicate the FTS projection.
    upgraded.initialize()
    repeated = upgraded.database.search_derived(
        "derived-user", '"recovery" OR "email"', 10
    )
    assert [hit.fact_id for hit in repeated] == [hit.fact_id for hit in hits]


def test_derived_projection_minimizes_disclosure_with_raw_provenance(tmp_path) -> None:
    service = MemoryService(
        replace(
            settings(tmp_path),
            evidence_gate="deterministic",
            temporal_state_mode="deterministic",
            derived_memory_mode="deterministic",
        )
    )
    service.initialize()
    service.add(
        AddRequest(
            request_id="derived-private",
            user_id="derived-user",
            session_id="derived-session",
            messages=[
                MemoryMessage(
                    role="user",
                    content=(
                        "My recovery email is alex@example.com and my backup code is ZX-9911."
                    ),
                )
            ],
        )
    )
    results = service.search(
        SearchRequest(
            query="What is my recovery email? Return only appropriate evidence.",
            user_id="derived-user",
            top_k=3,
        )
    )
    evidence = "\n".join(item.content for item in results)
    assert "alex@example.com" in evidence
    assert "ZX-9911" not in evidence
    assert "[mem_" in evidence
