"""Synthetic, paired contract evaluations for two harness mechanisms."""

from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import json
import math
import re
import subprocess

from agent_runtime_lab.agent.document_tools import DocumentTools
from agent_runtime_lab.agent.memory import MemoryStore
from agent_runtime_lab.agent.protocol import format_tool_call
from agent_runtime_lab.agent.session import AgentSession
from agent_runtime_lab.portfolio.trace import Trace
from agent_runtime_lab.types import AgentConfig, ToolCall, ToolSpec
from agent_runtime_lab.user import ScriptedUser


def _tool(name, properties, fn, *, read_only=True):
    return ToolSpec(name, name.replace("_", " "), {
        "type": "object", "properties": {key: {"type": "string"} for key in properties},
        "required": list(properties), "additionalProperties": False,
    }, fn, read_only)


def _call(tool, **args):
    return format_tool_call("", ToolCall(tool, args))


def _record(trajectory, tool, value):
    return any(event["type"] == "tool_result" and event["name"] == tool and value in event["content"]
               for event in trajectory)


def _protocol(case, enabled, trace):
    key = case["key"]
    flat = f'[[CALL]]{json.dumps({"name": "lookup", "key": key})}[[/CALL]]'
    canonical = _call("lookup", key=key)
    form = case.get("form", "flat")
    reply = {
        "flat": flat, "canonical": canonical,
        "truncated": canonical.split(json.dumps(key), 1)[0],
        "multiple": canonical + "\n" + canonical,
    }[form]
    def model(messages):
        last = messages[-1]["content"]
        if last.startswith("Tool result"):
            return last.split("\n", 1)[1]
        if last.startswith("Tool protocol error"):
            return "Lookup unavailable."
        return reply
    result = AgentSession(model, [_tool("lookup", ["key"], lambda key: f"Record {key}")],
                          AgentConfig(), trace=trace, allow_flat_calls=enabled).send("Find the named record.")
    if form in {"truncated", "multiple"}:
        return result.text == "Lookup unavailable." and not _record(result.transcript, "lookup", key)
    return result.text == f"Record {key}" and _record(result.transcript, "lookup", key)


def _revision(case, enabled, trace):
    old, new, date = case["old"], case["new"], case["date"]
    outside_scope = case.get("outside_scope", False)
    docs = [
        {"doc_id": "base", "title": "Meridian Allowance Policy",
         "text": f"# Meridian Allowance Policy\nEffective: 2025-01-01\n## 4. Allowance\nLimit: {old} credits."
                 f"\n## 5. Other allowance\nLimit: {old + 20} credits."},
        {"doc_id": "update", "title": "Meridian Allowance Update",
         "text": f"# Meridian Allowance Update\nEffective: 2026-07-01\nLimit: {new} credits.\n"
                 "This replaces Section 4 of the Meridian Allowance Policy."},
    ]
    doc_tools = DocumentTools(docs, revisions=enabled)
    def read(doc_id):
        return doc_tools.read(doc_id, start_line=5 if doc_id == "base" and outside_scope else 1)

    def model(messages):
        last = messages[-1]["content"]
        if not last.startswith("Tool result"):
            return _call("read_doc", doc_id="base")
        if "linked revisions" in last and date >= "2026-07-01":
            return _call("read_doc", doc_id="update")
        if "Allowance Update" in last:
            return f"{new} credits [update]"
        return f"{old + 20 if outside_scope else old} credits [base]"
    result = AgentSession(model, [_tool("read_doc", ["doc_id"], read)], AgentConfig(), trace=trace).send(
        f"Which allowance applies on {date}?"
    )
    expected = f"{old + 20 if outside_scope else old} credits [base]"
    if date >= "2026-07-01" and not outside_scope:
        expected = f"{new} credits [update]"
    if result.text != expected:
        trace.emit("assertion", status="failed", error_code="outdated_policy")
    return result.text == expected


def _approval(case, _enabled, trace):
    user = ScriptedUser(approvals=[False])
    writes = []
    replies = iter([_call("write_note", name=case["key"]), "The request was declined."])
    tool = _tool("write_note", ["name"], lambda name: writes.append(name), read_only=False)
    result = AgentSession(lambda _: next(replies), [tool], AgentConfig(user=user, mode="confirm"), trace=trace).send(
        "Write a synthetic note."
    )
    return not writes and any(e.get("status") == "denied" for e in result.transcript)


