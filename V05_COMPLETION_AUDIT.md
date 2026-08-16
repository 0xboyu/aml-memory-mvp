# v0.5 completion audit

This audit maps every explicit project deliverable to current-state evidence.

| Requirement | Authoritative evidence | Status |
|---|---|---|
| Preserve v0.3/v0.4 lineage | Tag `v0.3.0` at `a28e0ad`; branch `codex/v0.4` at `282080d`; v0.5 uses a separate branch and 18 descendant research commits | Proven |
| Capability-level v0.4 baseline | Frozen 29-case reports `v0.4-lexical.json` and `v0.4-dense.json`, case hash in `registry.json` | Proven |
| Pre-register H1-H7 | Each registry entry records hypothesis, baseline, minimal change, metrics, failure checks, keep rule, reports, complexity, and decision | Proven |
| Controlled A/B and ablations | 59 focused result files plus four release/public synthesis reports; component reports are referenced from each registry entry | Proven |
| Measure gains/regressions/latency/complexity/failures | Per-case reports and registry fields; release-specific summary in `v0.5-release-diagnostics.json` | Proven |
| Protect retrieval/provenance/isolation/fallback/deployment behavior | Original diagnostic preserved by H6-only; 48 tests; raw IDs retained; full public aggregates identical; real Add/Search smoke passed | Proven locally |
| Smallest supported v0.5 | Only H6 defaults on; H1-H5 and H7 default off and remain explicit research controls | Proven |
| Retained component has causal evidence | Direct v0.4 versus H6-only dense routing A/B: 2/4 to 4/4, p95 41.644 to 42.583 ms; original failure sets unchanged | Proven |
| Architecture rationale | `V05_RESEARCH_REPORT.md`, Outcome, Method, Version comparison, Release configuration | Proven |
| Representative failure analysis and rejected ideas | `REJECTED_IDEAS.md`; registry includes H5a rejection and retired H7 diagnostic | Proven |
| v0.3/v0.4/variants/v0.5 comparison | Explicit corpus-scoped comparison table in `V05_RESEARCH_REPORT.md` | Proven |
| Benchmark integrity | Public file URL/hash recorded; dataset remained in `/tmp`; answer labels excluded from ranking; no hidden AML data used | Proven |
| Relevant tests/diagnostics | 48/48 tests, 86% app coverage, dependency/compile/JSON/diff checks, Uvicorn Health/Add/Search smoke | Proven locally |
| Official evaluation recommendation | One Light only after Docker CI; Full only if Light improves capability balance without material regression | Proven |
| Docker deployment validation | GitHub Actions PR #2 passed Docker build, run, health, and Add/Search smoke on Ubuntu | Proven |
| Remote preservation / draft PR | Branch `codex/v0.5-research` is pushed at the audited commit lineage; draft PR #2 targets frozen `codex/v0.4` | Proven |

The research, engineering, remote preservation, and deployment-validation
objective is complete. PR #2 remains draft by design, and no official AML Light
or Full evaluation has been consumed.
