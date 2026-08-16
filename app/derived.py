from __future__ import annotations

import re
from dataclasses import dataclass

from .text import make_search_text, normalize_text


CLAUSE_BOUNDARY_RE = re.compile(r"\s+(?:and|but)\s+|\s*;\s*", re.IGNORECASE)

CANONICAL_CUE_GROUPS = (
    ({"alias", "codename", "code name"}, "alias codename code-name internal project name"),
    ({"recovery email"}, "recovery email contact address"),
    ({"backup code", "recovery code"}, "backup recovery code credential"),
    ({"emergency contact"}, "emergency contact person"),
)


@dataclass(frozen=True)
class AtomicExcerpt:
    ordinal: int
    start: int
    stop: int
    text: str
    search_text: str


def _canonical_cues(value: str) -> str:
    normalized = normalize_text(value)
    cues = [
        cue
        for markers, cue in CANONICAL_CUE_GROUPS
        if any(marker in normalized for marker in markers)
    ]
    if re.search(r"\b(delete|erase|forget|remove|revoke|suppress)\b", normalized):
        cues.append("delete deletion erase forget remove memory")
    return " ".join(cues)


def extract_atomic_excerpts(content: str) -> list[AtomicExcerpt]:
    """Return verbatim clause spans; never synthesize evidence text."""
    boundaries = list(CLAUSE_BOUNDARY_RE.finditer(content))
    ranges: list[tuple[int, int]] = []
    cursor = 0
    for boundary in boundaries:
        ranges.append((cursor, boundary.start()))
        cursor = boundary.end()
    ranges.append((cursor, len(content)))

    output: list[AtomicExcerpt] = []
    for start, stop in ranges:
        while start < stop and content[start].isspace():
            start += 1
        while stop > start and content[stop - 1].isspace():
            stop -= 1
        if stop <= start:
            continue
        text = content[start:stop]
        output.append(
            AtomicExcerpt(
                ordinal=len(output),
                start=start,
                stop=stop,
                text=text,
                search_text=make_search_text(text, _canonical_cues(text)),
            )
        )
    return output
