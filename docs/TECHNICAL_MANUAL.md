# Manual Técnico — JullBrain `v0.4.0` (100% IBM · CPU-Only)

---

## 🏛️ 1. Arquitectura del Sistema

**JullBrain & UMIF `v0.4.0`** es una plataforma soberana de Inteligencia Documental Jurídica e Informática Forense diseñada exclusivamente para **1. Local (Windows CPU)** y **2. Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 CPU-Only con Podman)**.

### Componentes Principales:

1. **Iniciador Local, Consola TUI y OpenRAG Workspace (`/ui`):**
   - **[`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat):** Configura variables `CPU-Only` (`CUDA_VISIBLE_DEVICES=""`), rutas `RAG/modelos_ia/`, repara `docling_env` sobre Python `3.12–3.14` y lanza la consola o el Workspace web.
   - **[`jullbrain/interfaces/cli.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/cli.py):** Consola interactiva (`Rich`) con visor de cadena `HMAC-SHA256` desde `logs/audit_forensic.jsonl`.
   - **[`jullbrain/interfaces/api.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/api.py):** Servidor FastAPI Zero-Trust (`:8080`) con CSP estricta y Workspace SPA estilo AnythingLLM en `GET /ui`.

2. **Ingesta Documental en CPU y Pipeline IBM DPK:**
   - **[`docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py):** `AcceleratorDevice.CPU`, auto-detección OCR (`detect_pdf_needs_ocr`) y `EasyOcrOptions(lang=["es"], use_gpu=False)`.
   - **[`legalizer.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legalizer.py) & [`legal_chunker.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legal_chunker.py):** Limpieza de cabeceras repetidas de Gaceta Oficial, jerarquía venezolana completa y chunks atómicos 1:1 por artículo.
   - **[`validator.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/validator.py):** Doble validación cruzada Markdown vs PDF original con PyMuPDF (`cross_validate_against_pdf`).

3. **Motor IBM Granite, OpenRAG y Ciberseguridad 6D:**
   - **Embeddings ([`embedder.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/embedder.py)):** `ibm-granite/granite-embedding-311m-multilingual-r2` (`768` dims, español nativo, CPU).
   - **Inferencia & OpenRAG ([`rag_engine.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/rag_engine.py) & [`openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py)):** `granite3.3:8b` (`T=0.0`, `seed=42`) en modo `embedded` o `external` (OpenRAG Server).
   - **Guardrails ([`guardian_guardrail.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/guardian_guardrail.py)):** `ibm/granite3.2-guardian:5b` con semáforo Verde/Ámbar/Rojo y cadena `HMAC-SHA256` en [`audit_logger.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/audit_logger.py).

---

## 🛠️ 2. Endpoints Principales de la API REST (`:8080`)

| Método | Ruta | Función |
| :--- | :--- | :--- |
| `GET` | `/ui` | Interfaz Web **JullBrain OpenRAG Workspace** (estilo AnythingLLM). |
| `GET` | `/health` | Salud CPU-Only, OpenRAG, Ollama, Granite Guardian y bóveda `RAG/modelos_ia/`. |
| `GET` / `POST` | `/api/v1/ibm/models` · `/api/v1/ibm/config` | Estado y control estricto de modelos IBM y temperatura `[0.0, 0.1]`. |
| `POST` | `/api/v1/upload` | Valida `%PDF-`, calcula `SHA-256` y almacena el PDF en `RAG/datos_brutos/`. |
| `POST` | `/api/v1/notebooks` · `.../documents/attach` · `.../notes` | Cuadernos SHA-256, vinculación de fuentes y notas fijadas. |
| `POST` | `/api/v1/query` | Consulta OpenRAG con IBM Granite 3.3 + Semáforo Guardian 6D + `HMAC-SHA256`. |
| `GET` | `/api/v1/audit` | Eventos recientes y verificación de integridad desde `logs/audit_forensic.jsonl`. |

---

## 📊 3. Presupuesto de Recursos y Gobernanza IBM (`v0.4.0`)

| Entorno | Perfil | Límites / Hilos CPU | Modo OpenRAG por Defecto |
| :--- | :--- | :--- | :--- |
| **Local (Windows CPU)** | `local_profile` | `2–8` hilos Docling, `max_workers=2`, `table_mode="accurate"` | `embedded` (`LocalHybridIndexer` + `GraniteLegalRAGEngine`) |
| **OCI Always Free Tier** | `always_free_arm64` | `4 OCPUs ARM64`, `24 GB RAM` (`core 6g` + `ollama 14g`), `table_mode="fast"` | `embedded` (o `external` con `--profile openrag-full`) |

> Consulta [`docs/README.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/README.md) y [`docs/UML_DIAGRAMS.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/UML_DIAGRAMS.md) para diagramas de flujo y secuencia completos.
