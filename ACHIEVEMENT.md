# v0.4 Achievement Record

Date frozen: 2026-08-13

Branch: `codex/v0.4`

Version: `0.4.0`

Status: published release candidate; GitHub CI passed; official platform smoke pending

## Outcome

v0.4 is a retrieval-architecture release rather than a naming-only update. It
adds local BGE-small vectors to the existing SQLite/FTS5 foundation, fuses
multiple independent retrieval routes with weighted reciprocal-rank fusion,
and adds bounded second-hop entity bridging for compositional questions.

The release also strengthens latest/earliest handling, updates, conflicts,
deletion and forgetting governance, rule/workflow evidence, cross-session
diversity, adaptive evidence windows, overlap merging, privacy isolation, and
unknown-result thresholds. If the local embedding model or optional hosted
model is unavailable, the service retains an enhanced lexical path.

## Public LoCoMo full-data A/B

The primary public retrieval check replayed the frozen `v0.3.0` implementation
and the formal v0.4 local-dense path over 578 eligible questions and 5,882
source messages. These are development retrieval metrics, not an official
Agent Memory Leaderboard score.

| Metric | v0.3 | v0.4 | Change |
|---|---:|---:|---:|
| Evidence Recall@1 | 15.05% | 24.47% | +9.42 pp |
| Evidence Recall@10 | 36.57% | 59.28% | +22.71 pp |
| Evidence Recall@20 | 47.65% | 70.08% | +22.44 pp |
| Evidence Recall@50 | 64.54% | 84.30% | +19.76 pp |
| Evidence Recall@100 | 86.06% | 86.70% | +0.64 pp |
| All-evidence Recall@100 | 79.58% | 82.53% | +2.94 pp |

The principal gain is earlier placement of relevant evidence while retaining
tail recall. Full methodology, category breakdowns, negative metrics, runtime,
and interpretation limits are preserved in `BENCHMARKS.md`.

## Cross-dataset sanity check

A deliberately small LongMemEval-S check used one item from each of its six
question types. Session Recall@1 increased from 83.33% to 100%, with both
versions at 100% by @5 and @100. The sample is too small for a broad quality
claim and is retained only as a cross-dataset regression signal.

## Release-candidate verification

Re-run on 2026-08-13 from the preserved v0.4 worktree:

- 28/28 tests passed.
- Application coverage was 85% (1,026 statements, 158 missed).
- `pip check` reported no broken requirements.
- Python compilation and `git diff --check` passed.
- A real Uvicorn Health/Add/Search smoke test passed with
  `AML_LLM_MODE=off` and `AML_DENSE_MODE=off`, validating the enhanced lexical
  fallback end to end.
- GitHub CI passed on the published candidate, including Python tests, Docker
  image build, container startup, health polling, and containerized Add/Search
  smoke. This confirms the build-time model preload and deployed container path.

## Known limitations and operational observations

- The results do not guarantee a leaderboard rank. The official evaluation
  also depends on the shared answer model, hidden benchmarks, latency, and the
  evolving submission field.
- Any-evidence Recall@100 decreased from 94.64% to 93.43%, while the stricter
  micro-evidence and all-evidence metrics improved at @100.
- Local contextual embedding materially increases synchronous Add cost on
  long-message corpora.
- In a fresh non-Docker cache verification on 2026-08-13, the first dense Add
  triggered a roughly 67 MB model download and exceeded the smoke client's
  15-second timeout while the backend initialized. The Dockerfile is designed
  to download the model during image build, so GitHub CI must confirm that the
  container path avoids first-request network download and completes smoke.
- The current platform documentation no longer lists a Light mode. It provides
  a private compatibility `smoke` quota of one per hour and a formal `full`
  quota of one every three months. The platform smoke has not yet been run for
  this frozen candidate; Full must not be consumed as a substitute.

## Resume checklist

1. Verify the Leaderboard API Key and bind the published v0.4 candidate.
2. Submit the exact passing candidate to one official platform smoke.
3. Record the smoke result and remaining limitations in this file.
4. Create and push the annotated `v0.4.0` tag without moving `v0.3.0`.
5. Decide whether the evidence justifies spending a Full evaluation slot.
