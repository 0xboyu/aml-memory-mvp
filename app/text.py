from __future__ import annotations

import re
import unicodedata


WORD_RE = re.compile(r"[A-Za-z0-9_]+(?:[-'][A-Za-z0-9_]+)*")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")

QUESTION_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does",
    "for", "from", "had", "has", "have", "how", "i", "in", "is", "it", "me",
    "my", "of", "on", "or", "that", "the", "their", "them", "they", "this", "to",
    "was", "were", "what", "when", "where", "which", "who", "why", "with", "would",
    "什么", "哪个", "哪些", "怎么", "如何", "是否", "我的", "他的", "她的", "他们",
    "这个", "那个", "我们", "你们", "多少", "为何", "为什么",
}

LATEST_MARKERS = {
    "latest", "last", "recent", "current", "currently", "now", "newest", "final",
    "most recent", "up to date", "as of", "最近", "最新", "最后", "当前", "现在", "最终",
}
EARLIEST_MARKERS = {
    "first", "earliest", "initial", "originally", "at first", "最早", "首先", "第一次", "起初", "原先",
}
SEQUENCE_MARKERS = {
    "before", "after", "earlier", "later", "timeline", "sequence", "order", "previous",
    "next", "subsequent", "之前", "之后", "此前", "后来", "时间线", "顺序", "先后",
}
UPDATE_MARKERS = {
    "actually", "instead", "changed", "updated", "correction", "corrected", "no longer",
    "rather than", "now", "currently", "其实", "改成", "改为", "更正", "更新", "不再", "现在",
    "而不是", "后来",
}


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


def informative_terms(value: str, limit: int = 64) -> list[str]:
    """Return query-bearing terms while dropping generic question scaffolding."""
    terms = lexical_terms(value, limit=max(limit * 3, 96))
    filtered = [term for term in terms if term not in QUESTION_STOPWORDS and len(term) > 1]
    return (filtered or terms)[:limit]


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


def exact_anchor_score(query: str, content: str) -> float:
    """Reward exact names, identifiers, quantities, and dates without guessing semantics."""
    query_anchors = {
        term for term in informative_terms(query, limit=64)
        if any(character.isdigit() for character in term) or len(term) >= 5
    }
    if not query_anchors:
        return 0.0
    content_terms = set(lexical_terms(content, limit=512))
    return len(query_anchors & content_terms) / len(query_anchors)


def temporal_intent(query: str) -> str:
    normalized = normalize_text(query)
    if any(marker in normalized for marker in EARLIEST_MARKERS):
        return "earliest"
    if any(marker in normalized for marker in LATEST_MARKERS):
        return "latest"
    if any(marker in normalized for marker in SEQUENCE_MARKERS):
        return "sequence"
    if any(marker in normalized for marker in {"when", "date", "time", "什么时候", "何时", "日期", "时间"}):
        return "point"
    return "none"


def contains_update_marker(content: str) -> bool:
    normalized = normalize_text(content)
    return any(marker in normalized for marker in UPDATE_MARKERS)
