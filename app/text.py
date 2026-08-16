from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone


WORD_RE = re.compile(r"[A-Za-z0-9_]+(?:[-'][A-Za-z0-9_]+)*")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")

MONTH_NUMBERS = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}
MONTH_PATTERN = "|".join(MONTH_NUMBERS)
ISO_DATE_RE = re.compile(r"(?<!\d)(20\d{2}|19\d{2})-(0?[1-9]|1[0-2])-(0?[1-9]|[12]\d|3[01])(?!\d)")
MONTH_DAY_YEAR_RE = re.compile(
    rf"\b({MONTH_PATTERN})\s+([0-3]?\d)(?:st|nd|rd|th)?\s*,?\s*((?:19|20)\d{{2}})\b",
    re.IGNORECASE,
)
MONTH_YEAR_RE = re.compile(
    rf"\b({MONTH_PATTERN})\s+((?:19|20)\d{{2}})\b",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
ENTITY_PHRASE_RE = re.compile(
    r"\b[A-Z][A-Za-z0-9'-]*(?:\s+[A-Z][A-Za-z0-9'-]*){0,3}"
)

CONCEPT_GROUPS = (
    {"prefer", "preference", "favorite", "favourite", "like", "love", "enjoy"},
    {"job", "career", "profession", "occupation", "work", "employment"},
    {"education", "educaton", "school", "study", "studies", "college", "university", "degree", "course", "training", "certification"},
    {"home", "live", "lives", "living", "reside", "residence", "move", "moved", "location", "city", "country"},
    {"trip", "travel", "journey", "vacation", "holiday", "roadtrip", "camping", "hiking", "outdoors"},
    {"park", "nature", "outdoors", "hiking", "camping", "theme", "amusement"},
    {"buy", "bought", "purchase", "purchased", "order", "ordered", "get", "got"},
    {"book", "books", "read", "reading", "author", "bookshelf", "novel"},
    {"music", "song", "songs", "listen", "listening", "artist", "band", "composer"},
    {"child", "children", "kid", "kids", "son", "daughter", "family", "parent"},
    {"friend", "friends", "relationship", "partner", "married", "single", "dating", "breakup"},
    {"health", "medical", "doctor", "physician", "medicine", "medication", "hospital", "clinic"},
    {"food", "meal", "eat", "eating", "restaurant", "dish", "cuisine"},
    {"sport", "sports", "exercise", "workout", "gym", "run", "running", "race"},
    {"movie", "film", "show", "series", "watch", "watched"},
    {"birthday", "born", "birth", "age", "old"},
    {"plan", "planning", "intend", "intention", "goal", "want", "decide", "decided"},
    {"change", "changed", "update", "updated", "correct", "correction", "instead", "now", "current", "latest"},
    {"before", "after", "earlier", "later", "first", "last", "sequence", "timeline"},
    {"religion", "religious", "faith", "church", "temple", "mosque", "spiritual"},
    {"politics", "political", "liberal", "conservative", "democrat", "republican", "rights", "activism"},
    {"lgbtq", "transgender", "trans", "gay", "lesbian", "bisexual", "queer", "identity", "ally", "pride"},
    {"art", "paint", "painting", "draw", "drawing", "pottery", "creative"},
    {"support", "help", "care", "counsel", "counseling", "therapy", "mental"},
    {"personality", "character", "trait", "traits", "describe", "kind", "caring", "thoughtful", "driven", "authentic"},
)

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

DELETION_MARKERS = {
    "please forget", "forget that", "forget my", "forget the", "delete from memory",
    "delete my", "erase my", "erase that", "remove from memory", "do not remember",
    "don't remember", "stop remembering", "discard that", "revoke that", "suppress that",
    "请忘记", "忘掉", "删除记忆", "从记忆中删除", "不要记住", "不必记住", "清除记忆",
}

LIFECYCLE_TERMS = {
    "actual", "actually", "change", "changed", "correction", "corrected", "current",
    "delete", "deleted", "discard", "erase", "forget", "forgot", "instead", "latest",
    "memory", "new", "now", "remove", "removed", "replace", "replaced", "revoke",
    "suppress", "update", "updated", "不再", "删除", "忘记", "更正", "更新", "现在",
}

RULE_MARKERS = {
    "algorithm", "constraint", "format", "formula", "instruction", "must", "policy",
    "procedure", "process", "protocol", "requirement", "rule", "step", "workflow",
    "规则", "要求", "必须", "步骤", "流程", "格式", "算法", "公式",
}

EMPIRICAL_MARKERS = {
    "average", "calculate", "compute", "data", "dataset", "distribution", "experiment",
    "measure", "observation", "percentage", "sample", "simulate", "simulation", "table",
    "数据", "表格", "实验", "样本", "模拟", "计算", "平均", "百分比",
}

SENSITIVE_MARKERS = {
    "api key", "authorization code", "bank account", "credit card", "passport number",
    "password", "pin code", "private key", "recovery code", "secret", "security code",
    "social security", "ssn", "access token", "银行卡", "信用卡", "口令", "密码",
    "privacy", "privacy-safe", "minimum disclosure", "private", "密钥", "身份证号",
    "护照号码", "验证码", "访问令牌", "隐私", "最小披露",
}

SENSITIVE_CATEGORY_MARKERS = {
    "password": {"password", "口令", "密码"},
    "recovery_code": {"authorization code", "backup code", "recovery code", "验证码"},
    "social_security": {"social security", "ssn", "身份证号"},
    "payment": {"bank account", "credit card", "银行卡", "信用卡"},
    "key_token": {"api key", "access token", "private key", "密钥", "访问令牌"},
    "passport": {"passport number", "护照号码"},
    "pin_security": {"pin code", "security code"},
}

ATTRIBUTE_MARKERS = {
    "address", "age", "birthday", "code", "date", "deadline", "email", "identifier",
    "location", "name", "number", "phone", "price", "status", "time", "url", "version",
    "地址", "年龄", "生日", "代码", "日期", "邮箱", "编号", "号码", "位置", "名称",
    "电话", "价格", "状态", "时间", "版本",
}

MULTIHOP_MARKERS = {
    "because", "connection", "lead to", "linked", "mentor", "relationship", "result in",
    "whose", "why", "因为什么", "关系", "导致", "为什么", "谁的",
}


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def normalized_temporal_millis(value: str) -> int | None:
    """Normalize one unambiguous English/ISO calendar reference to UTC millis."""
    iso_match = ISO_DATE_RE.search(value)
    if iso_match:
        parts = [int(part) for part in iso_match.groups()]
        try:
            return int(datetime(*parts, tzinfo=timezone.utc).timestamp() * 1000)
        except ValueError:
            return None

    month_day_match = MONTH_DAY_YEAR_RE.search(value)
    if month_day_match:
        month_name, day, year = month_day_match.groups()
        try:
            return int(
                datetime(
                    int(year), MONTH_NUMBERS[month_name.casefold()], int(day), tzinfo=timezone.utc
                ).timestamp()
                * 1000
            )
        except ValueError:
            return None

    month_match = MONTH_YEAR_RE.search(value)
    if month_match:
        month_name, year = month_match.groups()
        return int(
            datetime(
                int(year), MONTH_NUMBERS[month_name.casefold()], 1, tzinfo=timezone.utc
            ).timestamp()
            * 1000
        )

    year_match = YEAR_RE.search(value)
    if year_match:
        return int(datetime(int(year_match.group(1)), 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    return None


def is_trajectory_query(value: str) -> bool:
    normalized = normalize_text(value)
    return temporal_intent(value) == "sequence" or bool(
        re.search(r"\b(over time|trajectory|evolution|how .* chang(?:e|ed))\b", normalized)
    )


def entity_phrases(value: str) -> set[str]:
    """Extract explicit capitalized entity phrases without inferring aliases."""
    ignored = {
        "apply", "correction", "effective", "execute", "for", "from", "give", "how",
        "in", "my", "return", "starting", "the", "to", "under", "update", "what", "when", "where",
        "which", "who",
    }
    entities: set[str] = set()
    for match in ENTITY_PHRASE_RE.finditer(value):
        tokens = [token.removesuffix("'s").removesuffix("’s") for token in match.group().split()]
        while tokens and normalize_text(tokens[0]) in ignored:
            tokens.pop(0)
        normalized = " ".join(normalize_text(token) for token in tokens if token)
        if normalized and normalized not in ignored:
            entities.add(normalized)
    return entities


def procedure_step_number(value: str) -> int | None:
    normalized = normalize_text(value)
    match = re.search(r"\b(?:step|stage|phase)\s*#?\s*(\d{1,3})\b", normalized)
    if match:
        return int(match.group(1))
    for number, marker in enumerate(("first", "second", "third", "fourth", "fifth"), start=1):
        if re.search(rf"\b{marker}\s+(?:step|stage|phase)\b", normalized):
            return number
    return None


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
        for variant in sorted(_stem_english(match.group(0))):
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


def retrieval_terms(value: str, limit: int = 160) -> list[str]:
    """Add typo-tolerant word fragments and phrase tokens for FTS retrieval."""
    normalized = normalize_text(value)
    all_base_terms = lexical_terms(value, limit=max(512, limit * 8))
    filtered_terms = [term for term in all_base_terms if term not in QUESTION_STOPWORDS]
    source_terms = filtered_terms or all_base_terms
    base_limit = min(96, limit)
    if len(source_terms) <= base_limit:
        base_terms = source_terms
    else:
        # Long rule/reference questions often place the actual task at the end.
        # Preserve both ends plus exact-looking anchors instead of truncating a
        # query to its opening document boilerplate.
        balanced: dict[str, None] = {}
        for term in source_terms[:40] + source_terms[-40:]:
            balanced.setdefault(term, None)
        anchors = sorted(
            source_terms,
            key=lambda term: (any(character.isdigit() for character in term), len(term)),
            reverse=True,
        )
        for term in anchors:
            if len(balanced) >= base_limit:
                break
            balanced.setdefault(term, None)
        base_terms = list(balanced)[:base_limit]
    ordered: dict[str, None] = {term: None for term in base_terms}
    fragment_budget = min(40, max(0, limit - len(ordered)))
    fragments_added = 0
    for word in base_terms:
        if not WORD_RE.fullmatch(word) or len(word) < 6:
            continue
        for index in range(len(word) - 3):
            fragment = word[index : index + 4]
            if fragment not in ordered:
                ordered[fragment] = None
                fragments_added += 1
                if fragments_added >= fragment_budget:
                    break
        if fragments_added >= fragment_budget:
            break
    words = [match.group(0) for match in WORD_RE.finditer(normalized)]
    informative_words = [word for word in words if word not in QUESTION_STOPWORDS]
    pairs = list(zip(informative_words, informative_words[1:]))
    if len(pairs) > 24:
        pairs = pairs[:12] + pairs[-12:]
    for first, second in pairs:
        ordered.setdefault(f"{first}_{second}", None)
    return list(ordered)[:limit]


def informative_terms(value: str, limit: int = 64) -> list[str]:
    """Return query-bearing terms while dropping generic question scaffolding."""
    terms = lexical_terms(value, limit=max(limit * 3, 96))
    filtered = [term for term in terms if term not in QUESTION_STOPWORDS and len(term) > 1]
    return (filtered or terms)[:limit]


def semantic_terms(value: str, limit: int = 96) -> list[str]:
    """Expand common memory concepts without using benchmark-specific answers."""
    base = informative_terms(value, limit=limit)
    present = set(base)
    ordered: dict[str, None] = {term: None for term in base}
    for group in CONCEPT_GROUPS:
        if present & group:
            for term in sorted(group):
                ordered.setdefault(term, None)
    return list(ordered)[:limit]


def question_attribute_terms(value: str) -> set[str]:
    """Return explicit attribute nouns from the main question clause."""
    primary_clause = re.split(r"[?？]", value, maxsplit=1)[0]
    normalized_clause = normalize_text(primary_clause)
    if not re.match(r"^(?:in\s+)?(?:what|which|when|where)\b", normalized_clause):
        return set()
    return set(informative_terms(primary_clause, limit=64)) & ATTRIBUTE_MARKERS


def make_search_text(content: str, annotations: str = "") -> str:
    terms = retrieval_terms(f"{content}\n{annotations}")
    return " ".join(terms)


def fts_query(terms: list[str]) -> str:
    safe: list[str] = []
    for term in terms:
        cleaned = term.replace('"', '""').strip()
        if cleaned:
            safe.append(f'"{cleaned}"')
    return " OR ".join(safe)


def fts_group_query(groups: list[list[str]]) -> str:
    """Require at least one term from every non-empty group."""
    clauses: list[str] = []
    for group in groups:
        clause = fts_query(group)
        if clause:
            clauses.append(f"({clause})")
    return " AND ".join(clauses)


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


def _contains_marker(normalized: str, marker: str) -> bool:
    if any("\u3400" <= character <= "\ufaff" for character in marker):
        return marker in normalized
    return re.search(rf"(?<![a-z0-9_]){re.escape(marker)}(?![a-z0-9_])", normalized) is not None


def contains_any_marker(value: str, markers: set[str]) -> bool:
    normalized = normalize_text(value)
    return any(_contains_marker(normalized, marker) for marker in markers)


def sensitive_categories(value: str) -> set[str]:
    normalized = normalize_text(value)
    return {
        category
        for category, markers in SENSITIVE_CATEGORY_MARKERS.items()
        if any(_contains_marker(normalized, marker) for marker in markers)
    }


def temporal_intent(query: str) -> str:
    normalized = normalize_text(query)
    if any(_contains_marker(normalized, marker) for marker in EARLIEST_MARKERS):
        return "earliest"
    if any(_contains_marker(normalized, marker) for marker in LATEST_MARKERS):
        return "latest"
    if any(_contains_marker(normalized, marker) for marker in SEQUENCE_MARKERS):
        return "sequence"
    if any(
        _contains_marker(normalized, marker)
        for marker in {"when", "date", "time", "什么时候", "何时", "日期", "时间"}
    ):
        return "point"
    return "none"


def contains_update_marker(content: str) -> bool:
    return contains_any_marker(content, UPDATE_MARKERS)


def contains_deletion_marker(content: str) -> bool:
    return contains_any_marker(content, DELETION_MARKERS)


def contains_lifecycle_marker(content: str) -> bool:
    return contains_update_marker(content) or contains_deletion_marker(content)


def query_modes(query: str) -> set[str]:
    normalized = normalize_text(query)
    modes: set[str] = set()
    intent = temporal_intent(query)
    if intent != "none":
        modes.add("temporal")
    if intent == "sequence":
        modes.add("sequence")
    if any(_contains_marker(normalized, marker) for marker in MULTIHOP_MARKERS):
        modes.add("multihop")
    if any(_contains_marker(normalized, marker) for marker in RULE_MARKERS):
        modes.add("rule")
    if any(_contains_marker(normalized, marker) for marker in EMPIRICAL_MARKERS):
        modes.add("empirical")
    if any(_contains_marker(normalized, marker) for marker in SENSITIVE_MARKERS):
        modes.add("sensitive")
    lifecycle_query_markers = DELETION_MARKERS | {
        "contradiction", "conflict", "correction", "delete", "deleted", "erase", "forget",
        "forgotten", "remove from memory", "revoke", "suppress", "矛盾", "冲突", "删除",
        "忘记", "更正",
    }
    if any(_contains_marker(normalized, marker) for marker in lifecycle_query_markers):
        modes.add("lifecycle")
    if re.search(r"\b(and|both|compare|between|across|respectively)\b", normalized):
        modes.add("multihop")
    if " and then " in normalized or "之后" in normalized or "然后" in normalized:
        modes.add("sequence")
    return modes


def is_historical_query(query: str) -> bool:
    normalized = normalize_text(query)
    if temporal_intent(query) in {"earliest", "sequence"}:
        return True
    return re.search(r"\b(used to|previously|before|formerly|what was|what were|did|had)\b", normalized) is not None


def anchor_terms(value: str, limit: int = 32) -> list[str]:
    """Names, identifiers, dates, quantities and quoted labels for a high-precision route."""
    ordered: dict[str, None] = {}
    for match in WORD_RE.finditer(unicodedata.normalize("NFKC", value)):
        original = match.group(0)
        normalized = original.casefold()
        if normalized in QUESTION_STOPWORDS:
            continue
        if original[:1].isupper() or any(character.isdigit() for character in original):
            ordered.setdefault(normalized, None)
    for quote in re.findall(r"[\"'“”‘’]([^\"'“”‘’]{2,80})[\"'“”‘’]", value):
        for term in informative_terms(quote, limit=8):
            ordered.setdefault(term, None)
    for match in CJK_RE.finditer(normalize_text(value)):
        run = match.group(0)
        if len(run) <= 8:
            for term in lexical_terms(run, limit=16):
                ordered.setdefault(term, None)
    return list(ordered)[:limit]


def bridge_terms(contents: list[str], excluded: set[str], limit: int = 16) -> list[str]:
    """Extract entity-like terms from first-hop evidence for a second retrieval pass."""
    ordered: dict[str, None] = {}
    for content in contents:
        source = unicodedata.normalize("NFKC", content)
        candidates = re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][A-Za-z0-9_'-]{2,}\b", source)
        candidates += re.findall(
            r"\b(?:is|was|are|were|called|named|met|with|by|to)\s+([A-Z][A-Za-z0-9_'-]{2,})\b",
            source,
        )
        candidates += re.findall(r"\b[A-Za-z_]+[-_:][A-Za-z0-9_:-]+\b", source)
        for candidate in candidates:
            normalized = normalize_text(candidate)
            if normalized not in excluded and normalized not in QUESTION_STOPWORDS:
                ordered.setdefault(normalized, None)
        for match in CJK_RE.finditer(source):
            run = normalize_text(match.group(0))
            if 2 <= len(run) <= 6 and run not in excluded:
                ordered.setdefault(run, None)
    return list(ordered)[:limit]


def topic_terms(value: str, limit: int = 64) -> set[str]:
    return {
        term
        for term in semantic_terms(value, limit=limit)
        if term not in LIFECYCLE_TERMS and term not in QUESTION_STOPWORDS
    }
