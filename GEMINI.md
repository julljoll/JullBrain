# 🧠 Instrucciones Maestras para Google Antigravity — JullBrain v0.4.0

Este repositorio está configurado y optimizado **exclusivamente para Google Antigravity** como único agente de ingeniería y orquestación.

## Reglas Arquitectónicas Esenciales
1. **Tecnología de IA Exclusiva IBM (100% CPU-Only)**:
   - Extracción documental: `IBM Docling` ejecutándose **únicamente en CPU** (`CUDA_VISIBLE_DEVICES=""`, `AcceleratorDevice.CPU`, auto-detección OCR + `EasyOcrOptions(lang=["es"], use_gpu=False)`).
   - Embeddings: `ibm-granite/granite-embedding-311m-multilingual-r2` (`768` dims, español nativo) en [`jullbrain/granite/embedder.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/embedder.py).
   - Inferencia LLM: `granite3.3:8b` (`ibm-granite/granite-3.3-8b-instruct-GGUF`, Temperatura `0.0 - 0.1`, `seed=42`) en [`jullbrain/granite/rag_engine.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/rag_engine.py).
   - Ciberseguridad Cognitiva: `ibm/granite3.2-guardian:5b` (6 dimensiones + semáforo anti-alucinación) en [`jullbrain/security/guardian_guardrail.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/guardian_guardrail.py).
   - Orquestación & Cuadernos estilo AnythingLLM: **IBM OpenRAG** (`embedded` local o `external` servidor) en [`jullbrain/granite/openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py) y UI `/ui` en `:8080`.
2. **Núcleo Único de Información (`RAG/`)**:
   - Datos brutos: `RAG/datos_brutos/`
   - Salida Markdown + JSON Docling: `RAG/Informacion_docling_rag/`
   - Chunks jerárquicos atómicos por artículo: `RAG/normativas_chunks/`
   - Bóveda local criptográfica de modelos IA: `RAG/modelos_ia/` (`docling/`, `granite_embeddings/`, `granite_llm/`, `granite_guardian/`, `huggingface/`, `torch/`, `ollama/`)
   - Cuadernos estilo AnythingLLM y grafo local: `RAG/notebooks_db/` y `RAG/lightrag_db/`
3. **Únicos 2 Entornos Soportados**:
   - **Local (Windows CPU):** exclusivamente mediante [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat) sobre Python `3.12 - 3.14` (`docling_env`).
   - **Nube (Oracle Cloud Always Free Tier):** únicamente `VM.Standard.A1.Flex` (`4 OCPUs ARM64`, `24 GB RAM`, CPU-Only) en **Podman Rootless** mediante [`deploy_oracle.sh`](file:///c:/VS%20CODE/CODIGO/JullBrain/deploy_oracle.sh), [`Containerfile`](file:///c:/VS%20CODE/CODIGO/JullBrain/Containerfile), [`podman-compose.yml`](file:///c:/VS%20CODE/CODIGO/JullBrain/podman-compose.yml) y [`oracle_config.json`](file:///c:/VS%20CODE/CODIGO/JullBrain/oracle_config.json).
   - Prohibido reintroducir GPU (`CUDA`, `ROCm`, `DirectML`, `VM.GPU.A10.1`), `bge-m3`, `Open WebUI`, `PostgreSQL`, `Chocolatey`, `Streamlit`, instaladores `.exe`/`.spec` o agentes ajenos a Google Antigravity.

Consulta [`.agents/AGENTS.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.agents/AGENTS.md) y los skills en `.agents/skills/` para las directrices detalladas de cada módulo.
