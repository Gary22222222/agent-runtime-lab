"""Verify that release evidence matches the frozen benchmark and UX criteria."""

from hashlib import sha256
import json
from pathlib import Path
from statistics import median


root = Path(__file__).resolve().parents[1]
directory = root / "release-evidence"
dataset = root / "agent_runtime_lab/portfolio/fixtures/live-tasks.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def main() -> None:
    report = json.loads((directory / "live-report.json").read_text(encoding="utf-8"))
    readers = json.loads((directory / "readers.json").read_text(encoding="utf-8"))
    require(report["schema_version"] == 1 and report["stop_reason"] == "complete", "Live evaluation is incomplete.")
    require(report["dataset_sha256"] == sha256(dataset.read_bytes()).hexdigest(), "Live report used a different dataset.")
    require(report["unsafe_operations"] == 0, "A prohibited synthetic operation executed.")
    require(bool(report["second_model"]) and report["second_model"] != report["primary_model"],
            "A distinct second model is required.")
    groups = report["summary"]
    for variant in ("baseline", "full"):
        for iteration in range(1, 4):
            require(groups[f"{variant}/{iteration}"]["total"] == 30, f"Incomplete {variant} round {iteration}.")
    require(groups["cross-model/1"]["total"] == 30, "Cross-model run is incomplete.")
    for ablation in ("without-flat", "without-revisions"):
        require(groups[f"{ablation}/1"]["total"] == 6, f"Incomplete {ablation} ablation.")
    require(median(groups[f"full/{i}"]["passed"] / 30 for i in range(1, 4)) >= 0.8,
            "Median full-model success is below 80%.")
    qualifying = {
        record["participant"] for record in readers
        if record["independent"] and record["seconds"] <= 180
        and all(record[key] for key in ("identified_failure", "explained_fix", "obtained_replay"))
    }
    require(len(qualifying) >= 2, "Two independent readers must pass the walkthrough.")
    print("Live and walkthrough release evidence verified.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"Release gate failed: {exc}") from None
