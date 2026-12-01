"""Measure report and comparison overhead on one deterministic workload."""

import json
import platform
from statistics import median
from time import perf_counter

from agent_runtime_lab.portfolio.__main__ import _first_difference
from agent_runtime_lab.portfolio.trace import Trace, report


def run():
    trace = Trace("synthetic-timing")
    for index in range(1000):
        trace.emit("model" if index % 2 == 0 else "tool", status="ok", duration_ms=0.1)
    reference = {"task": trace.task, "events": trace.events}
    encoded = json.dumps(reference)
    timings = []
    for _ in range(25):
        start = perf_counter()
        restored = json.loads(encoded)
        report(restored)
        assert _first_difference(restored, reference) is None
        timings.append((perf_counter() - start) * 1000)
    return {"python": platform.python_version(), "os": platform.platform(),
            "events": 1000, "iterations": len(timings), "median_ms": median(timings)}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
