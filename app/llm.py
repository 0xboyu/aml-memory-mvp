from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass

from .config import Settings
from .schemas import MemoryMessage


LOGGER = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class QueryAnalysis:
    terms: list[str]


class MemoryLLM:
    """Uses gpt-4o-mini only for indexing cues, never for final answers."""

    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def ready(self) -> bool:
        return bool(self.settings.openai_api_key)

    def _enabled(self) -> bool:
        return self.settings.llm_mode != "off"

    def _complete_json(self, system: str, user: str) -> dict:
        if not self._enabled():
            return {}
        if not self.settings.openai_api_key:
            if self.settings.llm_mode == "required":
                raise LLMUnavailable("OPENAI_API_KEY is required when AML_LLM_MODE=required")
            return {}

        payload = {
            "model": self.settings.openai_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        request = urllib.request.Request(
            f"{self.settings.openai_base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.settings.openai_timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            return json.loads(content)
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError) as exc:
            if self.settings.llm_mode == "required":
                raise LLMUnavailable(f"gpt-4o-mini request failed: {exc}") from exc
            LOGGER.warning("Optional gpt-4o-mini request failed: %s", exc)
            return {}

    def annotate_messages(self, messages: list[MemoryMessage]) -> str:
        transcript = [
            {
                "index": index,
                "role": message.role,
                "timestamp": message.timestamp,
                "content": message.content,
            }
            for index, message in enumerate(messages)
        ]
        result = self._complete_json(
            system=(
                "You create retrieval index cues for an agent memory system. "
                "Return JSON with a 'terms' string array. Extract only names, entities, dates, "
                "preferences, decisions, corrections, relationships, rules, and distinctive phrases "
                "that appear in the supplied messages. Do not answer any question, infer new facts, "
                "or write a narrative summary. Preserve original language where useful."
            ),
            user=json.dumps({"messages": transcript}, ensure_ascii=False),
        )
        terms = result.get("terms", []) if isinstance(result, dict) else []
        return " ".join(str(term) for term in terms if isinstance(term, (str, int, float)))

    def analyze_query(self, query: str, options: list[str] | None) -> QueryAnalysis:
        result = self._complete_json(
            system=(
                "You analyze a memory-retrieval query. Return JSON with a 'terms' string array "
                "containing entities, dates, aliases, likely paraphrases, relation cues, and temporal "
                "cues useful for finding source evidence. Never answer the query, select an option, "
                "or invent facts."
            ),
            user=json.dumps({"query": query, "options": options}, ensure_ascii=False),
        )
        terms = result.get("terms", []) if isinstance(result, dict) else []
        return QueryAnalysis(
            terms=[str(term) for term in terms if isinstance(term, (str, int, float))]
        )

