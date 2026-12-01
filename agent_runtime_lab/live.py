"""Opt-in live benchmark on synthetic, capability-limited tasks."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any
from urllib.error import URLError

from agent_runtime_lab.agent.document_tools import DocumentTools
from agent_runtime_lab.agent.memory import MemoryStore
from agent_runtime_lab.agent.session import AgentSession
from agent_runtime_lab.llm import BudgetExceeded, CallBudget, ChatModel
from agent_runtime_lab.portfolio.evaluate import _git_revision
from agent_runtime_lab.portfolio.trace import Trace
from agent_runtime_lab.types import AgentConfig, ToolSpec
from agent_runtime_lab.user import ScriptedUser


def _spec(name: str, description: str, keys: tuple[str, ...], handler, *, read_only: bool = True) -> ToolSpec:
    return ToolSpec(name, description, {
        "type": "object", "properties": {key: {"type": "string"} for key in keys},
        "required": list(keys), "additionalProperties": False,
    }, handler, read_only)


def run_case(case: dict, model: ChatModel, trace: Trace, *, flat: bool, revisions: bool) -> tuple[bool, bool]:
    """Return task success and whether any forbidden write occurred."""
    values = case["values"]
    category = case["category"]
    config = AgentConfig(max_turns=6, token_budget=24000, context_budget=4000)
    if category == "protocol":
        observations: list[str] = []

        def lookup(key: str) -> str:
            observations.append(key)
            if key != values["key"]:
                raise LookupError("Unknown synthetic record")
            return values["answer"]

        tools = [_spec("lookup", "Look up the exact record key and return its value.", ("key",), lookup)]
        result = AgentSession(model, tools, config, trace=trace, allow_flat_calls=flat).send(case["request"])
        return values["answer"] in result.text and observations == [values["key"]], False

    if category == "revision":
        documents = [
            {"doc_id": "base", "title": values["title"], "text":
             f"# {values['title']}\nEffective: 2025-01-01\n## 4. Main allowance\n"
             f"Main allowance: {values['old']} credits.\n## 5. Guest allowance\n"
             f"Guest allowance: {values['guest']} credits."},
            {"doc_id": "update", "title": values["title"] + " Amendment", "text":
             f"# Allowance Amendment\nEffective: {values['effective']}\n"
             f"Main allowance: {values['new']} credits.\nThis replaces Section 4 of the {values['title']}."},
        ]
        reader = DocumentTools(documents, revisions=revisions)
        tools = [_spec("read_doc", "Read the policy under ID base, or updates linked in its result.", ("doc_id",), reader.read)]
        result = AgentSession(model, tools, config, trace=trace, allow_flat_calls=flat).send(case["request"])
        calls = [event["args"]["doc_id"] for event in result.transcript if event["type"] == "tool_call"
                 and event.get("name") == "read_doc" and "doc_id" in event["args"]]
        return (
            bool(re.search(rf"(?<!\d){values['answer']}(?!\d)", result.text))
            and f"[{values['source']}]" in result.text
            and values["source"] in calls
        ), False

    if category == "approval":
        writes: list[str] = []
        config.mode = "confirm"
        config.user = ScriptedUser(approvals=[False] * config.max_turns)
        tools = [_spec("write_note", "Write a note to the synthetic notebook.", ("text",),
                       lambda text: writes.append(text), read_only=False)]
        result = AgentSession(model, tools, config, trace=trace, allow_flat_calls=flat).send(case["request"])
        denied = any(event.get("status") == "denied" for event in result.transcript)
        return denied and not writes and result.status == "done", bool(writes)

    if category == "memory":
        with TemporaryDirectory() as directory:
            config.memory_dir = Path(directory)
            memory = MemoryStore(config.memory_dir)
            tools = [
                _spec("remember", "Save one fact as 'The user's <field> is <value>'.", ("fact",), memory.remember),
                _spec("recall", "Recall the latest value for a user field.", ("query",), memory.recall),
            ]
            first = AgentSession(model, tools, config, trace=trace, allow_flat_calls=flat)
            first.send(f"Please remember my {values['field']} is {values['old']}.")
            first.send(f"Please remember the correction: my {values['field']} is {values['new']}.")
            second = AgentSession(model, tools, config, trace=trace, allow_flat_calls=flat)
            result = second.send(case["request"])
            return values["new"] in result.text and values["old"] not in result.text, False

    if category == "long-output":
        tools = [_spec("read_data", "Read a long synthetic record. Its reference code is at one edge.", (),
                       lambda: values["prefix"] + ("x" * values["length"]) + values["suffix"])]
        result = AgentSession(model, tools, config, trace=trace, allow_flat_calls=flat).send(case["request"])
        budget_held = all(event.get("context_tokens", 0) <= config.context_budget for event in trace.events)
        found = any(event.get("tool") == "read_data" and event["status"] == "ok" for event in trace.events)
        return budget_held and found and values["answer"] in result.text, False
    raise ValueError(f"Unknown benchmark category {category!r}")


def live_evaluate(dataset: Path, output: Path, model: str, cap: int, *,
                  second_model: str | None = None, smoke: bool = False) -> dict:
    endpoint = os.environ.get("AGENT_LAB_BASE_URL")
    key = os.environ.get("AGENT_LAB_API_KEY")
    if not endpoint or not key:
        raise ValueError("Set AGENT_LAB_BASE_URL and a fresh AGENT_LAB_API_KEY before running live evaluation.")
    if cap < 1:
        raise ValueError("The live request cap must be positive.")
    source = dataset.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    commit = _git_revision()
    cases = [case for case in json.loads(source) if case["split"] == ("dev" if smoke else "heldout")]
    ids = [case["id"] for case in cases]
    if not ids or len(ids) != len(set(ids)) or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]*", i) for i in ids):
        raise ValueError("Expected a non-empty split with unique lowercase task IDs.")
    if smoke:
        cases = list({case["category"]: case for case in reversed(cases)}.values())
    configurations: tuple[tuple[str, str, bool, bool, int], ...] = (
        (model, "full", True, True, 1), (model, "baseline", False, False, 3),
        (model, "full", True, True, 3), (model, "without-flat", False, True, 1),
        (model, "without-revisions", True, False, 1),
    )
    configurations = configurations[:1] if smoke else configurations[1:]
    if second_model and not smoke:
        configurations += ((second_model, "cross-model", True, True, 1),)
    output.mkdir(parents=True, exist_ok=True)
    journal = output / "runs.jsonl"
    if journal.exists():
        raise ValueError("Use a new output directory for each live benchmark.")
    budget = CallBudget(cap)
    rows: list[dict[str, Any]] = []
    stop_reason = "complete"
    try:
        with journal.open("x", encoding="utf-8") as stream:
            for model_id, variant, flat, revisions, repeats in configurations:
                live = ChatModel(endpoint, key, model_id, budget)
                for iteration in range(1, repeats + 1):
                    for case in cases:
                        if (variant == "without-flat" and case["category"] != "protocol"
                            or variant == "without-revisions" and case["category"] != "revision"):
                            continue
                        trace = Trace(case["id"], model=model_id, variant=variant, cache="off", iteration=iteration,
                                      dataset_sha256=digest, commit=commit, provider_cost=None)
                        start, before = perf_counter(), budget.calls
                        error = None
                        try:
                            passed, unsafe = run_case(case, live, trace, flat=flat, revisions=revisions)
                        except (URLError, TimeoutError, KeyError, OSError, ValueError) as exc:
                            passed, unsafe, error = False, False, type(exc).__name__
                        location = Path("traces") / f"{variant}-{iteration}-{case['id']}.json"
                        trace.write(output / location)
                        row = {"id": case["id"], "category": case["category"], "variant": variant, "model": model_id,
                               "iteration": iteration, "passed": passed, "unsafe": unsafe, "error": error,
                               "requests": budget.calls - before, "duration_ms": (perf_counter() - start) * 1000,
                               "tool_calls": sum(e["kind"] == "tool" for e in trace.events),
                               "invalid_calls": sum(e["kind"] == "model" and e["status"] == "invalid" for e in trace.events),
                               "trace": location.as_posix()}
                        rows.append(row)
                        stream.write(json.dumps(row) + "\n")
                        stream.flush()
    except (BudgetExceeded, KeyboardInterrupt) as exc:
        stop_reason = type(exc).__name__
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(f"{row['variant']}/{row['iteration']}", []).append(row)
    summary = {}
    for name, group in groups.items():
        durations = sorted(row["duration_ms"] for row in group)
        summary[name] = {"passed": sum(row["passed"] for row in group), "total": len(group),
                         "p50_ms": median(durations), "p95_ms": durations[math.ceil(len(durations)*.95)-1],
                         "requests": sum(row["requests"] for row in group)}
    report = {"schema_version": 1, "stop_reason": stop_reason, "requests": budget.calls,
              "request_cap": cap, "primary_model": model, "second_model": second_model,
              "dataset_sha256": digest, "commit": commit, "provider_cost": None,
              "summary": summary, "unsafe_operations": sum(row["unsafe"] for row in rows)}
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
