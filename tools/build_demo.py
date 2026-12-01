"""Generate web assets from the public, synthetic CLI fixtures."""

from pathlib import Path
import json

from agent_runtime_lab.portfolio.__main__ import DATA
from agent_runtime_lab.portfolio.evaluate import evaluate
from agent_runtime_lab.portfolio.replay import replay
from agent_runtime_lab.portfolio.trace import Trace


directory = Path("web/public/data")
directory.mkdir(parents=True, exist_ok=True)
evaluate(DATA / "tasks.json", directory / "evaluation", "all")
cases = []
labels = {
    "revision": ("Policy revision", "The same allowance question crosses a policy effective date."),
    "protocol": ("Tool protocol recovery", "The runtime rejects a truncated reply and accepts a valid retry."),
    "approval": ("Approval denied", "The user refuses a proposed action. No tool side effect occurs."),
    "memory": ("Persistent memory", "The recorded model writes and retrieves a synthetic reference code."),
}
for key, (title, description) in labels.items():
    fixture = DATA / f"replay-{key}.json"
    trace = Trace(key, model="recorded", cache="off")
    result = replay(fixture, trace)
    trace.write(directory / f"{key}.json")
    (directory / fixture.name).write_bytes(fixture.read_bytes())
    cases.append({
        "id": key, "title": title, "description": description,
        "replay": fixture.name, "trace": f"{key}.json", "answer": result.text,
        "comparison": "evaluation/traces/revision-1-disabled.json" if key == "revision" else None,
        "baselineAnswer": "801 credits [base]" if key == "revision" else None,
    })
revision = DATA / "replay-revision.json"
baseline = json.loads(revision.read_text(encoding="utf-8"))
baseline["replies"] = [baseline["replies"][0], "800 credits [base]."]
baseline["observations"] = baseline["observations"][:1]
baseline["observations"][0]["content"] = "Limit: 800 credits."
baseline["expected"].update(answer="800 credits [base].", calls=baseline["expected"]["calls"][:1], outcomes=["ok"])
baseline_path = directory / "baseline-replay.json"
baseline_path.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
comparison = Trace("revision", model="recorded", cache="off", variant="baseline")
baseline_result = replay(baseline_path, comparison)
comparison.write(directory / "revision-baseline.json")
cases[0]["comparison"] = "revision-baseline.json"
cases[0]["baselineReplay"] = "baseline-replay.json"
cases[0]["baselineAnswer"] = baseline_result.text
cases[0]["description"] = "The same allowance question, evaluated with revision links disabled and enabled."
(directory / "index.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
