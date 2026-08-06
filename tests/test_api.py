from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def settings(tmp_path: Path, api_key: str | None = None) -> Settings:
    return Settings(
        database_path=tmp_path / "memory.db",
        api_key=api_key,
        llm_mode="off",
        openai_api_key=None,
        openai_base_url="https://api.openai.com/v1",
        openai_model="gpt-4o-mini",
        openai_timeout_seconds=1,
        candidate_limit=100,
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
    assert len(result["data"]) == 2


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


def test_required_llm_mode_fails_closed_without_credential(tmp_path: Path) -> None:
    client = TestClient(create_app(required_llm_settings(tmp_path)))
    health = client.get("/health").json()
    assert health["llm_mode"] == "required"
    assert health["llm_ready"] is False
    response = client.post("/add", json=add_payload())
    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.json()["detail"]
