"""Reproduce a synthetic session without dispatching real tools."""

import json
from pathlib import Path

from agent_runtime_lab.agent.session import AgentSession
from agent_runtime_lab.portfolio.trace import Trace
from agent_runtime_lab.types import AgentConfig, ToolSpec
from agent_runtime_lab.user import ScriptedUser


def replay(path: Path, trace: Trace):
    sample = json.loads(path.read_text(encoding="utf-8"))
    if sample.get("schema_version") != 1 or sample.get("synthetic") is not True:
        raise ValueError("Replay requires a version 1 synthetic sample.")
    replies = iter(sample["replies"])
    executed = iter(sample["observations"])
    discrepancies = []

    def model(_messages):
        if discrepancies:
            raise ValueError(discrepancies[0])
        if (reply := next(replies, None)) is None:
            raise ValueError("The model reply recording ended early.")
        return reply

    def mock_tool(name, args):
        expected = next(executed, None)
        if (
            expected is None
            or name != expected["name"]
            or json.dumps(args, sort_keys=True) != json.dumps(expected["args"], sort_keys=True)
        ):
            discrepancies.append(f"Tool observation mismatch for {name}: {args!r}")
            raise ValueError(discrepancies[0])
        return expected["content"]

    tools = []
    for spec in sample["tools"]:
        name = spec["name"]
        tools.append(ToolSpec(
            name, spec["description"], spec["parameters"],
            lambda _name=name, **args: mock_tool(_name, args),
            spec.get("read_only", True),
        ))
    user = ScriptedUser(approvals=sample.get("approvals", []))
    session = AgentSession(
        model, tools, AgentConfig(mode=sample.get("mode", "auto"), user=user), trace=trace,
    )
    result = session.send(sample["request"])
    if discrepancies:
        raise ValueError(discrepancies[0])
    if next(executed, None) is not None or next(replies, None) is not None:
        raise ValueError("Replay ended before consuming the recording.")
    calls = [
        {"name": event["name"], "args": event["args"]}
        for event in result.transcript if event["type"] == "tool_call"
    ]
    outcomes = [event["status"] for event in result.transcript if event["type"] == "tool_result"]
    observed = {"status": result.status, "answer": result.text, "calls": calls, "outcomes": outcomes}
    if observed != sample["expected"]:
        raise ValueError(f"Replay diverged from expected events: {observed!r}")
    return result
