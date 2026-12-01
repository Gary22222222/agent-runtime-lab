"""Versioned, metadata-only execution traces."""

from __future__ import annotations

import json
from pathlib import Path
import re
from uuid import uuid4

from agent_runtime_lab.types import ToolResult


class Trace:
    def __init__(self, task: str, **configuration: object) -> None:
        self.task = task
        self.configuration = configuration
        self.events: list[dict] = []
        self.run_id = uuid4().hex
        self._model_turn = 0
        self._pending_failure = None

    def emit(self, kind: str, **fields: object) -> None:
        if kind == "model":
            self._model_turn += 1
        sequence = len(self.events) + 1
        event = dict(sequence=sequence, turn=self._model_turn, kind=kind, **fields)
        if self._pending_failure is not None and (
            kind == "recovery" or kind == "tool" and fields.get("status") == "ok"
        ):
            event["related_failure"] = self._pending_failure
            if kind == "tool":
                self._pending_failure = None
        if fields.get("error_code"):
            self._pending_failure = sequence
        self.events.append(event)

    def tool(self, name: str, result: ToolResult, duration_ms: float) -> None:
        metadata = {}
        if result.status == "ok" and name in {"search_docs", "search_emails"}:
            try:
                hits = json.loads(result.content)
            except ValueError:
                hits = []
            if isinstance(hits, list):
                metadata["hit_ids"] = [
                    hit.get("doc_id") or hit.get("email_id") for hit in hits if isinstance(hit, dict)
                ]
        if result.status == "ok" and name == "read_doc":
            _, marker, tail = result.content.partition("Check these linked revisions")
            if marker:
                notes = tail.split("\n\n", 1)[0]
                metadata["revision_ids"] = re.findall(r"(?m)^- ([\w-]+), effective", notes)
        self.emit(
            "tool", tool=name, status=result.status, duration_ms=duration_ms,
            error_code=result.status if result.status in {"tool_error", "invalid_args", "unknown_tool"} else None,
            **metadata,
        )

    def write(self, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": 1, "run_id": self.run_id, "task": self.task,
            "configuration": self.configuration, "events": self.events,
        }
        destination.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def read_trace(path: Path) -> dict:
    trace = json.loads(path.read_text(encoding="utf-8"))
    if trace.get("schema_version") != 1 or not isinstance(trace.get("events"), list):
        raise ValueError("Unsupported trace format")
    return trace


def report(trace: dict) -> str:
    lines = [f"Task {trace['task']}"]
    first_error = next((e for e in trace["events"] if e.get("error_code")), None)
    if first_error:
        sequence = first_error["sequence"]
        recovered = any(
            e.get("related_failure") == sequence and e["kind"] == "tool" and e["status"] == "ok"
            for e in trace["events"]
        )
        lines.append(f"First error at step {sequence}: {first_error['error_code']}; subsequent tool success: {recovered}")
    for event in trace["events"]:
        label = " ".join(str(event[key]) for key in ("kind", "tool", "status") if key in event)
        details = [f"{key}={event[key]}" for key in ("duration_ms", "hit_ids", "revision_ids") if key in event]
        lines.append(f"{event['sequence']:>2} | turn {event['turn']} | {label} {' '.join(details)}".rstrip())
    return "\n".join(lines)
