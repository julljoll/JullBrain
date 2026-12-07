# Manual Técnico — JullBrain `v1.0.0` (100% IBM · Auto GPU/CPU)

---

## 🏛️ 1. Arquitectura del Sistema

**JullBrain & UMIF `v1.0.0`** es una plataforma soberana de Inteligencia Documental Jurídica e Informática Forense diseñada exclusivamente para **1. Local (Windows / Linux — Auto GPU compatible / CPU)** y **2. Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 CPU con Podman Rootless)**.

### Componentes Principales:

1. **Iniciador Local, Consola TUI y OpenRAG Workspace (`/ui`):**
   - **[`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat):** Paso `[1/4]` de prueba real de hardware (`configuracion_hardware.py --emit-env`), variables de bóveda `RAG/modelos_ia/`, reparación de `docling_env` (Python `3.12–3.14`) y despacho de modos (`--analizar-expediente`, `--solo-texto`, `--solo-ocr`, `--marcar-corruptos`, `--web`).
   - **[`jullbrain/interfaces/cli.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/cli.py):** Consola Rich (menú `[0–14]`) con caché de escaneo por huella `mtime/size`, visor `HMAC-SHA256` y **Opción `[14]`** de análisis de expedientes escaneados (OCR forzado + acta de inmutabilidad + dictamen).
   - **[`jullbrain/interfaces/api.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/api.py):** FastAPI Zero-Trust (`:8080`) con CSP estricta y Workspace SPA en `GET /ui`.

2. **Ingesta Documental Forense y Pipeline IBM DPK:**
   - **[`docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py):** `AcceleratorDevice` `CUDA`/`MPS`/`CPU` según hardware, auto-detección OCR (`detect_pdf_needs_ocr` + `assess_text_ocr_quality`), `EasyOcrOptions(lang=["es"], use_gpu=auto)` / `RapidOcrOptions(backend="torch")`, **SHA-256 de la fuente antes y después de Docling** (`hmac.compare_digest`) y sello `<doc>.seal.sha256.json`.
   - **[`legalizer.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legalizer.py) & [`legal_chunker.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legal_chunker.py):** Jerarquía venezolana, artículos `1–9.999` (`Art. 1.955`), chunks atómicos 1:1 y estructurales para expedientes, sellados con `chunk_sha256`.
   - **[`metadata_extractor.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/metadata_extractor.py):** YAML OKF con `rama_derecho`, `estado_vigencia`, `ocr_activado`, `hash_pdf_sha256`, `hash_pdf_post_docling_sha256`, `inmutabilidad_fuente_verificada` y `hash_seguridad_expediente_sha256`.
   - **[`validator.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/validator.py):** Doble validación cruzada Markdown vs PDF con PyMuPDF.

3. **Motor IBM Granite, OpenRAG y Ciberseguridad 6D:**
   - **Embeddings ([`embedder.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/embedder.py)):** `ibm-granite/granite-embedding-311m-multilingual-r2` (`768` dims, Auto GPU/CPU).
   - **Recuperación ([`hybrid_indexer.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/hybrid_indexer.py)):** BM25 + k-NN + RRF + reranker (artículo exacto, prioridad `VIGENTE`/`EXPEDIENTE_CASO`, filtros `vigencia_filter`/`rama_filter`).
   - **Inferencia ([`rag_engine.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/rag_engine.py) & [`openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py)):** `granite3.3:8b` (`T=0.0`, `seed=42`) o síntesis extractiva multi-fuente con advertencia de vigencia y `chain_of_custody`.
   - **Seguridad ([`guardian_guardrail.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/guardian_guardrail.py) & [`audit_logger.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/audit_logger.py)):** Semáforo 6D, firmas binarias multi-formato y cadena `HMAC-SHA256` con bloqueo atómico inter-proceso.

---

## 🛠️ 2. Endpoints Principales de la API REST (`:8080`)

| Método | Ruta | Función |
| :--- | :--- | :--- |
| `GET` | `/ui` | Interfaz Web **JullBrain OpenRAG Workspace** (estilo AnythingLLM). |
| `GET` | `/health` | Salud del dispositivo IA (GPU/CPU), OpenRAG, Ollama, Granite Guardian y bóveda `RAG/modelos_ia/`. |
| `GET` / `POST` | `/api/v1/ibm/models` · `/api/v1/ibm/config` | Estado y control estricto de modelos IBM y temperatura `[0.0, 0.1]`. |
| `POST` | `/api/v1/upload` | Valida firma binaria (PDF, DOCX, PNG, JPEG, TIFF, BMP, WEBP), calcula `SHA-256` y almacena en `RAG/datos_brutos/`. |
| `GET` | `/api/v1/documents` | Corpus íntegro (excluye corruptos por Puerta Error Cero) con rama y vigencia. |
| `POST` | `/api/v1/notebooks` · `.../documents/attach` · `.../notes` | Cuadernos `SHA-256`, vinculación de fuentes y notas fijadas. |
| `POST` | `/api/v1/query` | Consulta OpenRAG + Semáforo Guardian 6D + `chain_of_custody` (`vigencia_filter`, `rama_filter`). |
| `POST` | `/api/v1/dictamenes/export` | Exporta Dictamen Preliminar `.md` + `.json` firmado en `RAG/dictamenes_preliminares/`. |
| `GET` | `/api/v1/audit` | Eventos recientes y verificación de integridad de `logs/audit_forensic.jsonl`. |

---

## 📊 3. Presupuesto de Recursos y Gobernanza IBM (`v1.0.0`)

| Entorno | Perfil | Límites / Hilos | Modo OpenRAG por Defecto |
| :--- | :--- | :--- | :--- |
| **Local (Windows / Linux)** | `local_profile` (`device: auto`) | GPU compatible o `2–8` hilos CPU, `max_workers=2`, `table_mode="accurate"` | `embedded` (`LocalHybridIndexer` + `GraniteLegalRAGEngine`) |
| **OCI Always Free Tier** | `always_free_arm64` | `4 OCPUs ARM64`, `24 GB RAM` (`core 6g` + `ollama 14g`), `table_mode="fast"` | `embedded` (o `external` con `--profile openrag-full`) |

> Consulta [`docs/ARCHITECTURE.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/ARCHITECTURE.md) y [`docs/UML_DIAGRAMS.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/UML_DIAGRAMS.md) para diagramas completos.
