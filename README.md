# Agent Runtime Lab

Inspect a tool-using agent run, identify the first failure, and replay it
offline. The browser demo shows why a stale policy answer changes when the
runtime supplies a revision link. It also shows a rejected tool call, a
successful protocol recovery, and persistent memory.

## Quick start

Requires Python 3.11+, uv, and Node for the browser app. Install dependencies once.
The offline commands use bundled synthetic data and require no credentials.

```sh
uv sync --locked
uv run --locked agent-lab demo --out results/demo
uv run --locked agent-lab evaluate --out results/evaluation
```

Replay one example or compare the same task with and without a revision pointer.

```sh
uv run --locked agent-lab trace replay agent_runtime_lab/portfolio/fixtures/replay-revision.json
uv run --locked agent-lab trace compare results/evaluation/traces/revision-1-disabled.json results/evaluation/traces/revision-1-enabled.json
```

## Browser demo

```sh
uv run --locked python tools/build_demo.py
npm --prefix web ci
npm --prefix web run dev
```

The explorer loads generated static JSON. Select a scenario, filter events,
jump to the first difference, expand the source references, and download the
trace or its matching offline replay. The evaluation section links every
aggregate to per-task traces. The architecture section explains the runtime
boundaries.

## Evaluation

The offline suite contains 30 scripted contract cases and 42 paired or
standalone executions. It checks execution mechanics, including malformed
calls, rejected approvals, versioned policies, memory and bounded output.
The separate live suite has 30 development and 30 frozen evaluation fixtures.
See [evaluation and performance](docs/evaluation.md) for scope, guardrails,
commands and reproducibility details.

## Runtime and release checks

```sh
uv run --locked mypy
uv run --locked pytest -q
uv run --locked python tools/benchmark_trace.py
npm --prefix web run build
cd web
npx playwright install chromium
npm test
```

The public demo registers only synthetic tools. The session applies schema
validation, configured denials and user approval before dispatch. It writes
metadata to a trace separately from model-visible context, which can compact
old messages and cap long observations. The captured replay replaces both
the model and tool backend.

The course starter supplied shared types, conversation helpers, token counting,
and the tokenizer. This repo includes adapted components under the original
MIT notice and an independent demo, benchmark and frontend. See [LICENSE](LICENSE).
