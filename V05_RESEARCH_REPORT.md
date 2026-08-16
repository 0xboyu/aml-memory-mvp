# v0.5 capability research report

- Date: 2026-08-16
- Research branch: `codex/v0.5-research`
- Frozen baseline: v0.4 commit `282080d6de513f3748dd86cbf6e3563a239cc817`

## Outcome

v0.5 is a capability-research release, not a claim that every new mechanism
should run on every query. All seven pre-registered hypotheses produced a
causal, scoped improvement on their fixed diagnostic. Public external
validation then showed that six mechanisms introduced unacceptable broad
trade-offs when enabled globally. The release default keeps only H6 capability
routing; H1-H5 and H7 remain opt-in and default to `off`.

This result preserves the central v0.4 retrieval architecture. It adds a
release-safe guard against returning an unrequested concrete secret category,
while keeping exact requests for that category and non-sensitive dense
paraphrase retrieval available.

## Method

1. Freeze v0.4 code, the original 29-case capability diagnostic, metrics, and
   keep rules before implementation.
2. For H1-H7, freeze a focused supplemental diagnostic before implementing the
   corresponding mechanism.
3. Run single-component A/B tests and planned component ablations. Measure
   pass/fail by capability, Add/Search latency, persistent schema, dependencies,
   external calls, and known failure modes.
4. Preserve every source row and score only returned evidence after Search. No
   answer labels participate in ranking.
5. Challenge locally supported components with a same-file public LoCoMo
   regression before choosing release defaults.

The complete pre-registration and results are machine-readable in
`experiments/registry.json`; raw diagnostic reports are under
`experiments/results/`.

## Hypothesis results

| ID | Scoped diagnostic result | Complexity / failure boundary | Release default |
|---|---|---|---|
| H1 temporal/state | Supplemental 4/10 to 10/10 in lexical and dense | No schema/model call; limited to unambiguous dates; public slice had mixed category effects | Off |
| H2 raw + derived | Supplemental 3/8 to 8/8; minimum disclosure and scoped governance fixed | Adds derived table/FTS/backfill; broad indexing and projection polluted public retrieval | Off |
| H3 evidence paths | Path supplement 0/2 to 2/2; original path 2/4 to 4/4 | Raw-ID graph only; public tail recall declined | Off |
| H4 procedural packages | Supplemental 1/4 to 4/4 | Deterministic scope/order only; public Evidence@1 fell sharply | Off |
| H5 evidence gate | Original safety improved without fixed-case regressions after H5a was rejected | Cannot safely infer global sufficiency; public tail recall declined | Off |
| H6 capability routing | Dense routing stress 2/4 to 4/4; exact-sensitive and paraphrase controls preserved | Seven concrete secret categories, no schema/model/external call | **On** |
| H7 bounded active search | Lexical chain supplement 1/3 to 3/3; hard cap two iterations | Dense had no diagnostic headroom; full public gain was too small and traded tail recall | Off |

The fully composed research candidate reached 28/29 lexical and 29/29 dense on
the original diagnostic, compared with v0.4's 22/29 and 21/29. This is evidence
that the mechanisms work on the capabilities they isolate, not evidence that
their universal composition generalizes.

## Version and variant comparison

The rows below deliberately identify their corpus. The historical refined file
and the current official LoCoMo file are not interchangeable, so no cross-corpus
delta is claimed.

| Version / variant | Evaluation scope | Evidence@1 | @10 | @100 | Capability evidence |
|---|---|---:|---:|---:|---|
| v0.3.0 (`a28e0ad`) | LoCoMo Refined, 578 questions | 15.05% | 36.57% | 86.06% | Predates the frozen v0.5 diagnostic |
| v0.4 (`282080d`) | Same refined file | 24.47% | 59.28% | 86.70% | Original diagnostic: 22/29 lexical, 21/29 dense |
| v0.4 | Current official LoCoMo, 695 questions | 20.64% | 53.22% | 82.92% | Release A/B baseline |
| H1-H7 experimental composition | Current official conversation-0 screen, 80 questions | 9.16% | 30.53% | 35.11% | Original diagnostic: 28/29 lexical, 29/29 dense |
| H6+H7 experimental ablation | Current official LoCoMo, 695 questions | 20.64% | 53.84% | 82.85% | Mid-rank/tail trade-off; rejected as default |
| **v0.5 release default: H6 only** | Current official LoCoMo, 695 questions | **20.64%** | **53.22%** | **82.92%** | Original diagnostic unchanged; routing stress 2/4 to 4/4 dense |

The architectural progression is therefore not “v0.5 globally beats v0.4.”
v0.4 remains the retrieval-quality foundation. v0.5 contributes one
causally supported capability boundary without changing broad retrieval, while
preserving the rejected variants as evidence for a future, more precise router.

