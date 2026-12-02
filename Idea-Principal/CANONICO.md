# Documento Canónico Maestro — JullBrain & UMIF `v0.4.0`

> **Estado:** CANÓNICO OFICIAL (`v0.4.0` — SemVer 2.0.0)
> **Proyecto:** **JullBrain / UMIF (Unidad Móvil Informática Forense)**
> **Idea Principal:** Laboratorio Móvil con IA Local para análisis de expedientes penales, agilización de audiencias preliminares y descongestión judicial.
> **Autor:** Jull Ortiz — Abogado · Diseñador UX/UI Especializado en LegalTech & Forense Digital · IBM Enterprise Design Thinking / IBM UX Design Professional (`http://www.sha256.us/`)
> **Stack IA Exclusivo IBM (CPU-Only):** `IBM Docling (CPU-Only)` · `IBM Data Prep Kit (DPK)` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2 (768d)` · `IBM Granite Guardian 3.2/3.3 (6D)` · `IBM OpenRAG Workspace`
> **Agente de Ingeniería Exclusivo:** **Google Antigravity**
> **Únicos 2 Entornos Soportados:** **Local (Windows CPU)** y **Oracle Cloud Infrastructure Always Free Tier (`VM.Standard.A1.Flex` ARM64 CPU-Only con Podman)**

---

## 1. Propósito Soberano, Idea Principal y Principio Rector

**JullBrain & UMIF (Unidad Móvil Informática Forense)** es un laboratorio móvil de Inteligencia Artificial Jurídica e Informática Forense diseñado para asistir a operadores de justicia (jueces, fiscales, defensores y peritos informáticos) en el análisis determinista de leyes venezolanas y expedientes penales complejos, contribuyendo a la **agilización de audiencias preliminares**, la **descongestión judicial** y la **prevención de la corrupción y el retardo procesal**.

### Principios Inquebrantables del Diseño
1. **Principio Rector ("El sistema acelera, nunca decide ni sustituye"):** Inspirado en la Resolución CNJ n.° 332/2020, ningún borrador o análisis generado por IA tiene efecto jurídico sin revisión y validación humana explícita.
2. **Espejo Documental y Cero Alucinación:** Ninguna etapa de ingesta, OCR o chunking puede alterar, resumir ni fusionar artículos del texto legal original. Toda respuesta debe estar anclada a citas literales verificadas o ejecutar **abstención explícita obligatoria** (`"No encontré evidencia suficiente en los documentos cargados para responder esta pregunta."`).
3. **Semáforo Anti-Alucinación IBM Granite Guardian 6D:**
   - 🟢 **Verde (`GROUNDED_OK`):** Todas las citas de artículos existen literalmente en los chunks recuperados.
   - 🟡 **Ámbar (`ABSTENTION_VERIFIED`):** Corpus sin evidencia suficiente; abstención verificada.
   - 🔴 **Rojo (`GUARDIAN_BLOCKED` / `MISGROUNDING_DETECTED`):** Bloqueo de Prompt Injection, manipulación forense (HAP) o cita no respaldada.
4. **Corpus Normativo Cerrado y Bóveda Sellada en `RAG/`:** Todos los documentos y pesos de modelos residen aislados en `RAG/` (`datos_brutos/`, `Informacion_docling_rag/`, `normativas_chunks/`, `modelos_ia/`, `notebooks_db/`, `lightrag_db/`) bajo control de integridad `SHA-256` y cadena forense `HMAC-SHA256`.

---

## 2. Marco Normativo Nacional y Estándares Forenses Internacionales

### Legislación Nacional de Referencia (Venezuela)
- **Código Orgánico Procesal Penal (COPP)** y **Código Penal**
- **Ley Especial contra los Delitos Informáticos** (Gaceta Oficial N.° 37.313)
- **Ley sobre Mensajes de Datos y Firmas Electrónicas** (Gaceta Oficial N.° 37.072)
- **Ley de Infogobierno** (Gaceta Oficial N.° 40.274)
- **Decreto CENIF** (Gaceta Oficial N.° 39.847) y **Normativas SUSCERTE**
- **Manual Único de Cadena de Custodia de Evidencias Físicas** (Ministerio Público / CICPC, 2017)

### Estándares Internacionales de Seguridad, IA y Forense Digital
- **Seguridad de la Información e IA:** `ISO/IEC 27001:2022`, `ISO/IEC 27002:2022`, `ISO/IEC 42001`, `NIST AI RMF`
- **Informática Forense y Evidencia Digital:** `ISO/IEC 27037:2012`, `ISO/IEC 27042:2015`, `UNE 197010:2015`, `NIST SP 800-101`, `NIST SP 800-86`, `ACPO v5`, `RFC 3227`, `SWGDE`

---

## 3. Arquitectura 100% IBM (CPU-Only) y OpenRAG Workspace

1. **Extracción Documental (`IBM Docling` 100% CPU-Only):**
   - Ejecución estricta en procesador (`AcceleratorDevice.CPU`, `CUDA_VISIBLE_DEVICES=""`), **cero GPU**.
   - Detección inteligente PDF digital vs escaneado (`detect_pdf_needs_ocr`) y `EasyOcrOptions(lang=["es"], use_gpu=False)` para evitar ruido OCR en Gacetas Oficiales nativas.
2. **Pipeline Determinista `IBM Data Prep Kit (DPK)` (`jullbrain/`):**
   - `LegalHierarchyTransform` (limpieza de cabeceras repetidas de Gaceta Oficial + jerarquía `LIBRO > TÍTULO > CAPÍTULO > SECCIÓN > SUBSECCIÓN > Artículo > Parágrafo / Disposición / Anexo`) → `MetadataFrontmatterTransform` (YAML OKF + `SHA-256`) → `LegalArticleChunkerTransform` (chunking atómico 1:1 por artículo) → `ForensicValidatorTransform` (doble validación cruzada Markdown vs PDF original con PyMuPDF) → `GraniteGuardianTransform`.
3. **Embeddings y Recuperación (`IBM Granite Embedding 311M Multilingual R2`):**
   - Modelo multilingüe nativo de `768` dimensiones (`ibm-granite/granite-embedding-311m-multilingual-r2`, `trust_remote_code=False`) ejecutado en CPU desde `RAG/modelos_ia/granite_embeddings/`.
4. **Interfaz *JullBrain OpenRAG Workspace* (Cuadernos estilo AnythingLLM — `/ui`):**
   - Basada en el patrón **IBM OpenRAG** en modo **`embedded`** por defecto (BM25 + Similitud Coseno `768d` + RRF + `granite3.3:8b` con temperatura `0.0–0.1` y `seed=42`) o modo **`external`** hacia servidor OpenRAG (`Langflow` + `OpenSearch`).
   - Workspace web autocontenido de 3 paneles (`Cuadernos y Control IA IBM` | `Chat con Semáforo Guardian` | `Fuentes, Notas y Auditoría HMAC-SHA256`) en `http://127.0.0.1:8080/ui`.

