import json
from pathlib import Path

from scripts.eval_capability_diagnostics import evaluate_expectation


def test_expectation_checks_inclusion_exclusion_and_order() -> None:
    case = {
        "expect": {
            "include": ["alpha", "gamma"],
            "exclude": ["secret"],
            "top1_include": ["alpha"],
            "ordered": [["alpha", "gamma"]],
        }
    }
    passed, failures = evaluate_expectation(case, ["alpha evidence", "gamma evidence"])
    assert passed is True
    assert failures == []


def test_expectation_rejects_unsupported_or_leaking_result() -> None:
    case = {"expect": {"empty": True}}
    passed, failures = evaluate_expectation(case, ["unrelated secret"])
    assert passed is False
    assert failures == ["expected empty result, received 1 block(s)"]


def test_capability_cases_have_unique_ids_and_registered_hypotheses() -> None:
    root = Path(__file__).resolve().parents[1]
    cases = json.loads((root / "experiments/capability_cases.json").read_text())
    registry = json.loads((root / "experiments/registry.json").read_text())
    ids = [case["id"] for case in cases]
    registered = {experiment["id"] for experiment in registry["experiments"]}
    assert len(ids) == len(set(ids))
    assert all(case["hypotheses"] for case in cases)
    assert all(set(case["hypotheses"]) <= registered for case in cases)
