---
name: JullBrain-extractor-metadata-legal
description: Skill experto en extracción de metadatos jurídicos Google OKF y sellado forense YAML (metadata_extractor.py): rama del derecho (Penal, Civil, Mercantil, Tributario, Administrativo, Laboral, Constitucional, Agrario, Informático Forense), vigencia normativa (VIGENTE vs HISTORICO), Gaceta Oficial, fecha, organismo emisor y cadena de custodia SHA-256.
---

# 🏛️ JullBrain — Extractor Experto de Metadatos Jurídicos y Vigencia Normativa

Gobierna [`jullbrain/transforms/metadata_extractor.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/metadata_extractor.py).

---

## 1. Taxonomía Jurídica Multidisciplinaria y Control de Vigencia
En un análisis de casos reales conviven **leyes vigentes actuales** (Código Civil 1982, COPP, COT, Código de Comercio, LOCTI) con **normativas históricas o expedientes de archivo** (ej. Código Civil 1896/1904, Codificación de Páez, escrituras 1900–1901). Mezclar ambos contextos genera errores jurídicos graves; por ello todo `.md` y `.json` debe llevar metadatos deterministas **sin inventar datos ausentes**:

1. **Rama del Derecho Principal (`rama_derecho`):**
   - Clasifica determinísticamente según ruta/carpeta, título y vocabulario jurídico en: `penal`, `civil`, `mercantil`, `tributario`, `administrativo`, `constitucional`, `laboral`, `agrario`, `informatico_forense`, `jurisprudencia` o `general`.
2. **Vigencia y Cronología (`anio_norma` y `estado_vigencia`):**
   - Extrae `anio_norma` de `fecha_publicacion`, título, nombre de archivo o texto inicial.
   - Clasifica `estado_vigencia`:
     - **`HISTORICO`**: normas históricas/derogadas (p. ej. `anio_norma < 1950`, colección `1821–1922`, o mención explícita de derogación total).
     - **`VIGENTE`**: normativa contemporánea o sin indicio de derogación histórica.
     - **`EXPEDIENTE_CASO`**: escrituras, sentencias, actas, contratos o piezas procesales de un caso concreto.
3. **Título Oficial Limpio (`extract_official_title`):**
   - Excluye encabezados estructurales genéricos (`PREAMBULO`, `INDICE DE ARTICULOS`, `DIGITALIZADO POR`, `PROCESAMIENTO ESTRUCTURADO`, `LIBRO`, `TITULO`, `CAPITULO`).
4. **Sellado Criptográfico Forense en Frontmatter YAML:**
   - Campos obligatorios: `tipo_instrumento`, `nombre_oficial`, `rama_derecho`, `estado_vigencia`, `anio_norma`, `pais`, `organismo_emisor`, `gaceta_oficial`, `fecha_publicacion`, `articulos_detectados`, `categorias`, `hash_pdf_sha256`, `hash_md_sha256`, `estandar_forense`, `autor_procesamiento`, `sistema`, `version_md`, `procesado_en`.

---

## 2. Regla de Cero Invención y Propagación
- Si `gaceta_oficial`, `organismo_emisor` o `fecha_publicacion` no figuran explícitamente en el documento fuente, dejar `""` (nunca completar desde memoria paramétrica del LLM).
- Propagar todos los metadatos (especialmente `rama_derecho`, `estado_vigencia`, `anio_norma` y `hash_pdf_sha256`) a cada chunk en `LegalArticleChunker` y a `LocalHybridIndexer` para habilitar filtrado y verificación en dictámenes preliminares.
