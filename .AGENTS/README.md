# JullBrain v1.0.0 — Arquitectura de Agentes, Fases y Skills (Google Antigravity + Stack IBM Adaptativo GPU/CPU)

> **Agente Exclusivo:** **Google Antigravity**
> **Stack IA (100% IBM · Auto GPU compatible / CPU):** **IBM Docling (Auto GPU/CPU)** · **EasyOCR Español / RapidOCR PyTorch** · **IBM DPK** · **IBM Granite 3.3** · **IBM Granite Embedding 311M Multilingual R2 (768d)** · **IBM Granite Guardian 3.2/3.3 (6D)** · **IBM OpenRAG Workspace (`/ui`)**
> **Únicos 2 Entornos:** **Local (`orquestador_JullBrain.bat`, Auto GPU/CPU)** · **Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 + Podman Rootless)**

---

## 1. Flujo del Pipeline Forense Legal-RAG (`jullbrain/` + `RAG/`)

```text
RAG/datos_brutos/ (PDFs, Leyes Vigentes/Históricas, Expedientes, Word e Imágenes)
       │
       ▼
[orquestador_JullBrain.bat] ──► configuracion_hardware.py (Auto GPU compatible / CPU) + Bóveda RAG/modelos_ia/
       │
       ├── [docling_converter.py] ──► %PDF- + SHA-256 Pre/Post + Auto-OCR (20 págs + OCR corrupto) + Puerta Completitud
       ├── [dpk_framework.py]     ──► Pipeline IBM DPK (5 Transforms con SHA-256 por etapa):
       │       ├── legalizer.py          (Cabeceras Gaceta + Jerarquía VE + Art. 1.000–9.999)
       │       ├── metadata_extractor.py (YAML OKF + Rama del Derecho + Vigencia + SHA-256)
       │       ├── legal_chunker.py      (Chunks atómicos 1:1 / Estructurales + chunk_sha256 + Cadena de Custodia)
       │       ├── validator.py          (Doble validación cruzada PDF vs MD con PyMuPDF)
       │       └── guardian_guardrail.py (PII VE + Groundedness 6D + Semáforo 🟢/🟡/🔴)
       ├── [embedder.py]          ──► IBM Granite Embedding 311M Multilingual R2 (768d Auto GPU/CPU)
       ├── [hybrid_indexer.py]    ──► Okapi BM25 cacheado (Art. 1.955+) + k-NN Coseno + RRF + LightRAG
       └── [rag_engine.py + api.py] ► Dictamen Preliminar Jurídico + Cadena de Custodia HMAC-SHA256 (/ui :8080)
```

---

## 2. Catálogo de los 7 Skills Expertos para Google Antigravity

| Skill | Directorio | Módulo Asociado | Especialidad |
| :--- | :--- | :--- | :--- |
| `JullBrain-controlador-iniciador-bat` | `.agents/skills/controlador-iniciador-bat/` | `orquestador_JullBrain.bat`, `configuracion_hardware.py`, `Idea-Principal/header_canonico.bat` | Arranque universal Windows, prueba real GPU/CPU, modos `--analizar-expediente`/`--solo-texto`/`--solo-ocr`/`--marcar-corruptos` y validación canónica. |
| `JullBrain-conversor-pdf-a-rag` | `.agents/skills/conversor-pdf-a-rag/` | `docling_converter.py`, `dpk_framework.py`, `convert_normativas.py` | Ingesta forense PDF/Imagen/Word → `.md` + `.json`, detección de OCR heredado corrupto, puerta de completitud Error Cero y controles `[P]`/`[R]`/`[C]`. |
| `JullBrain-analizador-jerarquia-legal` | `.agents/skills/analizador-jerarquia-legal/` | `legalizer.py`, `legal_chunker.py` | Jerarquía venezolana (`Art. 1.000–9.999`), chunking atómico 1:1 para leyes, chunking estructural para expedientes/escrituras y sellado `chunk_sha256`. |
| `JullBrain-extractor-metadata-legal` | `.agents/skills/extractor-metadata-legal/` | `metadata_extractor.py` | YAML OKF forense, clasificación de rama jurídica (Penal, Civil, Mercantil, Tributario, etc.), vigencia normativa (`VIGENTE`/`HISTORICO`/`EXPEDIENTE_CASO`) y hashes `SHA-256`. |
| `JullBrain-granite-embedder` | `.agents/skills/granite-embedder/` | `embedder.py`, `hybrid_indexer.py`, `lightrag_graph.py`, `openrag_adapter.py` | Embeddings IBM Granite R2 (768d Auto GPU/CPU), BM25 cacheado + k-NN + RRF y grafo legal `LightRAG`. |
| `JullBrain-validador-calidad-ocr` | `.agents/skills/validador-calidad-ocr/` | `validator.py`, `audit_logger.py`, `forensic_sync.py`, `guardian_guardrail.py` | Doble validación cruzada PyMuPDF, cadena inmutable `HMAC-SHA256`, sellado de bóveda en 4 niveles y guardrails 6D. |
| `JullBrain-openrag-workspace` | `.agents/skills/openrag-workspace/` | `rag_engine.py`, `api.py`, `notebook_manager.py`, `static/` | Dictámenes preliminares jurídicos con sello inmutable de cadena de custodia, Workspace `/ui` estilo AnythingLLM y API REST Zero-Trust. |

