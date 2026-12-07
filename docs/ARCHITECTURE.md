# 🏛️ Arquitectura Técnica y de Ciberseguridad — JullBrain `v1.0.0` (100% IBM · Auto GPU/CPU)

> **Versión:** `1.0.0` (`SemVer 2.0.0`)
> **Tecnología IA:** `IBM Docling (Auto GPU/CPU)` · `EasyOCR Español / RapidOCR PyTorch` · `IBM Data Prep Kit (DPK)` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2 (768d)` · `IBM Granite Guardian 3.2/3.3 (6D)` · `IBM OpenRAG Workspace`
> **Agente de Ingeniería:** **Google Antigravity**
> **Únicos 2 Entornos:** **Local (`orquestador_JullBrain.bat`, Auto GPU compatible / CPU)** y **Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 CPU con Podman Rootless)**

---

## 1. Diagrama del Pipeline Forense Soberano (`jullbrain/` + `RAG/`)

```text
┌────────────────────────────────────────────────────────────────────────────────────┐
│          JullBrain v1.0.0 — Pipeline Forense Legal-RAG 100% IBM (Auto GPU/CPU)       │
├────────────────────────────────────────────────────────────────────────────────────┤
│  [0] orquestador_JullBrain.bat ─► configuracion_hardware.py (prueba real CUDA/MPS)  │
│      • GPU compatible ─► perfil gpu_acelerado | sin GPU ─► ligero/estandar/alto     │
│         │                                                                          │
│         ▼                                                                          │
│  [1] RAG/datos_brutos/ (Leyes vigentes/históricas, expedientes escaneados, Word,   │
│      imágenes periciales)                                                          │
│         │                                                                          │
│         ▼                                                                          │
│  [2] Custodia Pre-Ingesta (ISO/IEC 27037): Magic Bytes (%PDF-/PNG/JPEG/TIFF/DOCX)  │
│      + SHA-256 de la fuente bruta ANTES de Docling                                 │
│         │                                                                          │
│         ▼                                                                          │
│  [3] IBM Docling (AcceleratorDevice CUDA/MPS/CPU)                                  │
│      • Auto-OCR (muestra 20 págs, ≥80% digital) + detección OCR heredado corrupto  │
│      • EasyOCR lang=["es"] (RAG/modelos_ia/easyocr) / RapidOCR backend=torch       │
│      • Opción [14] Expedientes escaneados: OCR FORZADO (--force-ocr)               │
│      • Controles en vivo [P]/[R]/[C] + checkpoints .conversion_cache/              │
│         │                                                                          │
│         ▼                                                                          │
│  [4] Verificación Post-Docling: SHA-256 fuente == SHA-256 inicial                   │
│      (hmac.compare_digest) ─► si difiere: RAW_SOURCE_ALTERED_DURING_DOCLING + STOP │
│         │                                                                          │
│         ▼                                                                          │
│  [5] IBM Data Prep Kit (jullbrain/dpk_framework.py) — SHA-256 por etapa:            │
│      ├── LegalHierarchyTransform   (Gaceta + jerarquía VE + Art. 1.000–9.999)      │
│      ├── MetadataFrontmatterTransform (YAML OKF + rama + vigencia + ocr_activado   │
│      │                                 + hash_pdf_sha256 / post_docling)           │
│      ├── LegalArticleChunkerTransform (atómico 1:1 / estructural + chunk_sha256)  │
│      ├── ForensicValidatorTransform   (doble validación cruzada PyMuPDF)          │
│      └── GraniteGuardianTransform     (PII VE + firma HMAC-SHA256)                 │
│         │                                                                          │
│         ├──────────────────────┬──────────────────────────┐                        │
│         ▼                      ▼                          ▼                        │
│  Informacion_docling_rag/   normativas_chunks/      <doc>.seal.sha256.json         │
│  *.md + *.json              hierarchical_chunks     (sello por pieza parseada)     │
│         │                                                                          │
│         ▼                                                                          │
│  [6] Granite Embedding 311M R2 (768d Auto GPU/CPU) + LocalHybridIndexer             │
│      BM25 (art. 1–9.999) + k-NN Coseno + RRF + Reranker (VIGENTE > HISTORICO)       │
│         │                                                                          │
│         ▼                                                                          │
│  [7] Opción [14] / --analizar-expediente / OpenRAG Workspace (/ui :8080)            │
│      • Acta de inmutabilidad + sello_forense_<expediente>.json                     │
│        (hash_seguridad_expediente_sha256)                                          │
│      • Granite 3.3 (T=0.0, seed=42) o extractivo determinista multi-fuente         │
│      • Semáforo Guardian 6D (🟢/🟡/🔴) + Dictamen Preliminar .md/.json firmado        │
│        en RAG/dictamenes_preliminares/                                             │
│      • Cadena HMAC-SHA256 atómica (logs/audit_forensic.jsonl)                       │
└────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Arquitectura Modular del Paquete `jullbrain/`

