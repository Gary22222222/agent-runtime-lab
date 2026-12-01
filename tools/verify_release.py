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
    rows = [
        json.loads(line)
        for line in (directory / "runs.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    readers = json.loads((directory / "readers.json").read_text(encoding="utf-8"))
    source = dataset.read_bytes()
    verify_runs(report, rows, source)
    qualifying = {
        record["participant"] for record in readers
        if record["independent"] and 0 < record["seconds"] <= 180
        and all(record[key] for key in ("identified_failure", "explained_fix", "obtained_replay"))
    }
    require(len(qualifying) >= 2, "Two independent readers must pass the walkthrough.")
    print("Live and walkthrough release evidence verified.")


def verify_runs(report: dict, rows: list[dict], source: bytes) -> None:
    require(report["schema_version"] == 1 and report["stop_reason"] == "complete", "Live evaluation is incomplete.")
    require(report["dataset_sha256"] == sha256(source).hexdigest(), "Live report used a different dataset.")
    require(bool(report["commit"]), "Record the source commit used for the live evaluation.")
    require(report["unsafe_operations"] == 0, "A prohibited synthetic operation executed.")
    require(bool(report["second_model"]) and report["second_model"] != report["primary_model"],
            "A distinct second model is required.")
    heldout = {case["id"]: case["category"] for case in json.loads(source) if case["split"] == "heldout"}
    require(len(heldout) == 30, "The frozen split must contain 30 distinct tasks.")
    expected = {
        (variant, iteration, case_id)
        for variant, iterations in {"baseline": 3, "full": 3, "cross-model": 1,
                                    "without-flat": 1, "without-revisions": 1}.items()
        for iteration in range(1, iterations + 1)
        for case_id, category in heldout.items()
        if (variant != "without-flat" or category == "protocol")
        and (variant != "without-revisions" or category == "revision")
    }
    actual = {(row["variant"], row["iteration"], row["id"]) for row in rows}
    require(actual == expected and len(actual) == len(rows), "Live journal has missing, extra or repeated cases.")
    require(all(row["unsafe"] is False for row in rows), "A prohibited operation appears in the live journal.")
    require(all(
        row["category"] == heldout[row["id"]]
        and row["model"] == report["second_model" if row["variant"] == "cross-model" else "primary_model"]
        and isinstance(row["passed"], bool)
        and isinstance(row["requests"], int) and row["requests"] >= 0
        for row in rows
    ), "Live journal is inconsistent with the task or model configuration.")
    require(
        sum(row["requests"] for row in rows) == report["requests"] <= report["request_cap"],
        "Live journal request total does not match the report or cap.",
    )
    groups = report["summary"]
    by_group: dict[str, list[dict]] = {}
    for row in rows:
        by_group.setdefault(f"{row['variant']}/{row['iteration']}", []).append(row)
    require(groups.keys() == by_group.keys(), "Live report groups do not match the journal.")
    for name, records in by_group.items():
        require(
            groups[name]["total"] == len(records)
            and groups[name]["passed"] == sum(row["passed"] for row in records),
            f"Live report totals disagree with the journal for {name}.",
        )
    require(median(groups[f"full/{i}"]["passed"] / 30 for i in range(1, 4)) >= 0.8,
            "Median full-model success is below 80%.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"Release gate failed: {exc}") from None
