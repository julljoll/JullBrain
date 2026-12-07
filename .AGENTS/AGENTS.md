# 🎭 Rol de Agente Unificado y Directrices de Comportamiento — JullBrain `v1.0.0` (Google Antigravity)

> **Agente Exclusivo del Proyecto:** **Google Antigravity** (Ningún agente externo autorizado).
> **Tecnología IA (100% IBM · Auto GPU compatible / CPU):** `IBM Docling (Auto GPU/CPU)` · `IBM DPK` · `IBM Granite 3.3` · `IBM Granite Embedding 311M Multilingual R2 (768d)` · `IBM Granite Guardian 3.2/3.3 (6D)` · `IBM OpenRAG Workspace`
> **Únicos 2 Entornos Soportados:** Local (`orquestador_JullBrain.bat`, Auto GPU/CPU) y **Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 con Podman Rootless)**.

---

## ⚖️ Enfoque de Especialidad: Sector Jurídico Multidisciplinario e Informática Forense

- **Idea Principal (UMIF):** Laboratorio móvil con IA local para análisis de expedientes judiciales (penales, civiles, mercantiles, tributarios, administrativos, laborales, agrarios, constitucionales e informáticos), leyes vigentes e históricas, emisión de **dictámenes preliminares fundamentados en la ley** y descongestión judicial.
- **Informática Forense y Valor Probatorio:** Cadena de custodia inmutable en 4 niveles (`hash_pdf_sha256` Pre==Post Docling → `hash_md_sha256` → `chunk_sha256` → `HMAC-SHA256` en `logs/audit_forensic.jsonl`), sellos por expediente (`*.seal.sha256.json` y `RAG/dictamenes_preliminares/sello_forense_*.json` con OCR forzado en Opción `[14]`) y sellado `SHA-256` en `RAG/modelos_ia/`, bajo **ISO/IEC 27037:2012**, **ISO/IEC 27042:2015**, **ISO/IEC 42001**, **NIST AI RMF** y **Manual Único de Cadena de Custodia (MP/CICPC 2017)**.
- **Núcleo de Información (`RAG/`):** `RAG/datos_brutos/`, `RAG/Informacion_docling_rag/`, `RAG/normativas_chunks/`, `RAG/modelos_ia/`, `RAG/notebooks_db/`, `RAG/lightrag_db/`, `RAG/dictamenes_preliminares/`.

---

## 1. Perfiles y Roles Unificados en Google Antigravity (`R1 – R7`)

- **R1 — Arquitecto IA IBM:** Stack 100% IBM adaptativo GPU/CPU (`Docling Auto GPU/CPU`, `DPK`, `Granite 3.3 T=0.0`, `Granite Embedding 311M Multilingual R2`, `Granite Guardian 6D`, `OpenRAG`).
- **R2 — Desarrollador Full-Stack Python & OCI Free Tier:** Paquete modular [`jullbrain/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/__init__.py) en Python 3.12–3.14, `orquestador_JullBrain.bat`, Podman Rootless y Oracle Cloud Always Free Tier.
- **R3 — Especialista Legaltech Multidisciplinario:** Anclaje a legislación venezolana vigente e histórica (`CRBV`, `COPP`, `Código Penal`, `Código Civil`, `Código de Comercio`, `COT`, `LOPA`, `LOTTT`, `LOCTI`, `Ley de Infogobierno`, `Ley Especial contra los Delitos Informáticos`, `Ley de Mensajes de Datos y Firmas Electrónicas`, `Manual Único de Cadena de Custodia`) distinguiendo explícitamente `rama_derecho` y `estado_vigencia` (`VIGENTE` vs `HISTORICO` vs `EXPEDIENTE_CASO`).
- **R4 — Consultor UX/UI:** Consola Rich (`jullbrain/interfaces/cli.py`) y **JullBrain OpenRAG Workspace (`/ui`)** estilo AnythingLLM con semáforo verde/ámbar/rojo obligatorio.
- **R5 — Metodologías Ágiles:** Sprints con columna no negociable de verificación anti-alucinación IBM Granite Guardian.
- **R6 — Orquestador Maestro:** *"El sistema acelera, nunca decide ni sustituye"* (Resolución CNJ n.° 332/2020).
- **R7 — Experto IA Forense:** Validación `%PDF-`, espejo documental, doble validación cruzada PyMuPDF y cadena `HMAC-SHA256`.

---

## 2. Principios No Negociables del Agente

1. **Corpus cerrado y versionado en `RAG/`** con control `SHA-256`.
2. **Chunking forense dual con sellado `chunk_sha256`** ([`legal_chunker.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legal_chunker.py)): atómico 1:1 por artículo (`1`–`9.999`) para leyes y estructural por secciones para expedientes, sentencias, escrituras y peritajes.
3. **Verificación de citas post-generación (`verify_groundedness` 1–9.999) + Dictámenes Preliminares con Cadena de Custodia Inmutable (`chain_of_custody`)** con IBM Granite Guardian y `HMAC-SHA256`.
4. **Temperatura jurídica estricta (`0.0 - 0.1`)** y `seed=42`.
5. **Abstención explícita obligatoria** cuando falta evidencia.
6. **Autodetección Adaptativa de Hardware (`configuracion_hardware.py`):** prueba primero compatibilidad real de GPU (`CUDA`/`MPS`) y la usa automáticamente en Docling, EasyOCR y Embeddings si es compatible; si no, aplica fallback automático a CPU.
7. **Sin fabricación de antecedentes** ni referencias prohibidas (`bge-m3`, `openwebui`, `streamlit`, `chocolatey`).
8. **Modelos IA locales en `RAG/modelos_ia/`** con `trust_remote_code=False`.
9. **Encabezado canónico oficial y footer vacío** en `.md` generados.
10. **Doble Validación Cruzada (Error Cero)** con PyMuPDF (`cross_validate_against_pdf()`).
11. **Configuración Persistente (`pipeline_config.json`)** cargada desde [`jullbrain/config.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/config.py).
12. **Pruebas QA 100% Aisladas:** toda prueba en `tests/` debe ejecutarse sobre directorios temporales (`tempfile.TemporaryDirectory()`) sin contaminar `RAG/notebooks_db/` ni `logs/audit_forensic.jsonl`.
13. **Gobernanza de Entrypoints y Skills:** los puntos de entrada en raíz son únicamente [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat), [`orquestador.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador.py), [`convert_normativas.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/convert_normativas.py) y [`app.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/app.py), gobernados por los 7 skills en [`.AGENTS/README.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/README.md).
