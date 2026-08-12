# Prepared evaluation submission

Copy the following technical information into the Agent Memory Leaderboard application. Personal contact fields must be completed by the participant.

## Recommended selections

- Evaluation type: Textual Memory
- Participant division: Academic Methods
- Submission route: Code submission / organizer deployment
- System name: AML Memory MVP
- Version: 0.4.0
- Repository: `https://github.com/0xboyu/aml-memory-mvp`
- License: MIT

## Short method description

AML Memory MVP is an evidence-only long-term memory retriever built for reproducibility and strict evaluation isolation. It persists each source message, lexical features, and local BGE-small vectors in SQLite. Search runs independent core, exact-anchor, semantic, facet, option, lifecycle, bridge, and dense routes; combines them with weighted reciprocal-rank fusion; then applies time direction, session support, lifecycle/rule signals, and facet-aware maximal marginal relevance. A first-hop entity pass recovers compositional evidence, while deletion-aware suppression resolves current state without destroying historical evidence. Search returns bounded, timestamped, merged verbatim evidence blocks with stable source identifiers. Optional gpt-4o-mini calls add per-message retrieval cues and structured query analysis; they never generate final answers.

## Docker build and run

```bash
docker build -t aml-memory-mvp:0.4.0 .
docker run --rm -p 8000:8000 \
  -e AML_DATABASE_PATH=/data/memory.db \
  -e AML_DENSE_MODE=best_effort \
  -e AML_LLM_MODE=best_effort \
  -e OPENAI_MODEL=gpt-4o-mini \
  -e OPENAI_API_KEY \
  -v aml-memory-data:/data \
  aml-memory-mvp:0.4.0
```

## API entrypoints

- Health: `GET /health`
- Add: `POST /add`
- Search: `POST /search`
- Authentication: none for organizer-deployed code; optional `AML_API_KEY` is supported

## Runtime notes

- Python 3.12 Docker base image.
- Persistent path: `/data/memory.db`.
- One Uvicorn worker; SQLite WAL and busy timeout handle concurrent evaluator requests.
- Add is synchronous and returns only when evidence is searchable.
- Search accepts and returns at most Top K 100.
- No external database is required.
- The 67 MB BGE-small ONNX model is preloaded into the image and runs locally on CPU.
- Search evidence is capped at 240,000 characters to protect the shared Answer context.
- gpt-4o-mini JSON output is capped at 256 tokens for Search and 1024 tokens for larger Add batches.
- If the platform supports runtime secret injection, configure a dedicated OpenAI API project with a USD 50 budget ceiling and supply its credential only through an organizer-approved secret channel. Without a credential, `best_effort` mode automatically uses the deterministic retriever and keeps Add/Search available.

## Source and changes disclosure

Original implementation; no existing memory-system codebase was reused. Standard SQLite FTS5/BM25, FastEmbed/BGE-small cosine retrieval, weighted reciprocal-rank fusion, Unicode normalization, stemming, typo fragments, general concept expansion, bridge-entity retrieval, lifecycle/temporal scoring, merged source windows, maximal-marginal-relevance selection, and optional model-generated retrieval cues are disclosed in `DISCLOSURE.md`.

## Information the participant must add

- Full name
- Contact email
- Organization/team, or `Independent`
- GitHub repository URL after publication
- Public display consent choices
- Any organizer-requested model credential delivery method; never put a secret in this file or an email body
