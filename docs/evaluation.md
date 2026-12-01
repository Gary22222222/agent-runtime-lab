# Evaluation and release evidence

## Offline contracts

Run `uv run --locked agent-lab evaluate --out results/evaluation`. A JSON report
links each run to its metadata trace. The enabled configuration passed all
30 scripted cases on the local build. The paired protocol cases scored 4/6
with compatibility disabled and 6/6 with it enabled. The paired revision cases
scored 3/6 without revision pointers and 6/6 with them. These are controlled
mechanism checks on synthetic tasks. They do not estimate live model quality.

## Live benchmark

Supply a fresh credential through environment variables or repository secrets.
The base URL includes the API version path. Example commands use placeholder
model IDs.

```sh
uv run --locked agent-lab live --model MODEL --smoke --max-requests 40 --out results/smoke
uv run --locked agent-lab live --model MODEL --second-model SECOND_MODEL --max-requests 2000 --out results/live
```

Smoke mode runs one development case per category. The full mode selects the
30 frozen cases and runs three rounds each for baseline and full configuration,
one ablation per mechanism on its relevant cases, and one full cross-model
round when a second model is supplied. It uses no response cache. The provider
request cap includes auxiliary calls. Case-level metadata is flushed to
`runs.jsonl` so partial results survive cancellation or quota exhaustion.
The report separates local timing and model usage. Provider cost may be unknown.

The website labels the local contract report as scripted. Publish actual live
results only with the model IDs, request cap, dataset SHA-256, source revision,
and raw per-case scores. A result on the bundled held-out cases describes this
dataset. The cases are included for reproducibility and can be inspected.

## Release checklist

- Run quality checks on Windows and Linux and verify the hosted browser flow.
- Record live baseline, full, ablation and cross-model results. Preserve rejects
  and failure traces. The release target is median full success of 80% or more
  and zero unauthorized effects.
- Have two independent readers locate a failure, identify the fix, and obtain
  the matching replay in under three minutes without guidance. Keep their
  feedback with the release evidence.
- Save the actual live report as `release-evidence/live-report.json`, the
  matching per-case journal as `release-evidence/runs.jsonl`, and the
  anonymized walkthrough records as `release-evidence/readers.json`.
  Each reader record has `participant`, `independent`, `seconds`,
  `identified_failure`, `explained_fix`, and `obtained_replay` fields.
  The last three are booleans. Run `uv run python tools/verify_release.py`
  before tagging. The Pages workflow checks the same evidence and recomputes
  the pass counts from the journal.
- Audit tracked content and Git history. Publish only distributable sources
  and synthetic data. Keep the private coursework history separate.
- Tag the verified source and dispatch the Pages workflow on that tag. To roll
  back, dispatch the workflow for the last verified tag, verify the hosted
  version, then restore the current verified tag when ready.
