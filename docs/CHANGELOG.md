# Registro de Cambios (Changelog) — JullBrain Legal-RAG

Todos los cambios notables en este proyecto son documentados en este archivo.

El formato está basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/), y este proyecto se adhiere estrictamente a **[Semantic Versioning 2.0.0 (SemVer)](https://semver.org/lang/es/)** (`MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]`) a través de su fuente única de verdad en [`jullbrain/version.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/version.py).

---

## [1.0.0] - 2026-12-07

### 🛡️ Blindaje Forense, Autoconfiguración GPU/CPU y Analizador de Expedientes Judiciales
- **Autoconfiguración Universal de Hardware (`jullbrain/runtime/configuracion_hardware.py`):**
  - Prueba real de tensor PyTorch (`CUDA` / `MPS`) como Paso `[1/4]` de `orquestador_JullBrain.bat`: utiliza automáticamente GPU compatible si existe o conmuta a CPU como fallback (`gpu_acelerado`, `ligero`, `estandar`, `alto_rendimiento`, `oracle_arm64_free`).
- **Analizador de Expedientes Judiciales Escaneados (`Opción [14]` / `--analizar-expediente`):**
  - Extracción con **OCR en español forzado** (`modo="ocr"` / `--force-ocr`, `EasyOCR` + fallback `RapidOCR PyTorch`) para expedientes escaneados de hojas impresas.
  - Verificación criptográfica en tiempo constante (`hmac.compare_digest`) del `SHA-256` del PDF en bruto **antes y después** de Docling, certificado individual `*.seal.sha256.json`, acta `RAG/dictamenes_preliminares/sello_forense_<expediente>.json` (`hash_seguridad_expediente_sha256`) y bloqueo automático ante alteración de 1 bit (`EXPEDIENTE_RAW_TAMPERING_DETECTED`).
- **Ciberseguridad, Vigencia Normativa y Workspace Web `/ui`:**
  - Bloqueo concurrente inter-proceso e inter-hilo en `AuditLogger` (`logs/audit_forensic.jsonl`), validación binaria multi-formato (`PDF`, `DOCX`, `PNG`, `JPEG`, `TIFF`, `BMP`, `WEBP`), clasificación `VIGENTE` / `HISTORICO` / `EXPEDIENTE_CASO`, soporte de artículos `1–9.999` (`Art. 1.955`) y exportación firmada de Dictámenes Preliminares (`.md` + `.json`) desde CLI y `POST /api/v1/dictamenes/export`.

### 🚀 Primera Versión Pública Estable (`MAJOR` — Regla 5 de SemVer 2.0.0)
- **Definición y Estabilización de la API Pública (`is_initial_development: false`, `Development Status :: 5 - Production/Stable`):**
  - Incremento a `1.0.0` (`v1.0.0`) conforme a la **Regla 5 de Semantic Versioning 2.0.0** (`https://semver.org/`), declarando estable la superficie pública de [`jullbrain/version.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/version.py) (`PUBLIC_API_DECLARATION`: 9 dominios `jullbrain.*`, 8 contratos IBM DPK, 21 endpoints REST Zero-Trust y 9 flags CLI).
- **Sistema Visual Corporativo y Rediseño UX/UI (`Blanco + Paleta Corporativa`):**
  - Aplicación integral de la paleta corporativa (`#29A99F`, `#28A872`, `#288AA8`, `#28A847`, `#2861A8`) en la interfaz web **OpenRAG Workspace** (`/ui`), la consola terminal TUI Rich ([`jullbrain/interfaces/cli.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/cli.py), [`cpu_profiler.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/cpu_profiler.py)), el lanzador Windows ([`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat)) y los **12 diagramas SVG vigentes** en `docs/` (tema Blanco + paleta corporativa, contraste WCAG verificado y cero solapamientos).
  - Rediseño UX/UI completo de [`docs/jullbrain_architecture.svg`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/jullbrain_architecture.svg), [`docs/jullbrain_pipeline_tecnologico.svg`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/jullbrain_pipeline_tecnologico.svg) e [`docs/intervencion_ia_caso_penal.svg`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/intervencion_ia_caso_penal.svg) alineados al 100% con la arquitectura CPU-Only (`Local Windows` + `OCI Always Free ARM64 Podman`).
- **Depuración de Activos Obsoletos:**
  - Eliminación de 7 diagramas SVG duplicados/heredados de la arquitectura `V3.0` (`docs/jullbrain_arquitectura_*.svg`) y actualización de enlaces en [`docs/ARCHITECTURE.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/ARCHITECTURE.md).

---

## [0.4.0] - 2026-12-01

### ✨ Añadido (Added) — Incremento `MINOR` según SemVer 2.0.0
- **Interfaz Web *JullBrain OpenRAG Workspace* (Cuadernos estilo AnythingLLM en `GET /ui`, puerto `:8080`):**
  - Interfaz SPA autocontenida de 3 paneles en [`jullbrain/interfaces/static/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/static/index.html) servida con cabeceras Zero-Trust y CSP estricta.
  - Panel de **Control IA Local IBM** (`/api/v1/ibm/models`, `/api/v1/ibm/config`) con validación de gobernanza (rechaza modelos no-IBM y temperatura `> 0.1`).
  - Adaptador dual **IBM OpenRAG** ([`jullbrain/granite/openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py)) en modo `embedded` (BM25 + k-NN RRF + `GraniteLegalRAGEngine`) y modo `external` (Langflow + OpenSearch).
  - Gestión completa de fuentes vinculadas, notas fijadas (`Pin to Notes`) e historial persistido por cuaderno.
- **Motor Determinista de Inferencia y Chunking Atómico Anti-Alucinación:**
  - Nuevo [`jullbrain/transforms/legal_chunker.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legal_chunker.py) y `LegalArticleChunkerTransform` en [`dpk_framework.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/dpk_framework.py) para garantizar chunks atómicos 1:1 por artículo sin mezclar normas.
  - Nuevo [`jullbrain/granite/rag_engine.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/rag_engine.py) con **IBM Granite 3.3** (`T=0.0`, `seed=42`), fallback extractivo offline y verificación post-generación obligatoria con Semáforo (`GROUNDED_OK` / `ABSTENTION_VERIFIED` / `GUARDIAN_BLOCKED`).

### 🔄 Cambiado y Optimizado (Changed & Fixed)
- **Eliminación Total de GPU en Docling y Embeddings (100% CPU-Only):**
  - Reemplazo de `gpu_detector.py` / `gpu_config.json` por [`jullbrain/runtime/cpu_profiler.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/cpu_profiler.py), forzando `CUDA_VISIBLE_DEVICES=""`, `AcceleratorDevice.CPU` y `EasyOcrOptions(lang=["es"], use_gpu=False)`.
  - Detección automática PDF digital vs escaneado (`detect_pdf_needs_ocr`) en [`jullbrain/transforms/docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py) para evitar ruido OCR en Gacetas Oficiales nativas.
  - Ruedas PyTorch CPU-only (`--extra-index-url https://download.pytorch.org/whl/cpu`) en `requirements.txt` y `requirements_oracle.txt`.
- **Migración Integral al Paquete `jullbrain/` y Restricción a 2 Únicos Modos:**
  - Todos los módulos reales ahora viven en `jullbrain/` (`config.py`, `version.py`, `runtime/`, `security/`, `transforms/`, `granite/`, `retrieval/`, `interfaces/`), dejando únicamente `app.py`, `orquestador.py` y `convert_normativas.py` como puntos de entrada en raíz.
  - Estandarización de embeddings en español con `ibm-granite/granite-embedding-311m-multilingual-r2` (`768` dims) y eliminación de `bge-m3` en `lightrag_graph.py`.
  - Corrección de bugs críticos detectados en auditoría: rechazo real de `validate_pdf_magic_bytes()`, unificación de lectura de auditoría en `logs/audit_forensic.jsonl`, corrección de `GraniteGuardianGuardrail` en `validator.py`, verificación de clave `"status"` en `seal_and_verify_model_vault()`, limpieza de cabeceras repetidas de Gaceta Oficial y offsets exactos en `legalizer.py`.
  - Restricción de despliegue exclusivamente a **1. Local (Windows CPU)** y **2. Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex`, 4 OCPUs ARM64, 24 GB RAM)**.

### 🗑️ Eliminado (Removed)
- Eliminación definitiva de `gpu_detector.py`, `gpu_config.json`, `Dockerfile`, `openwebui_pipeline.py`, `opensearch_indexer.py`, `requirements.lock.txt`, `sincronizar_resultados.py`, `Idea-Principal/LICENSE`, perfil `enterprise_gpu` (`VM.GPU.A10.1` / `cuda`), claves heredadas de PostgreSQL/OpenWebUI y carpetas de pruebas residuales en `RAG/notebooks_db/`.

---

## [0.3.0] - 2026-11-11
- Incorporación inicial de `jullbrain/dpk_framework.py`, `pyproject.toml` (PEP 621) y `SemanticVersion` 2.0.0.

## [0.2.0] - 2026-11-10
- Unificación con Google Antigravity, consolidación del núcleo `RAG/` y bóveda `RAG/modelos_ia/`.

## [0.1.0] - 2026-07-31
- Pipeline inicial de conversión con IBM Docling, `legalizer`, `metadata_extractor` y `validator`.