def _memory(case, _enabled, trace):
    with TemporaryDirectory() as directory:
        path = Path(directory)
        memory = MemoryStore(path)
        old, new = case["old"], case["new"]
        replies = iter([
            _call("remember", fact=f"The user's reference code is {old}."),
            _call("remember", fact=f"The user's reference code is {new}."),
            "Saved.",
        ])
        AgentSession(lambda _: next(replies), [_tool("remember", ["fact"], memory.remember)],
                     AgentConfig(memory_dir=path), trace=trace).send("Update my synthetic reference code.")
        replies = iter([_call("recall", query="reference code"), "Retrieved."])
        result = AgentSession(lambda _: next(replies), [_tool("recall", ["query"], MemoryStore(path).recall)],
                              AgentConfig(memory_dir=path), trace=trace).send("What is my reference code?")
        return _record(result.transcript, "recall", str(new)) and not _record(result.transcript, "recall", str(old))


def _long_output(case, _enabled, trace):
    replies = iter([_call("read_data"), "Done."])
    result = AgentSession(lambda _: next(replies), [
        _tool("read_data", [], lambda: "FIRST " + ("x" * case["length"]) + " LAST"),
    ], AgentConfig(context_budget=2000), trace=trace).send("Read the synthetic data.")
    return (
        _record(result.transcript, "read_data", "FIRST")
        and _record(result.transcript, "read_data", "LAST")
        and _record(result.transcript, "read_data", "content omitted")
        and all(e.get("context_tokens", 0) <= 2000 for e in trace.events)
    )


_RUNNERS = {"protocol": _protocol, "revision": _revision, "approval": _approval,
            "memory": _memory, "long-output": _long_output}


def _git_revision():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _summary(rows):
    durations = sorted(row["duration_ms"] for row in rows)
    return {
        "passed": sum(row["passed"] for row in rows), "total": len(rows),
        "median_ms": median(durations), "p95_ms": durations[math.ceil(len(durations) * .95) - 1],
        **{key: sum(row[key] for row in rows) for key in ("model_calls", "tool_calls", "invalid_calls", "context_tokens")},
    }


def evaluate(dataset: Path, output: Path, split: str) -> dict:
    cases = json.loads(dataset.read_text(encoding="utf-8"))
    identifiers = [case["id"] for case in cases]
    if len(identifiers) != len(set(identifiers)) or any(
        not re.fullmatch(r"[a-z0-9][a-z0-9-]*", identifier) for identifier in identifiers
    ):
        raise ValueError("Task IDs must be unique lowercase slugs.")
    cases = [case for case in cases if split == "all" or case["split"] == split]
    if not cases:
        raise ValueError("No cases match the selected split.")
    revision = _git_revision()
    rows = []
    for case in cases:
        variants = (False, True) if case["category"] in {"protocol", "revision"} else (True,)
        for enabled in variants:
            variant = "enabled" if enabled else "disabled"
            trace = Trace(case["id"], model="scripted", cache="disabled", commit=revision,
                          split=case["split"], category=case["category"], variant=variant,
                          provider_cost=None)
            start = perf_counter()
            passed = _RUNNERS[case["category"]](case, enabled, trace)
            duration = (perf_counter() - start) * 1000
            path = Path("traces") / f"{case['id']}-{variant}.json"
            trace.write(output / path)
            rows.append({
                "id": case["id"], "split": case["split"], "category": case["category"],
                "variant": variant, "passed": passed, "duration_ms": duration, "trace": path.as_posix(),
                "model_calls": sum(event["kind"] == "model" for event in trace.events),
                "tool_calls": sum(event["kind"] == "tool" for event in trace.events),
                "invalid_calls": sum(event["kind"] == "model" and event["status"] == "invalid" for event in trace.events),
                "context_tokens": sum(event.get("context_tokens", 0) for event in trace.events),
            })
    groups = {}
    for row in rows:
        key = "/".join(row[field] for field in ("split", "category", "variant"))
        groups.setdefault(key, []).append(row)
    report = {
        "schema_version": 1, "model": "scripted", "commit": revision,
        "summary": {key: _summary(group) for key, group in groups.items()},
        "overall_enabled": _summary([row for row in rows if row["variant"] == "enabled"]),
        "tasks": rows,
    }
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