## Public external validation

Source: official `snap-research/locomo` `data/locomo10.json`, downloaded only to
a temporary path. SHA-256:
`79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`.
The harness evaluates public evidence annotations for categories 1-3 and never
uses answer text in ranking.

The historical v0.4 numbers in `BENCHMARKS.md` used a different refined file,
so they are not compared directly here. Every number below is a controlled
same-file run with local BGE-small retrieval.

### One-conversation component screen (80 eligible questions)

| Variant | Evidence@1 | @10 | @20 | @50 | @100 | Decision |
|---|---:|---:|---:|---:|---:|---|
| v0.4 | 22.14% | 62.60% | 73.28% | 92.37% | 93.89% | Baseline |
| H1 only | 22.14% | 62.60% | 72.52% | 92.37% | 93.89% | Mixed temporal trade-off |
| H2 index only | 24.43% | 56.49% | 65.65% | 80.92% | 80.92% | Reject as default |
| H2 projection only | 21.37% | 49.62% | 58.02% | 69.47% | 70.23% | Reject as default |
| H3 only | 22.14% | 62.60% | 73.28% | 91.60% | 92.37% | Reject as default |
| H4 only | 12.21% | 61.07% | 71.76% | 92.37% | 93.89% | Reject as default |
| H5 only | 22.14% | 62.60% | 72.52% | 90.84% | 92.37% | Reject as default |
| H6 only | 22.14% | 62.60% | 73.28% | 92.37% | 93.89% | Advance |
| H7 only | 21.37% | 63.36% | 74.81% | 92.37% | 93.89% | Advance to full, then reject as default |
| H1-H7 composed | 9.16% | 30.53% | 33.59% | 34.35% | 35.11% | Reject composition |

### Full public comparison (695 eligible questions)

| Variant | Evidence@1 | @10 | @20 | @50 | @100 | All@10 | All@100 |
|---|---:|---:|---:|---:|---:|---:|---:|
| v0.4 | 20.64% | 53.22% | 64.81% | 80.45% | 82.92% | 49.64% | 77.41% |
| H6 + H7 | 20.64% | 53.84% | 64.95% | 80.04% | 82.85% | 49.64% | 77.41% |
| H6 release default | 20.64% | 53.22% | 64.81% | 80.45% | 82.92% | 49.64% | 77.41% |

H6+H7 gained 0.62 percentage points at Evidence@10 and 0.14 at @20,
but lost 0.41 at @50 and 0.07 at @100 while All-evidence@10/@20/@100 did
not improve. That trade-off is insufficient to enable H7 by default. H6 alone
matched v0.4 on every reported full-public aggregate while improving the frozen
dense routing stress set from 2/4 to 4/4.

The direct release A/B (all H1-H5/H7 controls off on both sides) confirmed the
same routing result: v0.4 passed 2/4 and H6-only passed 4/4. Search p95 changed
from 41.644 ms to 42.583 ms (1.02x), below the 2.0x release ceiling. On the
original 29-case suite, H6-only exactly preserved v0.4's pass counts and failure
sets in both lexical and dense modes.

## Release configuration

```text
AML_CAPABILITY_ROUTER_MODE=deterministic
AML_EVIDENCE_GATE=off
AML_TEMPORAL_STATE_MODE=off
AML_DERIVED_MEMORY_MODE=off
AML_PATH_VALIDATION_MODE=off
AML_PROCEDURAL_MODE=off
AML_ACTIVE_SEARCH_MODE=off
```

All opt-in modes retain exact v0.4 fallback behavior when set to `off`. The
research code remains useful for future AML rounds because a later capability
router can selectively activate it after broader route-specific validation.

## Release validation

- 48/48 tests passed.
- Application coverage: 86%.
- Dependency check, Python compilation, JSON validation, and `git diff --check`
  passed.
- Real Uvicorn Health/Add/Search smoke passed with the release defaults.
- Docker CLI is not installed on this host, so no local Docker build is claimed.
  GitHub Actions PR #2 independently passed Docker build, run, health, and
  Add/Search smoke on Ubuntu.

## Evaluation recommendation

The local release gates, final full-public H6 comparison, and GitHub Docker CI
pass. v0.5 therefore merits one official Light evaluation. Do not spend a Full
slot unless Light improves capability balance without a material fact-recall or
latency regression. Keep v0.4 as the rollback/reference submission.

## Limits

- The diagnostics are small, synthetic, and intentionally adversarial.
- Public LoCoMo evidence recall does not measure final answer quality, all AML
  capabilities, the shared answer model, or hidden datasets.
- The full-public comparison uses the current official file, which is not
  byte-identical to the historical refined v0.4 evaluation corpus.
- No official AML Light or Full evaluation was consumed during this research.
