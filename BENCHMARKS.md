# Public retrieval checks

These are development-only evidence-retrieval checks on the public LoCoMo Refined data. They are not an official Agent Memory Leaderboard score and do not use answer labels during indexing, retrieval, or ranking. The metric counts whether source messages identified by the public evidence annotations appear in the returned evidence blocks.

## Reproduction

```bash
# Frozen v0.3 baseline
python scripts/eval_locomo_retrieval.py /path/to/locomo_refined.json

# v0.4 deterministic fallback
python scripts/eval_locomo_retrieval.py /path/to/locomo_refined.json \
  --dense-mode off

# v0.4 formal local-dense path
python scripts/eval_locomo_retrieval.py /path/to/locomo_refined.json \
  --dense-mode required --dense-cache-dir /path/to/fastembed-cache
```

All runs use `AML_LLM_MODE=off`, candidate limit 400, the same source file, and no answer-generation model. `all_recall@k` requires every annotated evidence message to be visible within the first `k` returned blocks. `evidence_recall@k` is micro recall across individual annotated evidence messages.

## Full-data comparison

The tagged `v0.3.0` implementation and the formal v0.4 local-dense path were replayed over all 578 eligible questions and 5,882 source messages.

| Retriever / metric | @1 | @5 | @10 | @20 | @50 | @100 |
|---|---:|---:|---:|---:|---:|---:|
| v0.3 evidence recall | 15.05% | 28.90% | 36.57% | 47.65% | 64.54% | 86.06% |
| **v0.4 evidence recall** | **24.47%** | **46.81%** | **59.28%** | **70.08%** | **84.30%** | **86.70%** |
| v0.3 any-evidence recall | 28.20% | 48.44% | 58.65% | 71.28% | 82.18% | **94.64%** |
| v0.4 any-evidence recall | **41.52%** | **66.61%** | **76.30%** | **84.60%** | **92.21%** | 93.43% |
| v0.3 all-evidence recall | 18.51% | 32.01% | 37.72% | 45.67% | 58.30% | 79.58% |
| **v0.4 all-evidence recall** | **26.99%** | **45.50%** | **55.36%** | **64.71%** | **79.07%** | **82.53%** |

The largest effect is earlier placement: v0.4 improves evidence recall by 22.71 percentage points at @10 and 22.44 points at @20 while retaining a small positive change at @100. Any-evidence @100 is 1.21 points lower, which is disclosed rather than hidden; the more demanding all-evidence and micro-evidence metrics both improve at @100.

| Public category / all-evidence metric | v0.3 @10 | v0.4 @10 | v0.3 @100 | v0.4 @100 |
|---|---:|---:|---:|---:|
| Category 1 | 9.86% | **27.23%** | 63.85% | **70.42%** |
| Category 2 | 61.20% | **77.93%** | 92.98% | **93.31%** |
| Category 3 | 21.21% | **43.94%** | 69.70% | **72.73%** |

The full v0.4 replay took 671.88 seconds on the development Mac CPU. This includes synchronous local embedding, SQLite writes, and 578 searches at `top_k=100`; it is a hardware-specific reproducibility observation, not a deployment latency guarantee.

## Controlled 68-question A/B

This smaller check uses conversation 0 only (68 eligible questions) so all three configurations can be iterated under identical conditions. It was used for engineering decisions; it is not presented as a statistically complete benchmark.

| Retriever | Evidence @1 | @5 | @10 | @20 | @50 | @100 |
|---|---:|---:|---:|---:|---:|---:|
| v0.3.0 frozen baseline | 19.19% | 32.32% | 40.40% | 54.55% | 76.77% | 96.97% |
| v0.4.0 lexical fallback | 24.24% | 50.51% | 59.60% | 70.71% | 93.94% | 93.94% |
| v0.4.0 local BGE + lexical | **29.29%** | **55.56%** | **69.70%** | **79.80%** | **95.96%** | **96.97%** |

On this controlled slice, the formal v0.4 path moves substantially more evidence into the early context without reducing @100 evidence recall. Category-level `all_recall@10` changed from 8.33% to 37.50% for category 1, 66.67% to 83.33% for category 2, and 0% to 75.00% for category 3. Category labels belong to the public dataset and are not used by the retriever.

## LongMemEval-S sanity check

The official cleaned LongMemEval-S file contains six question types. A deliberately small check selected one record per type (six questions, 2,724 source messages) and measured whether an annotated answer session was returned. This is only a cross-dataset regression check because six questions are not statistically useful.

| Retriever | Session recall @1 | @5 | @100 |
|---|---:|---:|---:|
| v0.3.0 frozen baseline | 83.33% | 100% | 100% |
| v0.4.0 local BGE + lexical | **100%** | 100% | 100% |

Every sampled type—knowledge update, multi-session, temporal reasoning, single-session user, single-session assistant, and single-session preference—reached @100 in both versions. The v0.4 run took 540.57 seconds on the development Mac CPU, almost entirely due to synchronous contextual embedding of long Add messages. This discloses a real quality/ingestion-cost tradeoff; it is not evidence of a broad LongMemEval score improvement.

## Interpretation limits

- Retrieval recall is a useful diagnostic, not a substitute for the leaderboard's shared answer model and multi-benchmark judge.
- The controlled slice is small; the full-data result above is the primary public retrieval check.
- Results do not imply a guaranteed leaderboard rank. Hidden benchmarks, answer quality, latency, deployment limits, and later submissions can change the outcome.
- Local contextual embedding materially increases Add cost on long-message corpora; production evaluation should retain the documented `best_effort` fallback.
- No public questions, answers, evidence IDs, or dataset records are packaged in the service image.
