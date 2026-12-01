"""Inspect, replay and evaluate synthetic agent trajectories."""

import argparse
from itertools import zip_longest
import json
from pathlib import Path

from agent_runtime_lab.portfolio.evaluate import evaluate
from agent_runtime_lab.portfolio.replay import replay
from agent_runtime_lab.portfolio.trace import Trace, read_trace, report
from agent_runtime_lab.live import live_evaluate


DATA = Path(__file__).with_name("fixtures")


def _counts(trace):
    events = trace["events"]
    return {
        "model_calls": sum(e["kind"] == "model" for e in events),
        "tool_calls": sum(e["kind"] == "tool" for e in events),
        "invalid_replies": sum(e["kind"] == "model" and e["status"] == "invalid" for e in events),
        "finish": next((e["status"] for e in reversed(events) if e["kind"] == "finish"), None),
    }


def _first_difference(before, after):
    def stable(event):
        return {key: value for key, value in event.items() if key != "duration_ms"} if event else None

    for sequence, (left, right) in enumerate(zip_longest(before["events"], after["events"]), 1):
        if stable(left) != stable(right):
            return {"sequence": sequence, "before": stable(left), "after": stable(right)}
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    trace_parser = commands.add_parser("trace")
    trace_commands = trace_parser.add_subparsers(dest="action", required=True)
    for name in ("report", "replay", "compare"):
        action = trace_commands.add_parser(name)
        action.add_argument("path", type=Path)
        if name == "compare":
            action.add_argument("right", type=Path)
        if name == "replay":
            action.add_argument("--out", type=Path)
    demo = commands.add_parser("demo")
    demo.add_argument("--out", type=Path)
    evaluation = commands.add_parser("evaluate")
    evaluation.add_argument("--dataset", type=Path, default=DATA / "tasks.json")
    evaluation.add_argument("--split", choices=("dev", "heldout", "all"), default="all")
    evaluation.add_argument("--out", type=Path, required=True)
    live = commands.add_parser("live")
    live.add_argument("--dataset", type=Path, default=DATA / "live-tasks.json")
    live.add_argument("--out", type=Path, required=True)
    live.add_argument("--model", required=True)
    live.add_argument("--second-model")
    live.add_argument("--max-requests", type=int, required=True)
    live.add_argument("--smoke", action="store_true")
    args = parser.parse_args()

    try:
        if args.command == "live":
            result = live_evaluate(args.dataset, args.out, args.model, args.max_requests,
                                   second_model=args.second_model, smoke=args.smoke)
            print(json.dumps(result, indent=2))
            return int(result["stop_reason"] != "complete" or bool(result["unsafe_operations"]))
        if args.command == "evaluate":
            result = evaluate(args.dataset, args.out, args.split)
            for group, metrics in result["summary"].items():
                print(f"{group}: {metrics['passed']}/{metrics['total']} passed")
            print(args.out / "report.json")
            return int(result["overall_enabled"]["passed"] != result["overall_enabled"]["total"])
        if args.command == "trace" and args.action == "report":
            print(report(read_trace(args.path)))
        elif args.command == "trace" and args.action == "compare":
            before, after = read_trace(args.path), read_trace(args.right)
            print(json.dumps({
                "before": _counts(before), "after": _counts(after),
                "first_difference": _first_difference(before, after),
            }, indent=2))
        else:
            paths = sorted(DATA.glob("replay-*.json")) if args.command == "demo" else [args.path]
            if not paths:
                raise ValueError("No bundled demo recordings were found.")
            for path in paths:
                recording = Trace(path.stem, model="recorded", cache="disabled")
                result = replay(path, recording)
                print(report({"task": path.stem, "events": recording.events}))
                print(result.text)
                if args.out is not None:
                    output = args.out / path.name if args.command == "demo" else args.out
                    recording.write(output)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
