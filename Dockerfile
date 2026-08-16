FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AML_DATABASE_PATH=/data/memory.db \
    AML_DENSE_MODE=best_effort \
    AML_DENSE_CACHE_DIR=/opt/fastembed-cache \
    AML_EVIDENCE_GATE=off \
    AML_TEMPORAL_STATE_MODE=off \
    AML_DERIVED_MEMORY_MODE=off \
    AML_PATH_VALIDATION_MODE=off \
    AML_PROCEDURAL_MODE=off \
    AML_CAPABILITY_ROUTER_MODE=deterministic \
    AML_ACTIVE_SEARCH_MODE=off

WORKDIR /app

RUN groupadd --system aml && useradd --system --gid aml --home-dir /app aml \
    && mkdir -p /data && chown aml:aml /data

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Bake the small CPU ONNX model into the image so evaluation never depends on
# a first-request network download. Dense retrieval remains best-effort and the
# lexical path continues to work if the runtime cannot initialize ONNX.
RUN mkdir -p /opt/fastembed-cache \
    && python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5', cache_dir='/opt/fastembed-cache')" \
    && chown -R aml:aml /opt/fastembed-cache

COPY app ./app
COPY scripts ./scripts

USER aml
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
