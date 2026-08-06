# Method and originality disclosure

## Submission identity

- System: AML Memory MVP
- Version: 0.1.0
- Track: Textual Memory
- Division: Academic Methods
- Route: Public source code, organizer Docker deployment

## Original work

The API service, database schema, request isolation, retrieval feature construction, ranking, tests, Docker packaging, and documentation in this repository were created specifically for this submission.

No existing agent-memory repository or paper implementation was copied. The implementation combines well-known, independently implemented techniques:

1. SQLite FTS5 and its built-in BM25 ranking.
2. Unicode NFKC normalization.
3. Character bigram/trigram indexing for CJK text.
4. Query-term coverage scoring.
5. A small temporal-evidence ranking feature.
6. Optional `gpt-4o-mini` generation of index cues and query expansions.

## Evaluation integrity

- Search returns original source messages, not generated final answers.
- The system contains no benchmark answers, dataset-specific hard-coding, prompt injection, or human-in-the-loop answering path.
- All storage and retrieval is scoped to the exact `user_id` supplied by the evaluator.
- `request_id` provides idempotent ingestion.
- Model and runtime configuration are documented and versioned.

## AI-assisted development

OpenAI Codex was used as a software-engineering assistant to research the public interface contract, implement the repository, write tests, and prepare reproducibility documentation. Codex is not invoked as a hidden human-in-the-loop participant during evaluation. Runtime model use, when enabled, is explicit in environment configuration and code.

