# Method and originality disclosure

## Submission identity

- System: AML Memory MVP
- Version: 0.4.0
- Track: Textual Memory
- Division: Academic Methods
- Route: Public source code, organizer Docker deployment

## Original work

The API service, database schema, request isolation, retrieval feature construction, ranking, tests, Docker packaging, and documentation in this repository were created specifically for this submission.

No existing agent-memory repository or paper implementation was copied. The implementation combines well-known, independently implemented techniques:

1. SQLite FTS5 and its built-in BM25 ranking.
2. Unicode NFKC normalization.
3. Porter stemming, bounded English character fragments for typo tolerance, and character bigram/trigram indexing for CJK text.
4. General-purpose concept groups for common preference, career, family, health, travel, time, and other memory vocabulary; these contain no benchmark questions or stored answers.
5. Local `BAAI/bge-small-en-v1.5` embeddings executed through FastEmbed/ONNX Runtime and persisted as normalized float vectors in SQLite.
6. Independent core, exact-anchor, semantic, facet, option, lifecycle, bridge, and dense routes combined by weighted reciprocal-rank fusion.
7. First-hop entity extraction followed by a bounded second-pass search for relational/compositional evidence.
8. Informative-term coverage, session support, phrase overlap, answer-option evidence, and exact date/number anchors.
9. Temporal-intent handling for latest, earliest, point-in-time, and sequence questions, including correction/update signals.
10. Deletion-aware suppression of older matching values for current-state queries, while governance/history queries retain the original evidence.
11. Source-order-safe adaptive context expansion and merged verbatim blocks that avoid repeated source lines.
12. Incremental maximal-marginal-relevance selection that rewards complementary terms and query facets while suppressing echoes.
13. Timestamp rendering inside returned source evidence so the shared Answer model can reason about chronology without relying on hidden metadata.
14. Optional `gpt-4o-mini` per-message index cues and Search-time retrieval terms, evidence facets, modes, sensitivity, and temporal intent.

## Evaluation integrity

- Search returns original source messages, not generated final answers.
- The system contains no benchmark answers, dataset-specific hard-coding, prompt injection, or human-in-the-loop answering path.
- Public benchmark replay scripts measure generic evidence recall during development; benchmark records and answers are not packaged in the image or repository.
- All storage and retrieval is scoped to the exact `user_id` supplied by the evaluator.
- `request_id` provides idempotent ingestion.
- Model and runtime configuration are documented and versioned.
- Optional-model Search analysis is capped at 256 output tokens and Add indexing at 1024; challenge credentials must use a separate API project with a USD 50 budget ceiling.
- The dense model is local, contains no evaluation memories, and is preloaded into the image; `best_effort` mode falls back to the lexical route if ONNX cannot initialize.

## AI-assisted development

OpenAI Codex was used as a software-engineering assistant to research the public interface contract, implement the repository, write tests, and prepare reproducibility documentation. Codex is not invoked as a hidden human-in-the-loop participant during evaluation. Runtime model use, when enabled, is explicit in environment configuration and code.