| Módulo / Subpaquete | Responsabilidad Técnica |
| :--- | :--- |
| [`jullbrain/config.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/config.py) | Configuración soberana, rutas `RAG/` (incl. `dictamenes_preliminares/`), puerto `:8080`, gobernanza IBM, `T∈[0.0, 0.1]` y dispositivo `auto`/`cpu`. |
| [`jullbrain/version.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/version.py) | Fuente Única de Verdad (SSOT) SemVer `2.0.0` (`v1.0.0`). |
| [`jullbrain/runtime/configuracion_hardware.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/configuracion_hardware.py) | Prueba real GPU (`CUDA`/`MPS`) con fallback CPU, perfiles de hardware, hilos y `JULLBRAIN_BATCH_PAGES`. |
| [`jullbrain/runtime/cpu_profiler.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/cpu_profiler.py) | Fachada de diagnóstico de hardware para CLI/API (delegada a `configuracion_hardware.py`). |
| [`jullbrain/dpk_framework.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/dpk_framework.py) | Pipeline de 5 transformaciones IBM DPK con traza `SHA-256` por etapa y propagación de metadatos forenses (`ocr_activado`, hashes pre/post Docling). |
| [`jullbrain/transforms/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/__init__.py) | `docling_converter.py` (Auto GPU/CPU + OCR + custodia pre/post + `.seal.sha256.json`), `legalizer.py`, `metadata_extractor.py`, `legal_chunker.py`, `validator.py`. |
| [`jullbrain/granite/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/__init__.py) | `embedder.py` (R2 768d), `rag_engine.py` (Dictamen Preliminar + `chain_of_custody`), `openrag_adapter.py` (filtros de vigencia/rama), `lightrag_graph.py`. |
| [`jullbrain/security/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/__init__.py) | `audit_logger.py` (`HMAC-SHA256` atómico inter-proceso + magic bytes multi-formato), `guardian_guardrail.py` (6D + `1–9.999`), `forensic_sync.py`. |
| [`jullbrain/retrieval/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/__init__.py) | `hybrid_indexer.py` (BM25 + Coseno + RRF + reranker de vigencia) y `notebook_manager.py` (Cuadernos `SHA-256` + Notas + Historial). |
| [`jullbrain/interfaces/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/__init__.py) | `cli.py` (menú `[0–14]`, Opción `[14]` expediente escaneado), `api.py` (FastAPI Zero-Trust + `/api/v1/dictamenes/export`) y `static/` (Workspace `/ui`). |

---

## 3. Artefactos Forenses Generados

| Artefacto | Ubicación | Contenido |
| :--- | :--- | :--- |
| Markdown espejo | `RAG/Informacion_docling_rag/**/<doc>.md` | YAML OKF (`rama_derecho`, `estado_vigencia`, `ocr_activado`, `hash_pdf_sha256`, `hash_pdf_post_docling_sha256`, `inmutabilidad_fuente_verificada`, `hash_md_sha256`, `hash_seguridad_expediente_sha256`) + texto íntegro. |
| Chunks JSON | `<doc>.json` y `RAG/normativas_chunks/**/hierarchical_chunks.json` | `chunk_sha256` + `chain_of_custody` (`source_pdf_sha256`, `source_pdf_post_docling_sha256`, `md_sha256`, `audit_hmac_sha256`). |
| Sello por documento | `<doc>.seal.sha256.json` | Hashes antes/después de Docling, hash MD, hash chunks y `hash_seguridad_expediente_parseado_sha256`. |
| Acta del expediente | `RAG/dictamenes_preliminares/sello_forense_<expediente>.json` | Inmutabilidad verificada por pieza + `hash_seguridad_expediente_sha256` + firma `HMAC-SHA256`. |
| Dictamen preliminar | `RAG/dictamenes_preliminares/dictamen_<expediente>_<ts>.md/.json` | Respuesta anclada, semáforo, citas `chunk_sha256` y `chain_of_custody` completa. |
| Bitácora | `logs/audit_forensic.jsonl` | Eventos `FORENSIC_PARSE_SEAL_CREATED`, `EXPEDIENTE_PARSED_SECURITY_SEAL`, `EXPEDIENTE_RAW_TAMPERING_DETECTED`, `PRELIMINARY_OPINION_EXPORTED`, etc. |

---

## 4. Presupuesto de Recursos para los 2 Únicos Entornos

| Entorno | Perfil | Asignación de Recursos | Configuración Clave |
| :--- | :--- | :--- | :--- |
| **1. Local (Windows / Linux)** | `local_profile` (`device: auto`) | GPU compatible si existe; si no, `2–8` hilos CPU, `max_workers: 2` | `orquestador_JullBrain.bat`, `table_mode: "accurate"`, `docling_env` Python 3.12 |
| **2. OCI Always Free Tier** | `always_free_arm64` | `VM.Standard.A1.Flex` (`4 OCPUs ARM64`, `24 GB RAM`, CPU) | `jullbrain-core` (`6g`), `jullbrain-ollama` (`14g`), perfil opcional `--profile openrag-full`, `table_mode: "fast"` |

---

## 5. Diagramas Vectoriales Vigentes (`v1.0.0`)

- [`docs/jullbrain_architecture.svg`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/jullbrain_architecture.svg) — Arquitectura modular soberana (Local Auto GPU/CPU + OCI ARM64, núcleo `RAG/`, `IBM DPK`, `OpenRAG Workspace`, `Granite Guardian 6D`).
- [`docs/jullbrain_pipeline_tecnologico.svg`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/jullbrain_pipeline_tecnologico.svg) — Pipeline tecnológico (Docling Auto GPU/CPU + OCR, DPK 5 Transforms, Embedding R2 `768d`, Indexación Híbrida, Guardian 6D y OpenRAG `/ui`).

> Ver también: [Índice Maestro `docs/README.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/README.md) · [Diagramas UML/Mermaid `docs/UML_DIAGRAMS.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/UML_DIAGRAMS.md)
