# Documento Canónico Maestro — JullBrain & UMIF `v1.0.0`

> **Estado:** CANÓNICO OFICIAL (`v1.0.0` — SemVer 2.0.0)
> **Proyecto:** **JullBrain / UMIF (Unidad Móvil Informática Forense)**
> **Idea Principal:** Laboratorio Móvil con IA Local para análisis de expedientes judiciales (penales, civiles, mercantiles, tributarios, administrativos, laborales, agrarios, constitucionales e informáticos), agilización de audiencias preliminares y descongestión judicial.
> **Autor:** Jull Ortiz — Abogado · Diseñador UX/UI Especializado en LegalTech & Forense Digital · IBM Enterprise Design Thinking / IBM UX Design Professional (`http://www.sha256.us/`)
> **Stack IA Exclusivo IBM (Auto GPU compatible / CPU):** `IBM Docling (Auto GPU/CPU)` · `EasyOCR Español / RapidOCR PyTorch` · `IBM Data Prep Kit (DPK)` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2 (768d)` · `IBM Granite Guardian 3.2/3.3 (6D)` · `IBM OpenRAG Workspace`
> **Agente de Ingeniería Exclusivo:** **Google Antigravity**
> **Únicos 2 Entornos Soportados:** **Local (Windows / Linux — Auto GPU compatible / CPU)** y **Oracle Cloud Infrastructure Always Free Tier (`VM.Standard.A1.Flex` ARM64 CPU con Podman Rootless)**

---

## 1. Propósito Soberano, Idea Principal y Principio Rector

**JullBrain & UMIF** es un laboratorio móvil de Inteligencia Artificial Jurídica e Informática Forense diseñado para asistir a operadores de justicia (jueces, fiscales, defensores, consultores jurídicos y peritos informáticos) en el análisis determinista de **leyes venezolanas vigentes e históricas** y **expedientes judiciales escaneados**, emitiendo **Dictámenes Preliminares Jurídicos** con **cadena de custodia inmutable**, contribuyendo a la agilización de audiencias, la descongestión judicial y la prevención del retardo procesal.

### Principios Inquebrantables del Diseño
1. **Principio Rector ("El sistema acelera, nunca decide ni sustituye"):** Inspirado en la Resolución CNJ n.° 332/2020, ningún dictamen preliminar generado por IA tiene efecto jurídico sin revisión y validación humana explícita.
2. **Espejo Documental y Cero Alucinación:** Ninguna etapa de ingesta, OCR o chunking puede alterar, resumir ni fusionar artículos o piezas del expediente. Toda respuesta debe anclarse a citas literales verificadas o ejecutar **abstención explícita obligatoria** (`"No encontré evidencia suficiente en los documentos cargados para responder esta pregunta."`).
3. **Control de Vigencia Normativa:** Todo documento se clasifica como `VIGENTE`, `HISTORICO` o `EXPEDIENTE_CASO` (`rama_derecho`, `anio_norma`) para impedir que códigos derogados se confundan con leyes vigentes.
4. **Semáforo Anti-Alucinación IBM Granite Guardian 6D:**
   - 🟢 **Verde (`GROUNDED_OK`):** Todas las citas de artículos (`1–9.999`) existen literalmente en los chunks recuperados.
   - 🟡 **Ámbar (`ABSTENTION_VERIFIED`):** Corpus sin evidencia suficiente; abstención verificada.
   - 🔴 **Rojo (`GUARDIAN_BLOCKED` / `MISGROUNDING_DETECTED`):** Bloqueo de Prompt Injection, manipulación forense (HAP) o cita no respaldada.
5. **Corpus Cerrado y Bóveda Sellada en `RAG/`:** `datos_brutos/`, `Informacion_docling_rag/`, `normativas_chunks/`, `modelos_ia/`, `notebooks_db/`, `lightrag_db/` y `dictamenes_preliminares/` bajo control `SHA-256` y cadena forense `HMAC-SHA256`.

---

## 2. Marco Normativo Nacional y Estándares Forenses Internacionales

### Legislación Nacional de Referencia (Venezuela)
- **CRBV**, **COPP**, **Código Penal**, **Código Civil**, **Código de Comercio**, **COT**, **LOPA**, **LOTTT**, **LOCTI**
- **Ley Especial contra los Delitos Informáticos** (G.O. N.° 37.313)
- **Ley sobre Mensajes de Datos y Firmas Electrónicas** (G.O. N.° 37.072)
- **Ley de Infogobierno** (G.O. N.° 40.274), **Decreto CENIF** (G.O. N.° 39.847) y **Normativas SUSCERTE**
- **Manual Único de Cadena de Custodia de Evidencias Físicas** (MP / CICPC, 2017)

### Estándares Internacionales de Seguridad, IA y Forense Digital
- **Seguridad de la Información e IA:** `ISO/IEC 27001:2022`, `ISO/IEC 27002:2022`, `ISO/IEC 42001`, `NIST AI RMF`
- **Informática Forense y Evidencia Digital:** `ISO/IEC 27037:2012`, `ISO/IEC 27042:2015`, `UNE 197010:2015`, `NIST SP 800-101`, `NIST SP 800-86`, `ACPO v5`, `RFC 3227`, `SWGDE`

---

## 3. Arquitectura 100% IBM (Auto GPU / CPU) y Cadena de Custodia en 4 Niveles

1. **Autoconfiguración Universal de Hardware (`configuracion_hardware.py`):** Prueba real de tensor PyTorch (`CUDA` / `MPS`); usa GPU compatible si existe o conmuta automáticamente a CPU (`JULLBRAIN_FORCE_CPU=1` y Oracle ARM64 fuerzan CPU). Perfiles: `gpu_acelerado`, `ligero`, `estandar`, `alto_rendimiento`, `oracle_arm64_free`.
2. **Extracción Documental (`IBM Docling` + OCR Español):**
   - Auto-detección sobre muestra distribuida de hasta 20 páginas (`>=80%` páginas digitales limpias) y detección de capas OCR heredadas corruptas.
   - `EasyOcrOptions(lang=["es"], use_gpu=auto, model_storage_directory="RAG/modelos_ia/easyocr")` con fallback `RapidOcrOptions(backend="torch")`; imágenes (`.png`, `.jpg`, `.tiff`, `.bmp`, `.webp`) con `force_full_page_ocr=True`.
   - **Expedientes judiciales escaneados (Opción `[14]`):** OCR forzado obligatorio (`modo="ocr"` / `--force-ocr`).
   - **Puerta Forense de Completitud (`check_md_completeness`)**: prohíbe fallback silencioso sin OCR y marca archivos corruptos como `🔴 No convertido [Corrupto]`.
3. **Pipeline Determinista `IBM DPK` (5 Transforms con `SHA-256` por etapa):** `LegalHierarchyTransform` → `MetadataFrontmatterTransform` (YAML OKF + rama + vigencia + hashes forenses) → `LegalArticleChunkerTransform` (atómico 1:1 por artículo `1–9.999` / estructural por expediente + `chunk_sha256`) → `ForensicValidatorTransform` (doble validación cruzada PyMuPDF) → `GraniteGuardianTransform` (PII VE).
4. **Cadena de Custodia Inmutable en 4 Niveles + Sello de Expediente:**
   - **Nivel 1 — Fuente bruta:** `hash_pdf_sha256` capturado **antes** de Docling y re-verificado **después** con `hmac.compare_digest` (`hash_pdf_post_docling_sha256`, `inmutabilidad_fuente_verificada: true`). Si cambia 1 bit → `RAW_SOURCE_ALTERED_DURING_DOCLING` (`CRITICAL`) y abortado.
   - **Nivel 2 — Espejo Markdown:** `hash_md_sha256`.
   - **Nivel 3 — Chunks JSON:** `chunk_sha256` + `chain_of_custody` por fragmento.
   - **Nivel 4 — Bitácora:** `HMAC-SHA256` encadenado con bloqueo atómico inter-proceso en `logs/audit_forensic.jsonl`.
   - **Sellos de expediente:** `<documento>.seal.sha256.json` por pieza parseada y `RAG/dictamenes_preliminares/sello_forense_<expediente>.json` con `hash_seguridad_expediente_sha256`.
5. **Embeddings, Recuperación y Dictámenes:** `Granite Embedding 311M R2 (768d)` + `BM25 + k-NN + RRF + Reranker` (prioridad `VIGENTE` / `EXPEDIENTE_CASO` y artículo exacto) + `granite3.3:8b` (`T=0.0–0.1`, `seed=42`) con fallback extractivo determinista y Dictamen Preliminar firmado.
6. **JullBrain OpenRAG Workspace (`/ui` :8080):** Cuadernos `SHA-256` estilo AnythingLLM, filtro de vigencia, emisión/descarga de dictámenes y auditoría `HMAC-SHA256` en vivo.

---

## 4. Únicos 2 Entornos Soportados

| Entorno | Perfil | Infraestructura |
| :--- | :--- | :--- |
| **1. Local (Windows / Linux)** | `local_profile` (`device: auto`) | Python `3.12–3.14` vía `orquestador_JullBrain.bat` (`docling_env`, Auto GPU compatible / CPU, Air-Gapped Ready). |
| **2. Oracle Cloud Always Free Tier** | `oracle_free_tier_profile` / `always_free_arm64` | `VM.Standard.A1.Flex` (`4 OCPUs ARM64`, `24 GB RAM`, CPU) con **Podman Rootless** (`deploy_oracle.sh`, `Containerfile`, `podman-compose.yml`). |

> Prohibidos: `VM.GPU.A10.1` en Oracle Free Tier, `Streamlit`, `Chocolatey`, `Open WebUI`, `PostgreSQL`, `bge-m3`, instaladores `.exe`/`.spec` y agentes externos a **Google Antigravity**.

---

## 5. Especificación del Encabezado Canónico (`.bat`)

Todo script `.bat` maestro (`orquestador_JullBrain.bat`, `Idea-Principal/header_canonico.bat`) debe estar codificado en **UTF-8 sin BOM** con saltos de línea **CRLF (`\r\n`)**, aprobar [`parser_header_canonico.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/Idea-Principal/parser_header_canonico.py) y declarar los **10 campos canónicos obligatorios**:

