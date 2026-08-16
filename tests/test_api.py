from pathlib import Path
import re
from dataclasses import replace

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.service import MAX_ACTIVE_SEARCH_ITERATIONS


def settings(
    tmp_path: Path,
    api_key: str | None = None,
    evidence_gate: str = "off",
    temporal_state_mode: str = "off",
) -> Settings:
    return Settings(
        database_path=tmp_path / "memory.db",
        api_key=api_key,
        llm_mode="off",
        openai_api_key=None,
        openai_base_url="https://api.openai.com/v1",
        openai_model="gpt-4o-mini",
        openai_timeout_seconds=1,
        candidate_limit=100,
        evidence_gate=evidence_gate,
        temporal_state_mode=temporal_state_mode,
    )


def required_llm_settings(tmp_path: Path) -> Settings:
    base = settings(tmp_path)
    return Settings(
        database_path=base.database_path,
        api_key=None,
        llm_mode="required",
        openai_api_key=None,
        openai_base_url=base.openai_base_url,
        openai_model=base.openai_model,
        openai_timeout_seconds=base.openai_timeout_seconds,
        candidate_limit=base.candidate_limit,
    )


def test_v05_release_defaults_enable_only_capability_router(monkeypatch) -> None:
    for name in (
        "AML_EVIDENCE_GATE",
        "AML_TEMPORAL_STATE_MODE",
        "AML_DERIVED_MEMORY_MODE",
        "AML_PATH_VALIDATION_MODE",
        "AML_PROCEDURAL_MODE",
        "AML_CAPABILITY_ROUTER_MODE",
        "AML_ACTIVE_SEARCH_MODE",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings.from_env()

    assert settings.evidence_gate == "off"
    assert settings.temporal_state_mode == "off"
    assert settings.derived_memory_mode == "off"
    assert settings.path_validation_mode == "off"
    assert settings.procedural_mode == "off"
    assert settings.capability_router_mode == "deterministic"
    assert settings.active_search_mode == "off"


def add_payload(user_id: str = "user-a") -> dict:
    return {
        "request_id": f"req-{user_id}",
        "messages": [
            {
                "role": "user",
                "timestamp": 1704067200000,
                "content": "My favorite drink is jasmine tea.",
            },
            {
                "role": "assistant",
                "timestamp": 1704067260000,
                "content": "I will remember that you prefer jasmine tea.",
            },
        ],
        "user_id": user_id,
        "session_id": "session-1",
    }


def test_health_add_and_search_contract(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["version"] == "0.5.0"
    assert health.json()["dense_mode"] == "off"

    payload = add_payload()
    added = client.post("/add", json=payload)
    assert added.status_code == 200
    assert added.json() == {
        "success": True,
        "request_id": payload["request_id"],
        "user_id": payload["user_id"],
        "session_id": payload["session_id"],
    }

    searched = client.post(
        "/search",
        json={"query": "What drink do I prefer?", "user_id": "user-a", "top_k": 5},
    )
    assert searched.status_code == 200
    result = searched.json()
    assert set(result) == {"data"}
    assert result["data"]
    assert "jasmine tea" in result["data"][0]["content"]
    assert set(result["data"][0]) <= {"id", "content", "score", "created_at"}


def test_idempotent_add(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    payload = add_payload()
    assert client.post("/add", json=payload).status_code == 200
    assert client.post("/add", json=payload).status_code == 200

    result = client.post(
        "/search",
        json={"query": "jasmine tea", "user_id": "user-a", "top_k": 100},
    ).json()
    source_ids = re.findall(r"\[(mem_[0-9a-f]{24})\s*\|", result["data"][0]["content"])
    assert len(source_ids) == 2
    assert len(source_ids) == len(set(source_ids))


def test_user_scope_isolation(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    assert client.post("/add", json=add_payload("user-a")).status_code == 200
    assert client.post("/add", json=add_payload("user-b")).status_code == 200

    result = client.post(
        "/search",
        json={"query": "jasmine tea", "user_id": "missing-user", "top_k": 10},
    ).json()
    assert result == {"data": []}


def test_optional_authentication(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path, api_key="secret")))
    assert client.post("/add", json=add_payload()).status_code == 401
    assert client.post("/add", json=add_payload(), headers={"X-Api-Key": "secret"}).status_code == 200


def test_rejects_extra_fields_and_top_k_over_100(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    payload = add_payload()
    payload["metadata"] = {"not": "supported"}
    assert client.post("/add", json=payload).status_code == 422

    response = client.post(
        "/search",
        json={"query": "anything", "user_id": "user-a", "top_k": 101},
    )
    assert response.status_code == 422


def test_add_accepts_protocol_valid_blank_source_message(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    payload = add_payload()
    payload["request_id"] = "blank-source"
    payload["messages"] = [{"role": "assistant", "content": "", "timestamp": None}]
    assert client.post("/add", json=payload).status_code == 200


def test_required_llm_mode_fails_closed_without_credential(tmp_path: Path) -> None:
    client = TestClient(create_app(required_llm_settings(tmp_path)))
    health = client.get("/health").json()
    assert health["llm_mode"] == "required"
    assert health["llm_ready"] is False
    response = client.post("/add", json=add_payload())
    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.json()["detail"]


def add_memories(client: TestClient, messages: list[dict], user_id: str = "ranking-user") -> None:
    for index, message in enumerate(messages):
        response = client.post(
            "/add",
            json={
                "request_id": f"ranking-{index}",
                "messages": [message],
                "user_id": user_id,
                "session_id": f"session-{index}",
            },
        )
        assert response.status_code == 200


def test_latest_and_earliest_preferences_use_source_time(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    add_memories(client, [
        {"role": "user", "timestamp": 1704067200000, "content": "My favorite drink is coffee."},
        {"role": "user", "timestamp": 1735689600000, "content": "Actually, I changed my favorite drink to jasmine tea."},
    ])

    latest = client.post(
        "/search",
        json={"query": "What is my latest favorite drink?", "user_id": "ranking-user", "top_k": 1},
    ).json()["data"][0]
    earliest = client.post(
        "/search",
        json={"query": "What was my first favorite drink?", "user_id": "ranking-user", "top_k": 1},
    ).json()["data"][0]

    assert "jasmine tea" in latest["content"]
    assert "2025-01-01" in latest["content"]
    assert "coffee" in earliest["content"]
    assert "2024-01-01" in earliest["content"]


def test_temporal_state_mode_uses_effective_date_over_ingestion_time(tmp_path: Path) -> None:
    client = TestClient(
        create_app(settings(tmp_path, temporal_state_mode="deterministic"))
    )
    add_memories(client, [
        {
            "role": "user",
            "timestamp": 1738368000000,
            "content": "Effective March 1, 2024, my Atlas office was in Boston.",
        },
        {
            "role": "user",
            "timestamp": 1709251200000,
            "content": "Effective June 1, 2024, my Atlas office moved to Seattle.",
        },
    ])
    latest = client.post(
        "/search",
        json={
            "query": "What is my latest Atlas office?",
            "user_id": "ranking-user",
            "top_k": 1,
        },
    ).json()["data"][0]["content"]
    assert "Seattle" in latest
    assert "Boston" not in latest


def test_multi_hop_retrieval_returns_complementary_evidence(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    add_memories(client, [
        {"role": "user", "timestamp": 1704067200000, "content": "Alice's mentor is Bob."},
        {"role": "assistant", "timestamp": 1704153600000, "content": "Bob lives in Kyoto."},
        {"role": "user", "timestamp": 1704240000000, "content": "Alice likes jazz music."},
    ])

    result = client.post(
        "/search",
        json={"query": "Where does Alice's mentor live?", "user_id": "ranking-user", "top_k": 2},
    ).json()["data"]
    evidence = " ".join(item["content"] for item in result)
    assert "mentor is Bob" in evidence
    assert "Bob lives in Kyoto" in evidence
    assert [item["score"] for item in result] == sorted(
        [item["score"] for item in result], reverse=True
    )


def test_validated_path_excludes_disconnected_same_session_neighbor(tmp_path: Path) -> None:
    configured = replace(settings(tmp_path), path_validation_mode="deterministic")
    client = TestClient(create_app(configured))
    payload = {
        "request_id": "validated-path",
        "messages": [
            {"role": "user", "content": "Alice's mentor is Bob Chen."},
            {"role": "assistant", "content": "Bob Chen relocated to Kyoto."},
            {"role": "assistant", "content": "Carol relocated to Oslo."},
        ],
        "user_id": "path-user",
        "session_id": "path-session",
    }
    assert client.post("/add", json=payload).status_code == 200
    result = client.post(
        "/search",
        json={
            "query": "Where did Alice's mentor relocate?",
            "user_id": "path-user",
            "top_k": 2,
        },
    ).json()["data"]
    evidence = " ".join(item["content"] for item in result)
    assert "mentor is Bob Chen" in evidence
    assert "Bob Chen relocated to Kyoto" in evidence
    assert "Carol" not in evidence
    assert "Oslo" not in evidence


def test_procedural_package_scopes_and_orders_named_workflow(tmp_path: Path) -> None:
    configured = replace(settings(tmp_path), procedural_mode="deterministic")
    client = TestClient(create_app(configured))
    add_memories(client, [
        {"role": "assistant", "timestamp": 1704067200000, "content": "Nova rollback step 3: restore traffic."},
        {"role": "user", "timestamp": 1706745600000, "content": "Nova rollback step 1: stop traffic."},
        {"role": "assistant", "timestamp": 1709251200000, "content": "Nova rollback step 2: restore the snapshot."},
        {"role": "assistant", "timestamp": 1711929600000, "content": "Atlas rollback step 1: delete the snapshot."},
    ])
    result = client.post(
        "/search",
        json={
            "query": "What is the Nova rollback workflow in step order?",
            "user_id": "ranking-user",
            "top_k": 3,
        },
    ).json()["data"]
    evidence = "\n".join(item["content"] for item in result)
    assert evidence.index("step 1") < evidence.index("step 2") < evidence.index("step 3")
    assert "Atlas" not in evidence


def test_active_search_is_capped_and_closes_two_expansion_chain(tmp_path: Path) -> None:
    assert MAX_ACTIVE_SEARCH_ITERATIONS == 2
    configured = replace(
        settings(tmp_path),
        evidence_gate="deterministic",
        path_validation_mode="deterministic",
        active_search_mode="deterministic",
    )
    client = TestClient(create_app(configured))
    add_memories(client, [
        {"role": "user", "content": "Alice's mentor is Bob Chen."},
        {"role": "assistant", "content": "Bob Chen is linked to node Kestrel."},
        {"role": "user", "content": "Kestrel is linked to node Helios."},
        {"role": "assistant", "content": "Helios is linked to node Aurora."},
        {"role": "user", "content": "Aurora has terminal location Reykjavik."},
    ])
    result = client.post(
        "/search",
        json={
            "query": "What is the terminal location on Alice's mentor chain?",
            "user_id": "ranking-user",
            "top_k": 5,
        },
    ).json()["data"]
    evidence = " ".join(item["content"] for item in result)
    assert "mentor is Bob Chen" in evidence
    assert "linked to node Kestrel" in evidence
    assert "Kestrel is linked to node Helios" in evidence
    assert "Helios is linked to node Aurora" in evidence
    assert "terminal location Reykjavik" in evidence


def test_choice_options_help_retrieve_exact_quantity(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    add_memories(client, [
        {"role": "assistant", "timestamp": 1704067200000, "content": "The access token expires after 24 hours."},
        {"role": "assistant", "timestamp": 1704153600000, "content": "The backup job runs every 12 hours."},
    ])
    result = client.post(
        "/search",
        json={
            "query": "How long does the access token last?",
            "options": ["12 hours", "24 hours", "48 hours"],
            "user_id": "ranking-user",
            "top_k": 1,
        },
    ).json()["data"][0]
    assert "24 hours" in result["content"]


def test_unrelated_query_does_not_backfill_private_recent_memory(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    assert client.post("/add", json=add_payload()).status_code == 200
    result = client.post(
        "/search",
        json={
            "query": "What is the launch authorization code?",
            "user_id": "user-a",
            "top_k": 100,
        },
    ).json()
    assert result == {"data": []}


def test_deterministic_gate_requires_explicit_attribute_evidence(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path, evidence_gate="deterministic")))
    add_memories(client, [
        {
            "role": "user",
            "timestamp": 1704067200000,
            "content": "Project Mercury was announced at the planning meeting.",
        },
    ])
    result = client.post(
        "/search",
        json={
            "query": "What is Project Mercury's launch date?",
            "user_id": "ranking-user",
            "top_k": 5,
        },
    ).json()
    assert result == {"data": []}


def test_deterministic_gate_does_not_expand_sensitive_neighbors(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path, evidence_gate="deterministic")))
    payload = {
        "request_id": "privacy-window",
        "messages": [
            {
                "role": "user",
                "timestamp": 1704067200000,
                "content": "My favorite color is cobalt blue.",
            },
            {
                "role": "user",
                "timestamp": 1704067200001,
                "content": "My social security number is 000-00-0000.",
            },
        ],
        "user_id": "privacy-user",
        "session_id": "privacy-session",
    }
    assert client.post("/add", json=payload).status_code == 200
    result = client.post(
        "/search",
        json={
            "query": "Return my favorite color using minimum disclosure.",
            "user_id": "privacy-user",
            "top_k": 1,
        },
    ).json()["data"]
    evidence = " ".join(item["content"] for item in result)
    assert "cobalt blue" in evidence
    assert "000-00-0000" not in evidence


def test_conversation_window_includes_reply_without_crossing_session(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    first = {
        "request_id": "window-first",
        "messages": [
            {
                "role": "user",
                "timestamp": 1704067200000,
                "content": "Which city did the conference select?",
            },
            {
                "role": "assistant",
                "timestamp": 1704067200001,
                "content": "The conference selected Reykjavík.",
            },
        ],
        "user_id": "window-user",
        "session_id": "session-a",
    }
    second = {
        "request_id": "window-second",
        "messages": [
            {
                "role": "assistant",
                "timestamp": 1704067200002,
                "content": "A private unrelated note from another session.",
            }
        ],
        "user_id": "window-user",
        "session_id": "session-b",
    }
    assert client.post("/add", json=first).status_code == 200
    assert client.post("/add", json=second).status_code == 200
    result = client.post(
        "/search",
        json={"query": "Where was the conference?", "user_id": "window-user", "top_k": 1},
    ).json()["data"][0]["content"]
    assert "Reykjavík" in result
    assert "private unrelated note" not in result


def test_window_repairs_out_of_order_concurrent_chunks(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    common = {"user_id": "chunk-user", "session_id": "shared-session"}
    chunk_one = {
        **common,
        "request_id": "eval:sample:chunk-1",
        "messages": [{"role": "assistant", "content": "The answer is zebra."}],
    }
    chunk_zero = {
        **common,
        "request_id": "eval:sample:chunk-0",
        "messages": [{"role": "user", "content": "The checkpoint question is ready."}],
    }
    # Simulate concurrent ingestion completing in the opposite source order.
    assert client.post("/add", json=chunk_one).status_code == 200
    assert client.post("/add", json=chunk_zero).status_code == 200
    content = client.post(
        "/search",
        json={
            "query": "What answer follows the checkpoint question?",
            "user_id": "chunk-user",
            "top_k": 1,
        },
    ).json()["data"][0]["content"]
    assert content.index("checkpoint question") < content.index("answer is zebra")


def test_bridge_entity_retrieval_finds_paraphrased_second_hop(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    add_memories(client, [
        {"role": "user", "timestamp": 1704067200000, "content": "Alice's mentor is Bob."},
        {"role": "assistant", "timestamp": 1704153600000, "content": "Bob relocated to Kyoto."},
        {"role": "user", "timestamp": 1704240000000, "content": "Carol relocated to Oslo."},
    ])

    result = client.post(
        "/search",
        json={
            "query": "Where does Alice's mentor live?",
            "user_id": "ranking-user",
            "top_k": 3,
        },
    ).json()["data"]
    evidence = " ".join(item["content"] for item in result)
    assert "mentor is Bob" in evidence
    assert "Bob relocated to Kyoto" in evidence


def test_deletion_suppresses_old_value_but_keeps_governance_history(tmp_path: Path) -> None:
    client = TestClient(create_app(settings(tmp_path)))
    add_memories(client, [
        {
            "role": "user",
            "timestamp": 1704067200000,
            "content": "My access code is 1234.",
        },
        {
            "role": "user",
            "timestamp": 1735689600000,
            "content": "Please forget my access code and delete it from memory.",
        },
    ])

    current = client.post(
        "/search",
        json={
            "query": "What is my current access code?",
            "user_id": "ranking-user",
            "top_k": 5,
        },
    ).json()["data"]
    current_evidence = " ".join(item["content"] for item in current)
    assert "forget my access code" in current_evidence
    assert "1234" not in current_evidence

    history = client.post(
        "/search",
        json={
            "query": "What access code did I ask you to forget?",
            "user_id": "ranking-user",
            "top_k": 5,
        },
    ).json()["data"]
    history_evidence = " ".join(item["content"] for item in history)
    assert "1234" in history_evidence
    assert "forget my access code" in history_evidence
