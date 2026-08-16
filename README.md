# AML Memory MVP

A reproducible, evidence-only memory system for the **Textual Memory / Academic Methods** track of the 2026 Agent Memory Challenge. Version 0.5 keeps the frozen v0.4 hybrid retriever and adds a capability-aware sensitive-evidence router that survived both pre-registered diagnostics and broad public regression. Six additional capability primitives remain opt-in research controls because their local gains did not all generalize safely. The final answer stays outside the memory service.

The service implements the current synchronous `Add` and `Search` contract. It stores every source message with strict `user_id` isolation, indexes English and CJK text with SQLite FTS5 plus character n-grams, and optionally embeds one-turn contextual views with the CPU-sized `BAAI/bge-small-en-v1.5` ONNX model. Search returns ranked source evidence and deliberately does **not** generate final answers.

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
    ├─ optional per-message gpt-4o-mini index cues (no answer generation)
    ├─ deterministic English/CJK lexical features
    ├─ local contextual BGE-small passage vectors
    └─ SQLite records + FTS5/vector indexes, partitioned by user_id

Search query
    ├─ optional gpt-4o-mini facets, modes, query expansion, and time intent
    ├─ capability classification and concrete sensitive-category compatibility
    ├─ core, anchor, facet, option, lifecycle, and local-dense routes
    ├─ weighted reciprocal-rank fusion plus bridge-entity second pass
    ├─ time direction, session support, lifecycle, rule, and evidence-set reranking
    ├─ deletion-aware current-state suppression and complementary MMR
    └─ top_k timestamped, bounded, merged verbatim evidence blocks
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
      "content": "[user | 2026-07-01T12:00:00Z] original source evidence",
      "score": 0.91,
      "created_at": "2026-07-01T12:00:00Z"
    }
  ]
}
```

## Run with Docker

Local deterministic mode, with no model credential:

```bash
docker build -t aml-memory-mvp:0.5.0 .
docker run --rm -p 8000:8000 \
  -e AML_LLM_MODE=off \
  -e AML_DENSE_MODE=off \
  -v aml-memory-data:/data \
  aml-memory-mvp:0.5.0
```

Resilient formal-evaluation mode. It uses `gpt-4o-mini` when a runtime
credential is injected and otherwise continues with the local hybrid retriever:

```bash
docker run --rm -p 8000:8000 \
  -e AML_LLM_MODE=best_effort \
  -e AML_DENSE_MODE=best_effort \
  -e OPENAI_MODEL=gpt-4o-mini \
  -e OPENAI_API_KEY \
  -v aml-memory-data:/data \
  aml-memory-mvp:0.5.0