| Campo Obligatorio (`@REM`) | Contenido Requerido |
| :--- | :--- |
| `Proyecto` | `Jullbrain / UMIF (Unidad Móvil Informática Forense)` |
| `Idea Principal` | Laboratorio Móvil con IA Local para análisis de expedientes judiciales, agilización de audiencias preliminares y descongestión judicial. |
| `Autor` | `Jull Ortiz` |
| `Rol Profesional` | `Abogado - Diseñador UX/UI Especializado en LegalTech & Forense Digital` |
| `Certificación UX` | `IBM Enterprise Design Thinking / IBM UX Design Professional` |
| `Sitio Web` | `http://www.sha256.us/` |
| `Stack Tecnológico` | Exclusivamente tecnología IBM (Docling Auto GPU/CPU, DPK, Granite 3.3, Embedding R2, Guardian, OpenRAG), Google OKF, Google Antigravity, Podman, Oracle Cloud Free Tier y SHA-256. |
| `Leyes Nacionales` | Ley Delitos Informáticos, Mensajes de Datos y Firmas, Infogobierno, Decreto CENIF, SUSCERTE, Manual Cadena de Custodia, COPP, Código Penal. |
| `Estándares Int.` | ISO/IEC 27001/27002/27037/27042/42001, NIST AI RMF, UNE 197010, NIST SP 800-101/800-86, ACPO v5, RFC 3227, SWGDE. |
| `Licencia` | `Apache 2.0` |
