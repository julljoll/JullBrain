# 🏛️ Arquitectura Técnica y de Ciberseguridad — JullBrain `v1.0.0` (100% IBM · CPU-Only)

> **Versión:** `1.0.0` (`SemVer 2.0.0`)
> **Tecnología IA:** `IBM Docling (CPU-Only)` · `IBM Data Prep Kit (DPK)` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2 (768d)` · `IBM Granite Guardian 3.2/3.3 (6D)` · `IBM OpenRAG Workspace`
> **Agente de Ingeniería:** **Google Antigravity**
> **Únicos 2 Entornos:** **Local (`orquestador_JullBrain.bat`, Windows CPU)** y **Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 con Podman Rootless)**

---

## 1. Diagrama del Pipeline Soberano (`jullbrain/` + `RAG/`)

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│                  JullBrain v1.0.0 — Pipeline 100% IBM (CPU-Only)                 │
├──────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  [1] RAG/datos_brutos/ (PDFs de Leyes Venezolanas y Formatos_Word/)              │
│         │                                                                        │
│         ▼                                                                        │
│  [2] Validación Forense Magic Bytes (%PDF-) + SHA-256 (jullbrain/security/)      │
│         │                                                                        │
│         ▼                                                                        │
│  [3] IBM Docling (CPU-Only: CUDA_VISIBLE_DEVICES="", AcceleratorDevice.CPU)      │
│      • Auto-OCR inteligente (detect_pdf_needs_ocr -> EasyOcrOptions lang=["es"]) │
│      • Pesos locales en: RAG/modelos_ia/docling/                                 │
│         │                                                                        │
│         ▼                                                                        │
│  [4] IBM Data Prep Kit (jullbrain/dpk_framework.py):                             │
│      ├── LegalHierarchyTransform (limpieza Gaceta + jerarquía venezolana VE)     │
│      ├── MetadataFrontmatterTransform (YAML OKF + SHA-256 PDF origen)            │
│      ├── LegalArticleChunkerTransform (chunks atómicos 1:1 por artículo)         │
│      ├── ForensicValidatorTransform (doble validación cruzada PDF vs MD PyMuPDF) │
│      └── GraniteGuardianTransform (escaneo PII VE + firma HMAC-SHA256)           │
│         │                                                                        │
│         ├───────────────────────────────────────────┐                            │
│         ▼                                           ▼                            │
│  RAG/Informacion_docling_rag/*.md          RAG/normativas_chunks/*.json          │
│                                                     │                            │
│                                                     ▼                            │
│  [5] IBM Granite Embedding 311M Multilingual R2 (768d CPU, RAG/modelos_ia/)      │
│         │                                                                        │
│         ▼                                                                        │
│  [6] IBM OpenRAG Workspace (/ui :8080 — Cuadernos estilo AnythingLLM)            │
│      • Modo Embedded (BM25 + k-NN 768d RRF + Granite 3.3 T=0.0) o External       │
│      • Semáforo IBM Granite Guardian 6D (Verde / Ámbar / Rojo)                   │
│      • Auditoría inmutable HMAC-SHA256 en logs/audit_forensic.jsonl              │
└──────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Arquitectura Modular del Paquete `jullbrain/`

| Módulo / Subpaquete | Responsabilidad Técnica |
| :--- | :--- |
| [`jullbrain/config.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/config.py) | Configuración soberana, rutas `RAG/`, puerto unificado `:8080`, gobernanza de modelos IBM y validación de temperatura `[0.0, 0.1]`. |
| [`jullbrain/version.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/version.py) | Fuente Única de Verdad (SSOT) SemVer `2.0.0` (`v1.0.0`). |
| [`jullbrain/dpk_framework.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/dpk_framework.py) | Pipeline de 5 transformaciones IBM DPK con traza `SHA-256` por etapa y firma `HMAC-SHA256`. |
| [`jullbrain/runtime/cpu_profiler.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/cpu_profiler.py) | Perfilador 100% CPU-Only para Local y OCI Free Tier (`VM.Standard.A1.Flex`), bloqueando GPU y telemetría. |
| [`jullbrain/transforms/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/__init__.py) | `docling_converter.py` (CPU + auto-OCR), `legalizer.py`, `metadata_extractor.py`, `legal_chunker.py` y `validator.py`. |
| [`jullbrain/granite/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/__init__.py) | `embedder.py` (Multilingual R2 768d), `rag_engine.py` (Granite 3.3 + Groundedness), `openrag_adapter.py` y `lightrag_graph.py`. |
| [`jullbrain/security/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/__init__.py) | `audit_logger.py` (`HMAC-SHA256`), `guardian_guardrail.py` (6D + Semáforo) y `forensic_sync.py`. |
| [`jullbrain/retrieval/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/__init__.py) | `hybrid_indexer.py` (BM25 + Coseno + RRF) y `notebook_manager.py` (Cuadernos SHA-256 + Notas + Historial). |
| [`jullbrain/interfaces/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/__init__.py) | `api.py` (FastAPI Zero-Trust `:8080`), `static/` (**OpenRAG Workspace `/ui`** estilo AnythingLLM) y `cli.py` (TUI Rich). |

---

## 3. Presupuesto de Recursos para los 2 Únicos Entornos (CPU-Only)

| Entorno | Perfil | Asignación de Recursos | Configuración Clave |
| :--- | :--- | :--- | :--- |
| **1. Local (Windows CPU)** | `local_profile` | Hasta 8 hilos Docling (`CUDA_VISIBLE_DEVICES=""`), `max_workers: 2` | `orquestador_JullBrain.bat`, `table_mode: "accurate"`, `docling_env` Python 3.12 |
| **2. OCI Always Free Tier** | `always_free_arm64` | `VM.Standard.A1.Flex` (`4 OCPUs ARM64`, `24 GB RAM`) | `jullbrain-core` (`6g`), `jullbrain-ollama` (`14g`), perfil opcional `--profile openrag-full` (`opensearch` `1536m`, `langflow` `2g`), `table_mode: "fast"` |

---

## 4. Diagramas Vectoriales Vigentes (`v1.0.0`)

- [`docs/jullbrain_architecture.svg`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/jullbrain_architecture.svg) — Arquitectura modular soberana `v1.0.0` (2 entornos CPU-Only, núcleo `RAG/`, `IBM DPK`, `OpenRAG Workspace` y `Granite Guardian 6D`).
- [`docs/jullbrain_pipeline_tecnologico.svg`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/jullbrain_pipeline_tecnologico.svg) — Pipeline tecnológico de 6 etapas (Docling CPU, DPK 5 Transforms, Granite Embedding R2 `768d`, Indexación Híbrida, Guardian 6D y OpenRAG `/ui`).

> Ver también: [Índice Maestro `docs/README.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/README.md) · [Diagramas UML/Mermaid `docs/UML_DIAGRAMS.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/UML_DIAGRAMS.md)
