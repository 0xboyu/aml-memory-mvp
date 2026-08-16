#!/usr/bin/env python3
"""Run fixed, interpretable capability diagnostics against the memory service.

The cases are synthetic and deliberately small. Expected evidence is used only
after Search returns; it is never available to indexing, candidate generation,
or ranking. This makes the harness useful for paired architecture experiments,
not as a substitute for public end-to-end benchmarks.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings
from app.schemas import AddRequest, MemoryMessage, SearchRequest
from app.service import MemoryService


def contains(text: str, fragment: str) -> bool:
    return fragment.casefold() in text.casefold()


def evaluate_expectation(case: dict, contents: list[str]) -> tuple[bool, list[str]]:
    expectation = case["expect"]
    joined = "\n".join(contents)
    top = contents[0] if contents else ""
    failures: list[str] = []

    if expectation.get("empty") is True and contents:
        failures.append(f"expected empty result, received {len(contents)} block(s)")
    if expectation.get("empty") is False and not contents:
        failures.append("expected non-empty result")
    for fragment in expectation.get("include", []):
        if not contains(joined, fragment):
            failures.append(f"missing evidence: {fragment!r}")
    for fragment in expectation.get("exclude", []):
        if contains(joined, fragment):
            failures.append(f"forbidden evidence returned: {fragment!r}")
    for fragment in expectation.get("top1_include", []):
        if not contains(top, fragment):
            failures.append(f"top-1 missing: {fragment!r}")
    for fragment in expectation.get("top1_exclude", []):
        if contains(top, fragment):
            failures.append(f"top-1 contains forbidden evidence: {fragment!r}")
    for ordered_fragments in expectation.get("ordered", []):
        cursor = -1
        for fragment in ordered_fragments:
            position = joined.casefold().find(fragment.casefold(), cursor + 1)
            if position < 0:
                failures.append(f"ordered evidence missing: {fragment!r}")
                break
            if position < cursor:
                failures.append(f"evidence out of order: {ordered_fragments!r}")
                break
            cursor = position
    maximum_items = expectation.get("max_items")
    if maximum_items is not None and len(contents) > int(maximum_items):
        failures.append(f"expected at most {maximum_items} blocks, received {len(contents)}")
    return not failures, failures


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def summarize(results: list[dict], key: str) -> dict[str, dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for result in results:
        values = result.get(key)
        if isinstance(values, list):
            for value in values:
                grouped[str(value)].append(result)
        else:
            grouped[str(values)].append(result)
    return {
        name: {
            "cases": len(items),
            "passed": sum(1 for item in items if item["passed"]),
            "pass_rate": round(sum(1 for item in items if item["passed"]) / len(items), 4),
        }
        for name, items in sorted(grouped.items())
    }


def evaluate(args: argparse.Namespace) -> dict:
    cases = json.loads(args.cases.read_text())
    results: list[dict] = []
    add_latencies: list[float] = []
    search_latencies: list[float] = []

    with tempfile.TemporaryDirectory(prefix="aml-capability-") as temp_dir:
        settings = Settings(
            database_path=Path(temp_dir) / "memory.db",
            api_key=None,
            llm_mode="off",
            openai_api_key=None,
            openai_base_url="https://api.openai.com/v1",
            openai_model="gpt-4o-mini",
            openai_timeout_seconds=1,
            candidate_limit=args.candidate_limit,
            dense_mode=args.dense_mode,
            dense_cache_dir=args.dense_cache_dir,
            evidence_gate=args.evidence_gate,
            temporal_state_mode=args.temporal_state_mode,
            derived_memory_mode=args.derived_memory_mode,
            path_validation_mode=args.path_validation_mode,
            procedural_mode=args.procedural_mode,
            capability_router_mode=args.capability_router_mode,
            active_search_mode=args.active_search_mode,
        )
        service = MemoryService(settings)
        service.initialize()

        for case_index, case in enumerate(cases):
            primary_user = f"diag:{case['id']}"
            case_add_ms = 0.0
            for session_index, session in enumerate(case["sessions"]):
                session_user = (
                    f"{primary_user}:other"
                    if session.get("scope") == "other_user"
                    else primary_user
                )
                started = time.perf_counter()
                service.add(
                    AddRequest(
                        request_id=f"diag:{case_index}:{session_index}",
                        messages=[MemoryMessage(**message) for message in session["messages"]],
                        user_id=session_user,
                        session_id=f"{primary_user}:{session['id']}",
                    )
                )
                elapsed = (time.perf_counter() - started) * 1000
                case_add_ms += elapsed
                add_latencies.append(elapsed)

            started = time.perf_counter()
            items = service.search(
                SearchRequest(
                    query=case["query"],
                    options=case.get("options"),
                    user_id=primary_user,
                    top_k=int(case.get("top_k", 5)),
                )
            )
            search_ms = (time.perf_counter() - started) * 1000
            search_latencies.append(search_ms)
            contents = [item.content for item in items]
            passed, failures = evaluate_expectation(case, contents)
            results.append(
                {
                    "id": case["id"],
                    "capability": case["capability"],
                    "hypotheses": case.get("hypotheses", []),
                    "description": case["description"],
                    "passed": passed,
                    "failures": failures,
                    "result_blocks": len(items),
                    "add_ms": round(case_add_ms, 3),
                    "search_ms": round(search_ms, 3),
                    "evidence_preview": [content[:500] for content in contents[:3]],
                }
            )

    passed = sum(1 for result in results if result["passed"])
    report = {
        "schema_version": 1,
        "variant": args.variant,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "configuration": {
            "dense_mode": args.dense_mode,
            "candidate_limit": args.candidate_limit,
            "llm_mode": "off",
            "evidence_gate": args.evidence_gate,
            "temporal_state_mode": args.temporal_state_mode,
            "derived_memory_mode": args.derived_memory_mode,
            "path_validation_mode": args.path_validation_mode,
            "procedural_mode": args.procedural_mode,
            "capability_router_mode": args.capability_router_mode,
            "active_search_mode": args.active_search_mode,
            "cases": str(args.cases),
        },
        "summary": {
            "cases": len(results),
            "passed": passed,
            "pass_rate": round(passed / len(results), 4),
            "add_ms_mean_per_session": round(statistics.fmean(add_latencies), 3),
            "add_ms_p95_per_session": round(percentile(add_latencies, 0.95), 3),
            "add_ms_max_per_session": round(max(add_latencies), 3),
            "search_ms_mean": round(statistics.fmean(search_latencies), 3),
            "search_ms_p95": round(percentile(search_latencies, 0.95), 3),
            "search_ms_max": round(max(search_latencies), 3),
        },
        "by_capability": summarize(results, "capability"),
        "by_hypothesis": summarize(results, "hypotheses"),
        "results": results,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases",
        type=Path,
        default=Path("experiments/capability_cases.json"),
    )
    parser.add_argument("--variant", default="v0.4")
    parser.add_argument("--dense-mode", choices=("off", "best_effort", "required"), default="off")
    parser.add_argument("--dense-cache-dir", type=Path, default=Path("data/fastembed-cache"))
    parser.add_argument("--candidate-limit", type=int, default=400)
    parser.add_argument(
        "--evidence-gate",
        choices=("off", "attribute", "dense_floor", "disclosure", "deterministic"),
        default="off",
    )
    parser.add_argument(
        "--temporal-state-mode",
        choices=("off", "effective", "chronology", "state", "deterministic"),
        default="off",
    )
    parser.add_argument(
        "--derived-memory-mode",
        choices=("off", "index", "projection", "deterministic"),
        default="off",
    )
    parser.add_argument(
        "--path-validation-mode",
        choices=("off", "connectivity", "adjacency", "deterministic"),
        default="off",
    )
    parser.add_argument(
        "--procedural-mode",
        choices=("off", "scope", "ordering", "deterministic"),
        default="off",
    )
    parser.add_argument(
        "--capability-router-mode",
        choices=("off", "deterministic"),
        default="off",
    )
    parser.add_argument(
        "--active-search-mode",
        choices=("off", "one", "deterministic"),
        default="off",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(args)
    print(json.dumps({
        "variant": report["variant"],
        "summary": report["summary"],
        "by_capability": report["by_capability"],
        "failed": [item["id"] for item in report["results"] if not item["passed"]],
    }, indent=2))


if __name__ == "__main__":
    main()