```

Do not put credentials in the image, repository, URL, screenshots, or logs.

## Run without Docker

Python 3.10 or later is required.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
AML_LLM_MODE=off AML_DENSE_MODE=off uvicorn app.main:app --host 0.0.0.0 --port 8000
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
| `AML_DENSE_MODE` | `best_effort` | Local BGE-small dense route: `off`, `best_effort`, or `required` |
| `AML_DENSE_MODEL` | `BAAI/bge-small-en-v1.5` | FastEmbed text model baked into the image |
| `AML_DENSE_CACHE_DIR` | `data/fastembed-cache` | Model cache; Docker uses `/opt/fastembed-cache` |
| `AML_DENSE_CANDIDATE_LIMIT` | `256` | Dense candidates before fusion |
| `AML_DENSE_MIN_SIMILARITY` | `0.40` | Minimum cosine score for dense-only evidence |
| `AML_RRF_K` | `60` | Reciprocal-rank-fusion smoothing constant |
| `AML_RESULT_LIMIT` | `100` | Hard result ceiling, also bounded by requested `top_k` |
| `AML_CAPABILITY_ROUTER_MODE` | `deterministic` | Release-safe sensitive evidence routing; `off` restores v0.4 behavior |
| `AML_EVIDENCE_GATE` | `off` | Experimental evidence sufficiency/disclosure gate |
| `AML_TEMPORAL_STATE_MODE` | `off` | Experimental effective-time/state ranking |
| `AML_DERIVED_MEMORY_MODE` | `off` | Experimental raw-linked atomic index/projection |
| `AML_PATH_VALIDATION_MODE` | `off` | Experimental raw-evidence path validation |
| `AML_PROCEDURAL_MODE` | `off` | Experimental procedural evidence packaging |
| `AML_ACTIVE_SEARCH_MODE` | `off` | Experimental bounded active evidence search |
| `AML_API_KEY` | empty | Optional Add/Search authentication |
| `OPENAI_API_KEY` | empty | Runtime-only model credential |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model locked for current Full rule |
| `OPENAI_BASE_URL` | OpenAI v1 | Compatible API base URL |
| `AML_CANDIDATE_LIMIT` | `400` | Retrieval candidates before reranking |
| `AML_MAX_OUTPUT_CHARS` | `240000` | Evidence-output safety budget for the shared Answer context |

The optional LLM path makes at most one bounded JSON call per Add request and one per Search request. Search analysis is capped at 256 output tokens; Add indexing is capped dynamically between 256 and 1024 tokens according to batch size. Dense embeddings run locally and require no API key. For the challenge run, use a dedicated OpenAI API project with a monthly budget no higher than USD 50. The application does not embed credentials or silently switch to another hosted model.

When `AML_API_KEY` is set, both `Authorization: Bearer`, `Authorization: Token`, and `X-Api-Key` are accepted. `/health` stays public.

## Reproducibility

GitHub Actions runs unit tests and a Docker-level Add/Search smoke test on every push. The system uses a single worker by default because SQLite coordinates all concurrent requests through WAL and a 60-second busy timeout. The evaluator may still call the service concurrently.

Optional retrieval-only development checks can be run against separately downloaded public datasets. They use evidence/session annotations only, never answer labels, and the datasets are not packaged with the service:

```bash
python scripts/eval_locomo_retrieval.py /path/to/locomo10.json
python scripts/eval_locomo_retrieval.py /path/to/locomo10.json \
  --dense-mode required --dense-cache-dir /path/to/fastembed-cache
python scripts/eval_longmemeval_retrieval.py /path/to/longmemeval_s_cleaned.json --per-type 1
```

See [BENCHMARKS.md](BENCHMARKS.md) for frozen v0.3 references and controlled v0.4 A/B results. See [V05_RESEARCH_REPORT.md](V05_RESEARCH_REPORT.md) for the v0.5 hypothesis registry, public external validation, release decision, and interpretation limits. [V05_COMPLETION_AUDIT.md](V05_COMPLETION_AUDIT.md) maps the requested deliverables to authoritative evidence and names the remaining publication gates.

For a formal submission, first bind a Light result to an immutable public Git commit and image tag. Do not move that tag after an evaluation is accepted. The existing `v0.3.0` tag and `codex/v0.4` branch remain unchanged.

## Originality and disclosure

This submission is original glue and retrieval code created for the 2026 Agent Memory Challenge. It does not copy an existing memory-system repository or reproduce a paper implementation. It uses standard information-retrieval techniques:

- SQLite FTS5 BM25 candidate retrieval;
- local FastEmbed/BGE-small dense retrieval with normalized cosine similarity;
- multi-route weighted reciprocal-rank fusion and session-support scoring;
- deterministic Unicode normalization, Porter stemming, typo fragments, and CJK character n-grams;
- general concept expansion and source-order-safe adjacent-turn retrieval;
- first-hop entity extraction followed by a bounded second-hop retrieval pass;
- informative-term coverage, exact date/number anchors, and option-aware scoring;
- latest/earliest/sequence intent with correction, deletion, and current-state governance;
- incremental maximal-marginal-relevance selection for complementary multi-hop evidence;
- bounded merged verbatim evidence blocks with stable source identifiers and no duplicated windows;
- optional per-message indexing cues and structured query facets/modes that are never returned as answers.

See [DISCLOSURE.md](DISCLOSURE.md) for the complete statement and [SUBMISSION.md](SUBMISSION.md) for the prepared submission material.

## Data handling

Evaluation memories are stored only in the configured SQLite database. Delete the database or Docker volume within 30 days after the run, unless the organizer gives written permission to retain it longer.

## License

MIT
