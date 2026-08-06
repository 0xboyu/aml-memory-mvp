from __future__ import annotations

import re
import unicodedata


WORD_RE = re.compile(r"[A-Za-z0-9_]+(?:[-'][A-Za-z0-9_]+)*")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def _stem_english(token: str) -> set[str]:
    variants = {token}
    if len(token) > 5 and token.endswith("ing"):
        variants.add(token[:-3])
    if len(token) > 4 and token.endswith("ed"):
        variants.add(token[:-2])
    if len(token) > 4 and token.endswith("es"):
        variants.add(token[:-2])
    if len(token) > 3 and token.endswith("s"):
        variants.add(token[:-1])
    return {item for item in variants if len(item) > 1}


def lexical_terms(value: str, limit: int = 96) -> list[str]:
    normalized = normalize_text(value)
    ordered: dict[str, None] = {}
    for match in WORD_RE.finditer(normalized):
        for variant in _stem_english(match.group(0)):
            ordered.setdefault(variant, None)
    for match in CJK_RE.finditer(normalized):
        run = match.group(0)
        if len(run) == 1:
            ordered.setdefault(run, None)
        else:
            for size in (2, 3):
                for index in range(max(0, len(run) - size + 1)):
                    ordered.setdefault(run[index : index + size], None)
    return list(ordered)[:limit]


def make_search_text(content: str, annotations: str = "") -> str:
    terms = lexical_terms(f"{content}\n{annotations}")
    return " ".join(terms)


def fts_query(terms: list[str]) -> str:
    safe: list[str] = []
    for term in terms:
        cleaned = term.replace('"', '""').strip()
        if cleaned:
            safe.append(f'"{cleaned}"')
    return " OR ".join(safe)


def coverage_score(query_terms: set[str], content: str) -> float:
    if not query_terms:
        return 0.0
    content_terms = set(lexical_terms(content, limit=512))
    return len(query_terms & content_terms) / len(query_terms)


def asks_for_temporal_evidence(query: str) -> bool:
    normalized = normalize_text(query)
    markers = {
        "when", "before", "after", "first", "last", "latest", "recent",
        "timeline", "date", "time", "earlier", "later", "previous",
        "什么时候", "何时", "日期", "时间", "之前", "之后", "最早", "最后", "最近",
    }
    return any(marker in normalized for marker in markers)

