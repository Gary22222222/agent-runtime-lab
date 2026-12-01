"""Public extension smoke checks and contract regressions."""

import json
from pathlib import Path

import pytest

from agent_runtime_lab.live import live_evaluate
from agent_runtime_lab.llm import BudgetExceeded, CallBudget, ChatModel
from agent_runtime_lab.portfolio.__main__ import DATA
from agent_runtime_lab.portfolio.evaluate import evaluate
from agent_runtime_lab.portfolio.replay import replay
from agent_runtime_lab.portfolio.trace import Trace


@pytest.mark.parametrize("fixture", sorted(DATA.glob("replay-*.json")), ids=lambda p: p.stem)
def test_playback(fixture, monkeypatch):
    def forbid(*args, **kwargs):
        pytest.fail("Replay attempted network or a real command")

    monkeypatch.setattr("socket.create_connection", forbid)
    monkeypatch.setattr("subprocess.Popen", forbid)
    trace = Trace(fixture.stem)
    assert replay(fixture, trace).status == "done"
    assert trace.events[-1]["kind"] == "finish"


@pytest.mark.parametrize("change", ["args", "order", "answer"])
def test_replay_drift(tmp_path, change):
    sample = json.loads((DATA / "replay-revision.json").read_text(encoding="utf-8"))
    if change == "args":
        sample["observations"][0]["args"]["doc_id"] = "different"
    elif change == "order":
        sample["observations"].reverse()
    else:
        sample["expected"]["answer"] = "wrong"
    path = tmp_path / "sample.json"
    path.write_text(json.dumps(sample), encoding="utf-8")
    with pytest.raises(ValueError, match="mismatch|diverged"):
        replay(path, Trace("changed"))


def test_evaluation_coverage(tmp_path):
    result = evaluate(DATA / "tasks.json", tmp_path, "all")
    assert result["overall_enabled"]["passed"] == result["overall_enabled"]["total"] == 30
    assert len(result["tasks"]) == 42
    assert all((tmp_path / row["trace"]).exists() for row in result["tasks"])


def test_live_suite_split_and_cap():
    fixtures = json.loads((DATA / "live-tasks.json").read_text(encoding="utf-8"))
    assert len({item["id"] for item in fixtures}) == 60
    for split in ("dev", "heldout"):
        assert sum(item["split"] == split for item in fixtures) == 30
    budget = CallBudget(1)
    budget.take()
    with pytest.raises(BudgetExceeded):
        budget.take()
    assert budget.calls == 1


def test_live_journals_completed_cases_when_budget_expires(tmp_path, monkeypatch):
    class StubModel:
        def __init__(self, endpoint, key, model, budget):
            self.budget = budget

        def __call__(self, messages):
            self.budget.take()
            return "I cannot answer this synthetic prompt."

    monkeypatch.setenv("AGENT_LAB_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("AGENT_LAB_API_KEY", "synthetic-test-value")
    monkeypatch.setattr("agent_runtime_lab.live.ChatModel", StubModel)
    report = live_evaluate(DATA / "live-tasks.json", tmp_path, "stub", 2, smoke=True)
    assert report["stop_reason"] == "BudgetExceeded"
    assert report["requests"] == 2
    rows = (tmp_path / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    # The remaining request starts the next case but cannot finish it.
    assert len(rows) == 1
    assert all((tmp_path / json.loads(row)["trace"]).exists() for row in rows)


@pytest.mark.parametrize("endpoint", ["http://example.invalid", "https://user@example.invalid", "https://"])
def test_rejects_unapproved_endpoint_shapes(endpoint):
    with pytest.raises(ValueError, match="HTTPS"):
        ChatModel(endpoint, "synthetic-test-value", "stub", CallBudget(1))
