# Prepared evaluation submission

Copy the following technical information into the Agent Memory Leaderboard application. Personal contact fields must be completed by the participant.

## Recommended selections

- Evaluation type: Textual Memory
- Participant division: Academic Methods
- Submission route: Code submission / organizer deployment
- System name: AML Memory MVP
- Version: 0.1.0
- Repository: `https://github.com/0xboyu/aml-memory-mvp`
- License: MIT

## Short method description

AML Memory MVP is an evidence-only long-term memory retriever built for reproducibility and strict evaluation isolation. It persists each source message in SQLite, creates deterministic English and CJK lexical features, retrieves candidates with FTS5 BM25, and reranks with query coverage and light temporal evidence signals. Optional gpt-4o-mini calls add retrieval cues during Add and query expansion during Search; they never generate final answers. Search returns ranked original source evidence only.

## Docker build and run

```bash
docker build -t aml-memory-mvp:0.1.0 .
docker run --rm -p 8000:8000 \
  -e AML_DATABASE_PATH=/data/memory.db \
  -e AML_LLM_MODE=required \
  -e OPENAI_MODEL=gpt-4o-mini \
  -e OPENAI_API_KEY \
  -v aml-memory-data:/data \
  aml-memory-mvp:0.1.0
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

## Source and changes disclosure

Original implementation; no existing memory-system codebase was reused. Standard SQLite FTS5/BM25, Unicode normalization, CJK n-grams, lexical coverage ranking, and optional model-generated retrieval cues are disclosed in `DISCLOSURE.md`.

## Information the participant must add

- Full name
- Contact email
- Organization/team, or `Independent`
- GitHub repository URL after publication
- Public display consent choices
- Any organizer-requested model credential delivery method; never put a secret in this file or an email body
