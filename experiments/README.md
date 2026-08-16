# v0.5 capability experiments

This directory contains pre-registered, paired experiments for deciding whether
`aml-memory-mvp` should evolve beyond the frozen v0.4 universal retriever.

## Integrity boundary

- `capability_cases.json` contains small synthetic cases with transparent
  expected evidence. Expectations are evaluated only after Search returns.
- The cases diagnose evidence behavior; they do not claim to reproduce AML's
  hidden end-to-end score or shared Answer model.
- Public LoCoMo and LongMemEval checks remain separate and retain their
  documented limitations in `BENCHMARKS.md`.
- Hidden AML data, private traces, and answer-label ranking are out of scope.

## Fixed baseline

The research branch starts from v0.4 commit
`282080d6de513f3748dd86cbf6e3563a239cc817`. The `v0.3.0` tag and
`codex/v0.4` branch are not moved by these experiments.

Run the deterministic baseline:

```bash
python scripts/eval_capability_diagnostics.py \
  --variant v0.4-lexical \
  --dense-mode off \
  --output experiments/results/v0.4-lexical.json
```

Run the formal local-dense path against the same cases:

```bash
python scripts/eval_capability_diagnostics.py \
  --variant v0.4-dense \
  --dense-mode required \
  --dense-cache-dir data/fastembed-cache \
  --output experiments/results/v0.4-dense.json
```

Each report records per-case failures, per-capability pass rates, and Add/Search
latency. A variant report is evidence only when it uses the unchanged case file
and its configuration is recorded.

## Decision process

`registry.json` is the machine-readable experiment registry. Every hypothesis
defines its baseline, minimal isolated change, primary metrics, failure checks,
and pre-registered keep rule. Results and decisions are added after paired A/B
runs. A component that looks useful in a combined system but lacks an isolated
gain must be removed or justified by a subsequent ablation.
