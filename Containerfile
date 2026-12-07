# ==============================================================================
# JullBrain v1.0.0 — Containerfile Oracle Cloud Always Free Tier (ARM64/x86_64 CPU-Only)
# Stack Exclusivo IBM (Docling CPU + DPK + Granite 3.3 + Embedding R2 + Guardian + OpenRAG)
# ==============================================================================
FROM docker.io/library/python:3.12-slim

LABEL maintainer="Jullierms (Jull) — JullBrain Legal-RAG"
LABEL org.opencontainers.image.title="JullBrain Legal-RAG (IBM Stack CPU-Only)"
LABEL org.opencontainers.image.version="1.0.0"
LABEL org.opencontainers.image.vendor="JullBrain"
LABEL io.containers.autoupdate="local"

# 1. Variables Zero-Trust, CPU-Only y Bóveda Local de Modelos IA
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    JULLBRAIN_ENV=oracle_free_tier \
    JULLBRAIN_PORT=8080 \
    CUDA_VISIBLE_DEVICES="" \
    PYTORCH_ENABLE_MPS_FALLBACK=0 \
    JULLBRAIN_MODEL_VAULT=/app/RAG/modelos_ia \
    EASYOCR_MODULE_PATH=/app/RAG/modelos_ia/easyocr \
    HF_HOME=/app/RAG/modelos_ia/huggingface \
    TORCH_HOME=/app/RAG/modelos_ia/torch \
    OLLAMA_MODELS=/app/RAG/modelos_ia/ollama \
    HF_HUB_DISABLE_TELEMETRY=1 \
    DO_NOT_TRACK=1 \
    ANONYMIZED_TELEMETRY=False \
    OMP_NUM_THREADS=4 \
    MKL_NUM_THREADS=4

# 2. Dependencias del sistema para IBM Docling (CPU) y PyMuPDF
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# 3. Usuario no privilegiado compatible con Podman Rootless (--userns=keep-id)
RUN groupadd -g 10001 jullbrain && \
    useradd -u 10001 -g jullbrain -m -s /bin/bash jullbrain

WORKDIR /app

# 4. Instalación de dependencias Python (CPU-Only para OCI Always Free)
COPY requirements_oracle.txt /app/requirements_oracle.txt
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r /app/requirements_oracle.txt

# 5. Copia del código fuente y estructura del núcleo RAG/
COPY --chown=jullbrain:jullbrain . /app

RUN mkdir -p \
    /app/RAG/datos_brutos \
    /app/RAG/Informacion_docling_rag \
    /app/RAG/normativas_chunks \
    /app/RAG/modelos_ia/docling \
    /app/RAG/modelos_ia/easyocr \
    /app/RAG/modelos_ia/granite_embeddings \
    /app/RAG/modelos_ia/granite_llm \
    /app/RAG/modelos_ia/granite_guardian \
    /app/RAG/modelos_ia/huggingface \
    /app/RAG/modelos_ia/torch \
    /app/RAG/modelos_ia/ollama \
    /app/RAG/notebooks_db \
    /app/RAG/lightrag_db \
    /app/RAG/dictamenes_preliminares \
    /app/logs && \
    chown -R jullbrain:jullbrain /app && \
    chmod -R g+rwX /app/RAG /app/logs

USER jullbrain

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -fsS http://localhost:8080/health || exit 1

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
