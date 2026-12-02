# JullBrain v0.4.0 — Arquitectura de Agentes, Fases y Skills (Google Antigravity + Stack IBM CPU-Only)

> **Agente Exclusivo:** **Google Antigravity**
> **Stack IA (100% IBM CPU-Only):** **IBM Docling (CPU)** · **IBM DPK** · **IBM Granite 3.3** · **IBM Granite Embedding 311M Multilingual R2 (768d)** · **IBM Granite Guardian 3.2/3.3 (6D)** · **IBM OpenRAG Workspace (`/ui`)**
> **Únicos 2 Entornos:** **Local (`orquestador_JullBrain.bat`, Windows CPU)** · **Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 + Podman Rootless)**

---

## 1. Flujo del Pipeline Soberano (`jullbrain/` + `RAG/`)

```text
RAG/datos_brutos/ (PDFs y Formatos Word)
       │
       ▼
[orquestador_JullBrain.bat] ──► Perfilador CPU-Only (`cpu_profiler.py`) + Bóveda `RAG/modelos_ia/`
       │
       ├── [docling_converter.py] ──► Magic Bytes (%PDF-) + Auto-OCR + IBM Docling (CPU-Only)
       ├── [dpk_framework.py]     ──► Pipeline IBM DPK (5 Transforms):
       │       ├── legalizer.py          (Limpieza cabeceras Gaceta + jerarquía legal VE)
       │       ├── metadata_extractor.py (YAML Frontmatter + SHA-256)
       │       ├── legal_chunker.py      (Chunks atómicos 1:1 por artículo)
       │       ├── validator.py          (Doble validación cruzada PDF vs MD con PyMuPDF)
       │       └── guardian_guardrail.py (Escaneo PII VE + Groundedness 6D + Semáforo)
       ├── [embedder.py]          ──► IBM Granite Embedding 311M Multilingual R2 (768d CPU)
       └── [openrag_adapter.py]   ──► Cuadernos estilo AnythingLLM (`/ui` :8080) + HMAC-SHA256
```

---

## 2. Catálogo de los 7 Skills para Google Antigravity

| Skill | Directorio | Módulo Asociado |
| :--- | :--- | :--- |
| `JullBrain-controlador-iniciador-bat` | `.agents/skills/controlador-iniciador-bat/` | `orquestador_JullBrain.bat`, `Idea-Principal/header_canonico.bat` |
| `JullBrain-conversor-pdf-a-rag` | `.agents/skills/conversor-pdf-a-rag/` | `jullbrain/transforms/docling_converter.py`, `jullbrain/runtime/cpu_profiler.py` |
| `JullBrain-analizador-jerarquia-legal` | `.agents/skills/analizador-jerarquia-legal/` | `jullbrain/transforms/legalizer.py`, `jullbrain/transforms/legal_chunker.py` |
| `JullBrain-extractor-metadata-legal` | `.agents/skills/extractor-metadata-legal/` | `jullbrain/transforms/metadata_extractor.py` |
| `JullBrain-granite-embedder` | `.agents/skills/granite-embedder/` | `jullbrain/granite/embedder.py`, `jullbrain/granite/openrag_adapter.py` |
| `JullBrain-validador-calidad-ocr` | `.agents/skills/validador-calidad-ocr/` | `jullbrain/transforms/validator.py`, `jullbrain/security/` |
| `JullBrain-openrag-workspace` | `.agents/skills/openrag-workspace/` | `jullbrain/interfaces/api.py`, `jullbrain/interfaces/static/`, `rag_engine.py`, `notebook_manager.py` |

---

## 3. Índice de las 13 Fases del Proyecto (`.AGENTS/fases_proyecto/`)

| Fase | Documento | Implementación Real en `jullbrain/` |
| :--- | :--- | :--- |
| **00** | [`00_validacion_ux_design_sprint.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/00_validacion_ux_design_sprint.md) | Semáforo UX/UI en `jullbrain/interfaces/static/` y `docs/design_thinking_ibm_jullbrain.md` |
| **01** | [`01_ingesta_documental_docling.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/01_ingesta_documental_docling.md) | `jullbrain/transforms/docling_converter.py` + `jullbrain/runtime/cpu_profiler.py` |
| **02** | [`02_control_calidad_ocr_y_forense.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/02_control_calidad_ocr_y_forense.md) | `jullbrain/transforms/validator.py` + `jullbrain/security/audit_logger.py` |
| **03** | [`03_estructuracion_cronologica_folios.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/03_estructuracion_cronologica_folios.md) | `jullbrain/dpk_framework.py` + `jullbrain/retrieval/notebook_manager.py` |
| **04** | [`04_chunking_semantico_articulos.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/04_chunking_semantico_articulos.md) | `jullbrain/transforms/legalizer.py` + `jullbrain/transforms/legal_chunker.py` |
| **05** | [`05_indexacion_vectorial_openrag.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/05_indexacion_vectorial_openrag.md) | `jullbrain/granite/embedder.py` + `jullbrain/retrieval/hybrid_indexer.py` + `openrag_adapter.py` |
| **06** | [`06_corpus_normativo_cerrado.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/06_corpus_normativo_cerrado.md) | `jullbrain/security/forensic_sync.py` + `RAG/manifiesto_forense_sha256.json` |
| **07** | [`07_inferencia_local_ibm_granite.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/07_inferencia_local_ibm_granite.md) | `jullbrain/granite/rag_engine.py` (`granite3.3:8b`, `T=0.0`, `seed=42`) |
| **08** | [`08_trazabilidad_y_verificacion_citas.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/08_trazabilidad_y_verificacion_citas.md) | `jullbrain/security/guardian_guardrail.py` (`verify_groundedness`, Semáforo 6D) |
| **09** | [`09_borradores_proyeccion_decisiones.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/09_borradores_proyeccion_decisiones.md) | OpenRAG Workspace `/ui` + `Pin to Notes` (`notebook_manager.add_note`) |
| **10** | [`10_evaluacion_alucinacion_stanford.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/10_evaluacion_alucinacion_stanford.md) | `tests/test_qa_offline.py` + `tests/test_unit.py` + evaluación ciega |
| **11** | [`11_despliegue_local_y_oracle_free_tier.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/11_despliegue_local_y_oracle_free_tier.md) | `orquestador_JullBrain.bat` (Local) + `deploy_oracle.sh` / `Containerfile` (OCI Free Tier) |
| **12** | [`12_organizacion_tecnologica_institucional.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/fases_proyecto/12_organizacion_tecnologica_institucional.md) | Protocolo operativo por sede judicial (roles, sincronización y bitácora) |