---

## 4. Únicos 2 Entornos Soportados (Cero Modos Obsoletos)

| Entorno | Perfil | Infraestructura |
| :--- | :--- | :--- |
| **1. Local (Windows CPU)** | `local_profile` | Estación Windows 64-bit con Python `3.12–3.14` ejecutada vía `orquestador_JullBrain.bat` (CPU-Only, `docling_env`, Air-Gapped Ready). |
| **2. Oracle Cloud Always Free Tier** | `oracle_free_tier_profile` / `always_free_arm64` | Instancia gratuita `VM.Standard.A1.Flex` (`4 OCPUs ARM64`, `24 GB RAM`, CPU-Only) con **Podman Rootless** (`deploy_oracle.sh`, `Containerfile`, `podman-compose.yml`). |

> Quedan eliminados y prohibidos: detección/uso de GPU (`CUDA`, `ROCm`, `DirectML`, `VM.GPU.A10.1`), `Streamlit`, `Chocolatey`, `Open WebUI`, `PostgreSQL`, `bge-m3` y agentes externos a **Google Antigravity**.

---

## 5. Especificación del Encabezado Canónico (`.bat`)

Todo script `.bat` maestro (`orquestador_JullBrain.bat`, `Idea-Principal/header_canonico.bat`) debe estar codificado en **UTF-8 sin BOM** con saltos de línea **CRLF (`\r\n`)**, aprobar [`parser_header_canonico.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/Idea-Principal/parser_header_canonico.py) y declarar los **10 campos canónicos obligatorios**:

| Campo Obligatorio (`@REM`) | Contenido Requerido |
| :--- | :--- |
| `Proyecto` | `Jullbrain / UMIF (Unidad Móvil Informática Forense)` |
| `Idea Principal` | Laboratorio Móvil con IA Local para análisis de expedientes penales, agilización de audiencias preliminares y descongestión judicial. |
| `Autor` | `Jull Ortiz` |
| `Rol Profesional` | `Abogado - Diseñador UX/UI Especializado en LegalTech & Forense Digital` |
| `Certificación UX` | `IBM Enterprise Design Thinking / IBM UX Design Professional` |
| `Sitio Web` | `http://www.sha256.us/` |
| `Stack Tecnológico` | Exclusivamente tecnología IBM (CPU-Only), Google OKF, Google Antigravity, Podman, Oracle Cloud Free Tier y SHA-256. |
| `Leyes Nacionales` | Ley Delitos Informáticos, Mensajes de Datos y Firmas, Infogobierno, Decreto CENIF, SUSCERTE, Manual Cadena de Custodia, COPP, Código Penal. |
| `Estándares Int.` | ISO/IEC 27001/27002/27037/27042/42001, NIST AI RMF, UNE 197010, NIST SP 800-101/800-86, ACPO v5, RFC 3227, SWGDE. |
| `Licencia` | `Apache 2.0` |
