# ⚖️ JullBrain & UMIF `v1.0.0` — Sistema Legal-RAG Soberano (100% IBM · CPU-Only)

[![SemVer 2.0.0](https://img.shields.io/badge/SemVer-2.0.0--v1.0.0-blue)](https://semver.org/lang/es/)
[![Stack IBM](https://img.shields.io/badge/IBM%20AI-Docling%20CPU%20%7C%20DPK%20%7C%20Granite%203.3%20%7C%20OpenRAG-052FAD)](https://github.com/ibm-granite)
[![Python 3.12-3.14](https://img.shields.io/badge/Python-3.12%20--%203.14-3776AB)](https://www.python.org/)

> **Laboratorio Móvil de IA Local e Informática Forense (UMIF) para Descongestión Judicial**
> **Principio Rector:** *"El sistema acelera, nunca decide ni sustituye el criterio jurisdiccional."*
> **Stack IA Exclusivo IBM (100% CPU-Only):** `IBM Docling (CPU)` · `IBM Data Prep Kit (DPK)` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2 (768d)` · `IBM Granite Guardian 3.2/3.3 (6D)` · `IBM OpenRAG Workspace`
> **Únicos 2 Entornos Soportados:** **1. Local (Windows CPU)** · **2. Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64)**
> **Versionado:** **[Semantic Versioning 2.0.0 (`v1.0.0`)](https://semver.org/)** desde [`jullbrain/version.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/version.py)

---

## 1. Arquitectura Modular (`jullbrain/`) y Núcleo Único (`RAG/`)

Todo el flujo de datos y los modelos IA residen aislados dentro de `RAG/` para garantizar soberanía de datos, operación *Air-Gapped* y cadena de custodia forense (**ISO/IEC 27037**, **ISO/IEC 27042**, **ISO/IEC 42001**, **NIST AI RMF**):

```text
JullBrain/
├── RAG/                                  [NÚCLEO CENTRAL DE DATOS Y MODELOS IA]
│   ├── datos_brutos/                     PDFs de Gacetas Oficiales, Códigos, Leyes y Formatos_Word/
│   ├── Informacion_docling_rag/          Markdown legalizado (Encabezado Canónico + YAML OKF) y JSON
│   ├── normativas_chunks/                Chunks atómicos por artículo (1 artículo = 1 unidad)
│   ├── modelos_ia/                       Bóveda Criptográfica Local (Sellada SHA-256)
│   │   ├── docling/                      Artefactos IBM Docling (CPU-Only)
│   │   ├── granite_embeddings/           ibm-granite/granite-embedding-311m-multilingual-r2 (768d)
│   │   ├── granite_llm/                  ibm-granite/granite-3.3-8b-instruct-GGUF
│   │   ├── granite_guardian/             ibm/granite3.2-guardian:5b (Guardrails 6D)
│   │   └── ollama/                       Blobs locales para Ollama
│   ├── notebooks_db/                     Cuadernos estilo AnythingLLM aislados con firma SHA-256
│   └── lightrag_db/                      Grafo de conocimiento normativo (100% IBM Granite)
│
├── jullbrain/                            [FRAMEWORK SENIOR: IBM DPK + GRANITE + OPENRAG]
│   ├── config.py                         Configuración soberana y gobernanza de modelos IBM
│   ├── version.py                        SSOT Semantic Versioning 2.0.0 (v1.0.0)
│   ├── dpk_framework.py                  Pipeline IBM Data Prep Kit (5 Transforms con huella SHA-256)
│   ├── transforms/                       Docling CPU-Only, Legalizer VE, Metadata OKF, LegalChunker, Validator
│   ├── granite/                          Embedder Multilingual R2 (768d), RAG Engine, OpenRAG Adapter, LightRAG
│   ├── security/                         AuditLogger (HMAC-SHA256), Granite Guardian 6D, Forensic Sync
│   ├── retrieval/                        LocalHybridIndexer (BM25 + Coseno + RRF) y NotebookManager (SHA-256)
│   ├── runtime/                          CPUProfiler (100% CPU-Only) y Cleanup
│   └── interfaces/                       FastAPI Zero-Trust (:8080), OpenRAG Workspace (/ui) y CLI Rich
│
├── orquestador_JullBrain.bat             Iniciador Local Maestro (Windows CPU-Only)
├── orquestador.py / convert_normativas.py / app.py   Puntos de entrada ligeros
├── Containerfile / podman-compose.yml / deploy_oracle.sh   Despliegue OCI Always Free Tier
└── Idea-Principal/CANONICO.md            Especificación Canónica Maestra del Proyecto
```

---

## 2. Flujo Anti-Alucinación para Documentos Jurídicos (100% IBM CPU-Only)

1. **Inspección Forense (`validate_pdf_magic_bytes`):** Verifica cabecera binaria `%PDF-` y hash `SHA-256` antes de abrir cualquier documento.
2. **Ingesta `IBM Docling` en Procesador (`CUDA_VISIBLE_DEVICES=""`):**
   - Detección automática PDF digital vs escaneado (`detect_pdf_needs_ocr`): evita ruido OCR en Gacetas Oficiales digitales nativas y usa `EasyOcrOptions(lang=["es"], use_gpu=False)` solo en documentos escaneados.
   - `AcceleratorOptions(device=AcceleratorDevice.CPU)` con afinidad dinámica de hilos.
3. **Pipeline Determinista `IBM DPK` (`IBMDataPrepPipeline`):**
   - Limpia encabezados repetidos de Gaceta Oficial y reconstruye artículos divididos entre páginas (`legalizer.py`).
   - Extrae metadata jurídica venezolana en YAML Frontmatter (`metadata_extractor.py`).
   - Fragmenta atómicamente 1 artículo = 1 chunk (`LegalArticleChunker`).
   - Ejecuta **Doble Validación Cruzada** contra el PDF original vía PyMuPDF (`cross_validate_against_pdf`).
4. **Guardrails 6D & Semáforo (`IBM Granite Guardian`):**
   - Pre-inferencia: bloqueo de Prompt Injection, manipulación forense (HAP) y redacción opcional de PII venezolano (Cédulas `V-/E-`, `RIF`, teléfonos).
   - Post-inferencia: verificación `verify_groundedness()` de cada artículo citado (🟢 `GROUNDED_OK`, 🟡 `ABSTENTION_VERIFIED`, 🔴 `GUARDIAN_BLOCKED`/`MISGROUNDING_DETECTED`).

---

## 3. Interfaz *JullBrain OpenRAG Workspace* (Cuadernos estilo AnythingLLM)

JullBrain incluye una interfaz web autocontenida de 3 paneles (`GET /ui` en `http://127.0.0.1:8080/ui`) implementada bajo el patrón **IBM OpenRAG** (`embedded` local por defecto o conector `external` a servidor OpenRAG con Langflow + OpenSearch):

- **Panel Izquierdo:** Creación/selección/borrado transaccional de cuadernos sellados con `SHA-256` y **Control de IA Local IBM** (selección de motor OpenRAG, modelo IBM Granite, temperatura jurídica estricta `0.0–0.1` y redacción PII).
- **Panel Central:** Chat jurídico-forense por cuaderno con semáforo anti-alucinación, citas literales verificadas y botón **"Fijar en Notas"**.
- **Panel Derecho:** Gestión de fuentes del cuaderno (subida PDF `%PDF-`, ingesta directa de texto legal o vinculación desde `RAG/Informacion_docling_rag/`), notas forenses fijadas y visor de cadena `HMAC-SHA256`.

---

## 4. Los 2 Únicos Modos de Uso

### Modo 1 — Ejecución Local en Windows (CPU-Only)
```cmd
orquestador_JullBrain.bat
```
- Configura variables `CPU-Only` (`CUDA_VISIBLE_DEVICES=""`, hilos OpenMP/MKL/Docling) y rutas de la bóveda `RAG/modelos_ia/`.
- Inicia la consola interactiva (`orquestador.py`) o lanza directamente el **OpenRAG Workspace** en `http://127.0.0.1:8080/ui`:
```cmd
orquestador_JullBrain.bat --web
```

### Modo 2 — Oracle Cloud Infrastructure (OCI) Always Free Tier (`VM.Standard.A1.Flex`)
Optimizado específicamente para la instancia gratuita Ampere A1 (`4 OCPUs ARM64`, `24 GB RAM`, **CPU-Only**) con **Podman Rootless**:
```bash
bash deploy_oracle.sh
```
- Construye [`Containerfile`](file:///c:/VS%20CODE/CODIGO/JullBrain/Containerfile) con PyTorch CPU-Only y levanta [`podman-compose.yml`](file:///c:/VS%20CODE/CODIGO/JullBrain/podman-compose.yml) (`jullbrain-core` 6 GB RAM + `jullbrain-ollama` 14 GB RAM).
- Para levantar adicionalmente `OpenSearch` + `Langflow` (OpenRAG Server completo dentro de los 24 GB):
```bash
podman compose -f podman-compose.yml --profile openrag-full up -d
```

---

## 5. Endpoints Principales de la API REST (`:8080`)

| Método | Ruta | Función |
| :--- | :--- | :--- |
| `GET` | `/ui` | Interfaz Web **JullBrain OpenRAG Workspace** (estilo AnythingLLM). |
| `GET` | `/health` | Estado de salud CPU-Only, OpenRAG, Ollama, Guardian 6D y bóveda `RAG/modelos_ia/`. |
| `GET` / `POST` | `/api/v1/ibm/models` · `/api/v1/ibm/config` | Diagnóstico CPU/Ollama y control estricto de parámetros IBM (`T <= 0.1`). |
| `POST` | `/api/v1/upload` | Subida forense de PDFs con validación `%PDF-` y `SHA-256`. |
| `GET` / `POST` / `DELETE` | `/api/v1/notebooks` · `.../documents/attach` · `.../notes` | Gestión completa de cuadernos SHA-256, fuentes y notas fijadas. |
| `POST` | `/api/v1/query` | Consulta OpenRAG con IBM Granite 3.3 + Semáforo Granite Guardian 6D. |
| `GET` | `/api/v1/audit` | Bitácora criptográfica inmutable `HMAC-SHA256` (`logs/audit_forensic.jsonl`). |

---

## 6. Verificación Canónica y Suite de QA Testing

```powershell
# Validar encabezados canónicos .bat (UTF-8 sin BOM + CRLF)
.\docling_env\Scripts\python.exe Idea-Principal\parser_header_canonico.py orquestador_JullBrain.bat
.\docling_env\Scripts\python.exe Idea-Principal\parser_header_canonico.py Idea-Principal\header_canonico.bat

# Ejecutar suite completa de pruebas QA & Ciberseguridad Offline
.\docling_env\Scripts\python.exe -m unittest discover tests -v
```
