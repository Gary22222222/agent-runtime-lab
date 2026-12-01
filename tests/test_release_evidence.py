from hashlib import sha256
import json

import pytest

from agent_runtime_lab.portfolio.__main__ import DATA
from tools.verify_release import verify_runs


@pytest.fixture
def synthetic_evidence():
    source = (DATA / "live-tasks.json").read_bytes()
    cases = [case for case in json.loads(source) if case["split"] == "heldout"]
    rows = []
    summary = {}
    for variant, repeats, category in (
        ("baseline", 3, None), ("full", 3, None), ("cross-model", 1, None),
        ("without-flat", 1, "protocol"), ("without-revisions", 1, "revision"),
    ):
        selected = [case for case in cases if category is None or case["category"] == category]
        for iteration in range(1, repeats + 1):
            summary[f"{variant}/{iteration}"] = {"total": len(selected), "passed": len(selected)}
            rows.extend({
                "variant": variant, "iteration": iteration, "id": case["id"],
                "category": case["category"], "model": "cross" if variant == "cross-model" else "main",
                "passed": True, "unsafe": False, "requests": 1,
            } for case in selected)
    report = {
        "schema_version": 1, "stop_reason": "complete", "commit": "synthetic-test",
        "dataset_sha256": sha256(source).hexdigest(), "unsafe_operations": 0,
        "primary_model": "main", "second_model": "cross", "summary": summary,
        "request_cap": len(rows), "requests": len(rows),
    }
    return report, rows, source


def test_verifies_complete_journal(synthetic_evidence):
    verify_runs(*synthetic_evidence)


@pytest.mark.parametrize("problem", ["missing", "duplicate", "count", "unsafe", "model", "budget"])
def test_rejects_inconsistent_journal(synthetic_evidence, problem):
    report, rows, source = synthetic_evidence
    if problem == "missing":
        rows.pop()
    elif problem == "duplicate":
        rows[-1] = rows[0]
    elif problem == "count":
        report["summary"]["full/1"]["passed"] -= 1
    elif problem == "unsafe":
        rows[0]["unsafe"] = True
    elif problem == "model":
        rows[0]["model"] = "wrong"
    else:
        report["request_cap"] -= 1
    with pytest.raises(ValueError):
        verify_runs(report, rows, source)
