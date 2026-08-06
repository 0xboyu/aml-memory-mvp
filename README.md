# AML Memory MVP

A small, reproducible, evidence-only memory system for the **Textual Memory / Academic Methods** track of the 2026 Agent Memory Challenge.

The service implements the current synchronous `Add` and `Search` contract. It stores every source message with strict `user_id` isolation, indexes English and CJK text with SQLite FTS5 plus character n-grams, and returns ranked source evidence. It deliberately does **not** generate final answers.

## Design goals

- Contract correctness before leaderboard optimization.
- Original source evidence in every Search result.
- Exact `user_id` isolation with no cross-sample state.
- Idempotent Add requests.
- Reproducible Docker deployment with no external database.
- Optional, auditable `gpt-4o-mini` indexing cues for the current Full-run rule.

## Architecture

```text
Add messages
    ├─ optional gpt-4o-mini index cues (no answer generation)
    ├─ deterministic English/CJK lexical features
    └─ SQLite records + FTS5 index, partitioned by user_id

Search query
    ├─ optional gpt-4o-mini query expansion (no answer generation)
    ├─ FTS5 BM25 candidate retrieval
    ├─ lexical coverage + temporal evidence scoring
    └─ top_k original message evidence
```

## API

The evaluator may configure either the short paths or aliases:

- `GET /health`
- `POST /add` or `POST /v1/memory/add`
- `POST /search` or `POST /v1/memory/search`

### Add

```json
{
  "request_id": "eval:run:dataset:sample:chunk-0",
  "messages": [
    {
      "role": "user",
      "timestamp": 1704067200000,
      "content": "memory text"
    }
  ],
  "user_id": "eval:run:dataset:sample",
  "session_id": "eval:run:session:0"
}
```

The response is sent only after every message is persisted and immediately searchable:

```json
{
  "success": true,
  "request_id": "eval:run:dataset:sample:chunk-0",
  "user_id": "eval:run:dataset:sample",
  "session_id": "eval:run:session:0"
}
```

### Search

```json
{
  "query": "Which answer best matches the memory?",
  "options": ["A. First", "B. Second"],
  "user_id": "eval:run:dataset:sample",
  "top_k": 100
}
```

```json
{
  "data": [
    {
      "id": "mem_...",
      "content": "[user] original source evidence",
      "score": 0.91,
      "created_at": "2026-07-01T12:00:00Z"
    }
  ]
}
```

## Run with Docker

Local deterministic mode, with no model credential:

```bash
docker build -t aml-memory-mvp:0.1.0 .
docker run --rm -p 8000:8000 \
  -e AML_LLM_MODE=off \
  -v aml-memory-data:/data \
  aml-memory-mvp:0.1.0
```

Formal-rule mode, which refuses Add/Search unless `gpt-4o-mini` is available:

```bash
docker run --rm -p 8000:8000 \
  -e AML_LLM_MODE=required \
  -e OPENAI_MODEL=gpt-4o-mini \
  -e OPENAI_API_KEY \
  -v aml-memory-data:/data \
  aml-memory-mvp:0.1.0
```

Do not put credentials in the image, repository, URL, screenshots, or logs.

## Run without Docker

Python 3.10 or later is required.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
AML_LLM_MODE=off uvicorn app.main:app --host 0.0.0.0 --port 8000
```

In another terminal:

```bash
python scripts/smoke.py
pytest
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `AML_DATABASE_PATH` | `data/memory.db` | SQLite database path |
| `AML_LLM_MODE` | `off` | `off`, `best_effort`, or `required` |
| `AML_API_KEY` | empty | Optional Add/Search authentication |
| `OPENAI_API_KEY` | empty | Runtime-only model credential |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model locked for current Full rule |
| `OPENAI_BASE_URL` | OpenAI v1 | Compatible API base URL |
| `AML_CANDIDATE_LIMIT` | `400` | Retrieval candidates before reranking |

When `AML_API_KEY` is set, both `Authorization: Bearer`, `Authorization: Token`, and `X-Api-Key` are accepted. `/health` stays public.

## Reproducibility

GitHub Actions runs unit tests and a Docker-level Add/Search smoke test on every push. The system uses a single worker by default because SQLite coordinates all concurrent requests through WAL and a 60-second busy timeout. The evaluator may still call the service concurrently.

For a formal submission, bind the score to the public Git commit and the image tag `0.1.0`. Do not change that version after a Full run is accepted.

## Originality and disclosure

This submission is original glue and retrieval code created for the 2026 Agent Memory Challenge. It does not copy an existing memory-system repository or reproduce a paper implementation. It uses standard information-retrieval techniques:

- SQLite FTS5 BM25 candidate retrieval;
- deterministic Unicode normalization and CJK character n-grams;
- lexical query coverage and light temporal evidence scoring;
- optional LLM-generated indexing/query cues that are never returned as answers.

See [DISCLOSURE.md](DISCLOSURE.md) for the complete statement and [SUBMISSION.md](SUBMISSION.md) for the prepared submission material.

## Data handling

Evaluation memories are stored only in the configured SQLite database. Delete the database or Docker volume within 30 days after the run, unless the organizer gives written permission to retain it longer.

## License

MIT

