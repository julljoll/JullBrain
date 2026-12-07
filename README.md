# ⚖️ JullBrain & UMIF `v1.0.0` — IA Legal-RAG Soberana y Forense (100% IBM · Auto GPU/CPU)

> *"El sistema acelera, nunca decide ni sustituye el criterio jurisdiccional."* — Principio Rector (Resolución CNJ n.° 332/2020)

---

## 1. ¿Para qué sirve esta tecnología?

**JullBrain & UMIF** (*Unidad Móvil de Informática Forense*) es una plataforma de **Inteligencia Artificial Jurídica Multidisciplinaria (Legal-RAG) y Ciberseguridad Forense** diseñada para asistir a jueces, fiscales, defensores, consultores jurídicos y peritos forenses en el análisis verificable de **expedientes judiciales y leyes venezolanas vigentes e históricas** (*Penal, Civil, Mercantil, Tributario, Administrativo, Laboral, Constitucional, Agrario e Informático Forense*), operando **100% local (*Air-Gapped*) con autoconfiguración adaptativa de hardware (GPU compatible o CPU)** o en **Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64)**.

En concreto, permite:

- **Análisis integral de expedientes judiciales y Dictámenes Preliminares (`Opción [14]` / `--analizar-expediente`):** selecciona una carpeta de caso o documento, verifica su completitud (*Puerta Error Cero*), cruza las piezas probatorias contra leyes vigentes por rama del derecho y emite **Dictámenes Preliminares Jurídicos** firmados y exportados en `RAG/dictamenes_preliminares/` (`.md` + `.json`).
- **Ingesta forense PDF, Word e Imágenes (`IBM Docling Auto GPU/CPU` + `EasyOCR Español` + `IBM DPK`):**
  - Autodetección de páginas digitales limpias vs escaneos/OCR heredado corrupto sobre muestra distribuida de hasta 20 páginas.
  - Soporte nativo de imágenes (`.png`, `.jpg`, `.jpeg`, `.tiff`, `.bmp`, `.webp`) con `EasyOCR` en español (`RAG/modelos_ia/easyocr/`) y fallback automático a `RapidOCR` (`PyTorch`).
  - Controles interactivos en vivo (`[P]` Pausar, `[R]` Reanudar, `[C]` Cancelar con guardado de checkpoints) y reconstrucción de artículos `1–9.999` (incluyendo formato venezolano con punto de millar `Art. 1.955`).
- **Control de vigencia normativa y cero alucinaciones (`IBM Granite 3.3` + `Granite Embedding 311M R2` + `Granite Guardian 6D`):**
  - Distingue automáticamente `VIGENTE`, `HISTORICO` y `EXPEDIENTE_CASO` (`metadata_extractor.py`) para impedir que códigos derogados se confundan con leyes vigentes.
  - Búsqueda híbrida `BM25 + k-NN 768d + RRF + Reranker Jurídico` con temperatura estricta (`0.0–0.1`, `seed=42`) y semáforo obligatorio:
    - 🟢 **Anclado (`GROUNDED_OK`):** 100% de los artículos citados existen literalmente en la evidencia recuperada.
    - 🟡 **Abstención verificada (`ABSTENTION_VERIFIED`):** abstención explícita cuando falta evidencia documental.
    - 🔴 **Bloqueado (`GUARDIAN_BLOCKED` / `MISGROUNDING_DETECTED`):** neutraliza *Prompt Injection*, manipulación probatoria o citas no verificadas.
- **Cadena de custodia inmutable en 4 niveles a efectos jurídicos:**
  - `hash_pdf_sha256` (fuente original) → `hash_md_sha256` (espejo Markdown) → `chunk_sha256` (unidad normativa/probatoria JSON) → `HMAC-SHA256` con bloqueo atómico inter-proceso en `logs/audit_forensic.jsonl`, bajo **ISO/IEC 27037:2012**, **ISO/IEC 27042:2015**, **ISO/IEC 42001**, **NIST AI RMF** y **Manual Único de Cadena de Custodia (MP/CICPC 2017)**.

---

## 2. Inicio Rápido y Modos de Ejecución

```bat
:: Menú interactivo completo [0-14] con autoconfiguración automática GPU compatible / CPU
orquestador_JullBrain.bat

:: Analizar directamente un expediente judicial y emitir Dictamen Preliminar con Cadena de Custodia
orquestador_JullBrain.bat --analizar-expediente

:: Modos rápidos optimizados de conversión y mantenimiento
orquestador_JullBrain.bat --solo-texto
orquestador_JullBrain.bat --solo-ocr
orquestador_JullBrain.bat --marcar-corruptos
orquestador_JullBrain.bat --web
```

- **Workspace Web estilo AnythingLLM:** `http://127.0.0.1:8080/ui` (cuadernos sellados `SHA-256`, buscador de las 121+ normativas del corpus, filtro de vigencia, emisión y descarga de dictámenes preliminares `.md` y auditoría `HMAC-SHA256` en vivo).
- **Tutorial Interactivo Offline Paso a Paso:** [`docs/tutorial_integracion_jullbrain.html`](docs/tutorial_integracion_jullbrain.html).

---

## 3. Nivel Tecnológico Respecto a Centros Líderes de Investigación

| Dimensión Técnica | Referencia Académica Internacional | Implementación en JullBrain `v1.0.0` |
| :--- | :--- | :--- |
| **Parsing Documental y Chunking Jurídico** | **MIT-IBM Watson AI Lab** (*IBM Docling*, *IBM Data Prep Kit*) y **Harvard LIL**. | **Paridad directa:** pipeline `IBM Docling` + `IBM DPK` en 5 etapas con chunking dual (atómico 1:1 para artículos `1–9.999` y estructural para expedientes) y doble validación cruzada `PyMuPDF`. |
| **Recuperación Híbrida y Vigencia** | **Stanford / CMU / UC Berkeley** (`BM25` + dense retrieval + `RRF` + *reranking* + GraphRAG). | **Vanguardia aplicada:** `BM25` jurídico + embeddings `Granite R2 (768d)` + `RRF` + *reranker* sensible a número exacto de artículo, rama y vigencia (`VIGENTE` vs `HISTORICO`) + `LightRAG`. |
| **Control Anti-Alucinación en Derecho** | **Stanford RegLab** documentó tasas de 17%–33% de alucinación en sistemas legales sin verificación post-generación. | **Mitigación determinista:** `T=0.0–0.1`, abstención obligatoria, verificación post-generación `verify_groundedness` (`1–9.999`) y degradación automática a citas literales. |
| **Privacidad Air-Gapped y Valor Probatorio** | Mayoría de prototipos dependen de APIs externas sin cadena de custodia forense. | **Diferenciador forense:** operación 100% *Air-Gapped* (Auto GPU/CPU), bóveda criptográfica `RAG/modelos_ia/` sellada con `SHA-256`, redacción PII venezolana y cadena `HMAC-SHA256`. |