---

## 3. Índice de las 13 Fases del Proyecto (`.AGENTS/fases_proyecto/`)

| Fase | Documento | Implementación Real en `jullbrain/` |
| :--- | :--- | :--- |
| **00** | [`00_validacion_ux_design_sprint.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/00_validacion_ux_design_sprint.md) | Semáforo UX/UI en `jullbrain/interfaces/static/` y `docs/design_thinking_ibm_jullbrain.md` |
| **01** | [`01_ingesta_documental_docling.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/01_ingesta_documental_docling.md) | `jullbrain/transforms/docling_converter.py` + `jullbrain/runtime/configuracion_hardware.py` |
| **02** | [`02_control_calidad_ocr_y_forense.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/02_control_calidad_ocr_y_forense.md) | `jullbrain/transforms/validator.py` + `jullbrain/security/audit_logger.py` |
| **03** | [`03_estructuracion_cronologica_folios.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/03_estructuracion_cronologica_folios.md) | `jullbrain/dpk_framework.py` + `jullbrain/retrieval/notebook_manager.py` |
| **04** | [`04_chunking_semantico_articulos.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/04_chunking_semantico_articulos.md) | `jullbrain/transforms/legalizer.py` + `jullbrain/transforms/legal_chunker.py` |
| **05** | [`05_indexacion_vectorial_openrag.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/05_indexacion_vectorial_openrag.md) | `jullbrain/granite/embedder.py` + `jullbrain/retrieval/hybrid_indexer.py` + `openrag_adapter.py` |
| **06** | [`06_corpus_normativo_cerrado.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/06_corpus_normativo_cerrado.md) | `jullbrain/security/forensic_sync.py` + `RAG/manifiesto_forense_sha256.json` |
| **07** | [`07_inferencia_local_ibm_granite.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/07_inferencia_local_ibm_granite.md) | `jullbrain/granite/rag_engine.py` (`granite3.3:8b`, `T=0.0`, `seed=42`, dictamen preliminar + custodia) |
| **08** | [`08_trazabilidad_y_verificacion_citas.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/08_trazabilidad_y_verificacion_citas.md) | `jullbrain/security/guardian_guardrail.py` (`verify_groundedness` 1–9.999, Semáforo 6D) |
| **09** | [`09_borradores_proyeccion_decisiones.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/09_borradores_proyeccion_decisiones.md) | OpenRAG Workspace `/ui` + `Pin to Notes` (`notebook_manager.add_note`) |
| **10** | [`10_evaluacion_alucinacion_stanford.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/10_evaluacion_alucinacion_stanford.md) | `tests/test_qa_offline.py` + `tests/test_unit.py` + evaluación ciega |
| **11** | [`11_despliegue_local_y_oracle_free_tier.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/11_despliegue_local_y_oracle_free_tier.md) | `orquestador_JullBrain.bat` (Local) + `deploy_oracle.sh` / `Containerfile` (OCI Free Tier) |
| **12** | [`12_organizacion_tecnologica_institucional.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/12_organizacion_tecnologica_institucional.md) | Protocolo operativo por sede judicial (roles, sincronización y bitácora) |
