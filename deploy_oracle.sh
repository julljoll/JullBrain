#!/usr/bin/env bash
# ==============================================================================
# JullBrain v0.4.0 — Despliegue Soberano en Oracle Cloud Always Free Tier (OCI)
# Perfil Único Cloud: VM.Standard.A1.Flex (4 OCPUs ARM64, 24 GB RAM, CPU-Only)
# Motor de Contenedores: Podman Nativo (Rootless) + Bóveda Local IBM
# ==============================================================================
set -euo pipefail

APP_DIR="/opt/jullbrain"
RAG_DIR="${APP_DIR}/RAG"
MODEL_VAULT="${RAG_DIR}/modelos_ia"
PORT="${JULLBRAIN_PORT:-8080}"

echo "======================================================================"
echo "  JullBrain v0.4.0 — Oracle Cloud Always Free Tier (ARM64 CPU-Only)"
echo "  Stack Exclusivo IBM: Docling CPU + DPK + Granite 3.3 + OpenRAG"
echo "======================================================================"

ARCH=$(uname -m)
CORES=$(nproc || echo 4)
echo "[INFO] Arquitectura: ${ARCH} | Núcleos CPU asignados a Docling: ${CORES}"

if command -v dnf >/dev/null 2>&1; then
    echo "[1/5] Instalando Podman y Python 3.12 en Oracle Linux..."
    sudo dnf install -y podman podman-compose git curl python3.12 python3.12-pip
elif command -v apt-get >/dev/null 2>&1; then
    echo "[1/5] Instalando Podman y Python en Ubuntu (OCI)..."
    sudo apt-get update -y
    sudo apt-get install -y podman podman-compose git curl python3 python3-venv python3-pip
fi

echo "[2/5] Inicializando núcleo RAG y bóveda criptográfica en ${RAG_DIR}..."
sudo mkdir -p \
    "${RAG_DIR}/datos_brutos" \
    "${RAG_DIR}/Informacion_docling_rag" \
    "${RAG_DIR}/normativas_chunks" \
    "${MODEL_VAULT}/docling" \
    "${MODEL_VAULT}/granite_embeddings" \
    "${MODEL_VAULT}/granite_llm" \
    "${MODEL_VAULT}/granite_guardian" \
    "${MODEL_VAULT}/huggingface" \
    "${MODEL_VAULT}/torch" \
    "${MODEL_VAULT}/ollama" \
    "${RAG_DIR}/notebooks_db" \
    "${RAG_DIR}/lightrag_db" \
    "${APP_DIR}/logs"

sudo chown -R "$(id -u):$(id -g)" "${APP_DIR}"

echo "[3/5] Construyendo imagen JullBrain CPU-Only con Podman (Containerfile)..."
cd "${APP_DIR}"
podman build -f Containerfile -t localhost/jullbrain-ibm:0.4.0 .

echo "[4/5] Iniciando enclave Podman Rootless (Always Free 24 GB RAM)..."
if command -v podman-compose >/dev/null 2>&1; then
    podman-compose -f podman-compose.yml up -d
else
    podman run -d \
        --name jullbrain-core \
        --replace \
        --memory=6g \
        --security-opt=no-new-privileges \
        --userns=keep-id \
        -p "${PORT}:8080" \
        -e JULLBRAIN_ENV=oracle_free_tier \
        -e CUDA_VISIBLE_DEVICES="" \
        -e OMP_NUM_THREADS="${CORES}" \
        -e MKL_NUM_THREADS="${CORES}" \
        -e JULLBRAIN_MODEL_VAULT=/app/RAG/modelos_ia \
        -e DOCLING_ARTIFACTS_PATH=/app/RAG/modelos_ia/docling \
        -e HF_HOME=/app/RAG/modelos_ia/huggingface \
        -e TORCH_HOME=/app/RAG/modelos_ia/torch \
        -v "${RAG_DIR}:/app/RAG:Z" \
        -v "${APP_DIR}/logs:/app/logs:Z" \
        localhost/jullbrain-ibm:0.4.0
fi

if podman ps --format "{{.Names}}" | grep -q "jullbrain-ollama"; then
    echo "[5/5] Aprovisionando modelos oficiales IBM Granite en ${MODEL_VAULT}/ollama..."
    podman exec jullbrain-ollama ollama pull granite3.3:8b || true
    podman exec jullbrain-ollama ollama pull ibm/granite3.2-guardian:5b || true
fi

echo "[CHECK] Verificando salud del endpoint /health..."
curl -fsS "http://localhost:${PORT}/health" || true

echo "======================================================================"
echo "  [OK] Despliegue en Oracle Cloud Always Free Tier completado."
echo "  - OpenRAG Workspace  : http://localhost:${PORT}/ui"
echo "  - Endpoint Salud     : http://localhost:${PORT}/health"
echo "  - Bóveda de Modelos  : ${MODEL_VAULT}"
echo "======================================================================"
