# 🧠 Instrucciones Maestras para Google Antigravity — JullBrain v1.0.0

Este repositorio está configurado y optimizado **exclusivamente para Google Antigravity** como único agente de ingeniería y orquestación.

## Reglas Arquitectónicas Esenciales
1. **Tecnología de IA Exclusiva IBM (Autoconfiguración Adaptativa GPU compatible / CPU)**:
   - Extracción documental (PDF, Word e Imágenes): `IBM Docling` en [`jullbrain/transforms/docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py) seleccionando automáticamente **GPU compatible** (`AcceleratorDevice.CUDA` / `MPS`) si existe en el equipo o **CPU** (`AcceleratorDevice.CPU`) como fallback:
     - Auto-detección OCR sobre muestra distribuida de hasta 20 páginas (`>=80%` páginas digitales limpias y verificación de capa OCR heredada corrupta) y soporte completo para imágenes (`InputFormat.IMAGE`: `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.bmp`, `.webp`) con `force_full_page_ocr=True`.
     - Motor OCR en español: `EasyOcrOptions(lang=["es"], use_gpu=auto, model_storage_directory="RAG/modelos_ia/easyocr")` si `easyocr` está instalado, con fallback automático a `RapidOcrOptions(backend="torch")`.
     - Resolución segura de bóveda: `DOCLING_ARTIFACTS_PATH` solo se activa si existen archivos `*.safetensors` en `RAG/modelos_ia/docling/`; en caso contrario descarga automáticamente en `HF_HOME` (`RAG/modelos_ia/huggingface/`).
     - Puerta forense de completitud (`check_md_completeness()`): prohíbe fallback silencioso sin OCR, impide guardar `.md` vacíos, truncados o con artículos colapsados y marca en [`jullbrain/interfaces/cli.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/cli.py) los archivos corruptos como `🔴 No convertido [Corrupto]` para reconversión.
   - Embeddings: `ibm-granite/granite-embedding-311m-multilingual-r2` (`768` dims, español nativo, Auto GPU/CPU) en [`jullbrain/granite/embedder.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/embedder.py).
   - Inferencia LLM: `granite3.3:8b` (`ibm-granite/granite-3.3-8b-instruct-GGUF`, Temperatura `0.0 - 0.1`, `seed=42`) en [`jullbrain/granite/rag_engine.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/rag_engine.py).
   - Ciberseguridad Cognitiva: `ibm/granite3.2-guardian:5b` (6 dimensiones + semáforo anti-alucinación) en [`jullbrain/security/guardian_guardrail.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/guardian_guardrail.py).
   - Orquestación & Cuadernos estilo AnythingLLM: **IBM OpenRAG** (`embedded` local o `external` servidor) en [`jullbrain/granite/openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py) y UI `/ui` en `:8080`.
2. **Autoconfiguración Universal de Hardware (GPU / CPU) & Controles en Vivo**:
   - Prueba y ajuste automático al arrancar en [`jullbrain/runtime/configuracion_hardware.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/configuracion_hardware.py) (invocado como paso `[1/4]` desde [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat) y delegado por [`jullbrain/runtime/cpu_profiler.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/cpu_profiler.py)): prueba compatibilidad real de GPU (`CUDA`/`MPS`), detecta CPU, núcleos, RAM y disco en cualquier dispositivo, asignando perfiles (`gpu_acelerado`, `ligero`, `estandar`, `alto_rendimiento`, `oracle_arm64_free`), hilos óptimos y `JULLBRAIN_BATCH_PAGES` (usando GPU compatible si existe o CPU automáticamente; opcional `JULLBRAIN_FORCE_CPU=1`).
   - Progreso en vivo con **barra de progreso + ETA**, modos optimizados (`--solo-texto`, `--solo-ocr`, `--marcar-corruptos`) y controles interactivos **`[P]` Pausar**, **`[R]` Reanudar** y **`[C]` Cancelar** con checkpoints por modo en `.conversion_cache/` (código de salida `130`).
3. **Núcleo Único de Información (`RAG/`)**:
   - Datos brutos: `RAG/datos_brutos/`
   - Salida Markdown + JSON Docling: `RAG/Informacion_docling_rag/`
   - Chunks jerárquicos atómicos por artículo y estructurales por expediente: `RAG/normativas_chunks/`
   - Bóveda local criptográfica de modelos IA: `RAG/modelos_ia/` (`docling/`, `easyocr/`, `granite_embeddings/`, `granite_llm/`, `granite_guardian/`, `huggingface/`, `torch/`, `ollama/`)
   - Cuadernos estilo AnythingLLM y grafo local: `RAG/notebooks_db/` y `RAG/lightrag_db/`
4. **Únicos 2 Entornos Soportados**:
   - **Local (Windows / Linux — Auto GPU compatible / CPU):** exclusivamente mediante [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat) (con barra de progreso de arranque `25%–100%`, UTF-8 sin BOM + CRLF) sobre Python `3.12 - 3.14` (`docling_env`).
   - **Nube (Oracle Cloud Always Free Tier):** únicamente `VM.Standard.A1.Flex` (`4 OCPUs ARM64`, `24 GB RAM`) en **Podman Rootless** mediante [`deploy_oracle.sh`](file:///c:/VS%20CODE/CODIGO/JullBrain/deploy_oracle.sh), [`Containerfile`](file:///c:/VS%20CODE/CODIGO/JullBrain/Containerfile), [`podman-compose.yml`](file:///c:/VS%20CODE/CODIGO/JullBrain/podman-compose.yml) y [`oracle_config.json`](file:///c:/VS%20CODE/CODIGO/JullBrain/oracle_config.json).
   - Prohibido reintroducir `VM.GPU.A10.1` en Oracle Free Tier, `bge-m3`, `Open WebUI`, `PostgreSQL`, `Chocolatey`, `Streamlit`, instaladores `.exe`/`.spec` o agentes ajenos a Google Antigravity.

Consulta [`.agents/AGENTS.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.agents/AGENTS.md) y los skills en `.agents/skills/` para las directrices detalladas de cada módulo.
