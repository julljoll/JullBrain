---
name: JullBrain-analizador-jerarquia-legal
description: Skill experto en estructuración jurídica venezolana (legalizer.py) y chunking forense RAG (legal_chunker.py) para leyes vigentes/históricas y expedientes judiciales de todas las ramas (Penal, Civil, Mercantil, Tributario, Administrativo, Laboral, Constitucional, Agrario e Informático). Úsalo cuando artículos (incluyendo 1.000-9.999) no se detecten bien, la jerarquía esté desalineada o necesites optimizar la granularidad JSON para RAG sin alucinaciones.
---

# ⚖️ JullBrain — Analizador Experto de Jerarquía Legal y Chunking Forense RAG

Gobierna [`jullbrain/transforms/legalizer.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legalizer.py) y [`jullbrain/transforms/legal_chunker.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legal_chunker.py).

---

## 1. Principio de Espejo Documental y Jerarquía Normativa Venezolana
1. **Fidelidad Textual Absoluta:** Nunca resumir, parafrasear ni suprimir incisos, numerales, literales, parágrafos o disposiciones transitorias/derogatorias/finales.
2. **Limpieza Determinista (`clean_noise` + `strip_repeated_running_headers`):**
   - Remueve encabezados/pies repetidos de Gaceta Oficial (`>=3` repeticiones) y numeración de páginas sin borrar líneas normativas ni encabezados legales.
   - Reconstruye palabras partidas por guion al salto de línea.
3. **Soporte Obligatorio de Numeración `1` a `9.999` (`_parse_article_number`):**
   - Códigos extensos venezolanos (Código Civil 1896/1904/1982 hasta Art. `1.995`, Código de Comercio hasta `1.120`) usan punto de millar (`Art. 1.955.`) y formatos OCR compactos (`Art.32.`).
   - El regex `(\d{1,2}\.\d{3}|\d{1,4})` normaliza siempre `1.955` → `###### Articulo 1955` (prohibido colapsar en `Articulo 1`).
4. **Árbol Jerárquico Completo (Offsets Exactos `start_pos`):**
   - `## LIBRO` → `### TÍTULO` → `#### CAPÍTULO` → `##### SECCIÓN / SUBSECCIÓN` → `###### Articulo N` → `**Parágrafo ...:**`, además de `DISPOSICIONES` y `ANEXOS`.
   - `generate_toc()` debe sanear saltos de línea y caracteres `|` para que la tabla `## INDICE DE ARTICULOS` mantenga sintaxis Markdown válida.

---

## 2. Arquitectura de Chunking Dual para RAG Jurídico de Primer Nivel (`legal_chunker.py`)

| Tipo de Documento | Estrategia de Fragmentación | Regla Anti-Alucinación |
| :--- | :--- | :--- |
| **Leyes, Códigos, Decretos, Reglamentos** (con artículos) | **Chunking Atómico 1:1 por Artículo** (`id: {doc}_art_{N}_{parte}`). Solo divide si `len(body) > max_chars` respetando párrafos y repitiendo el encabezado jerárquico completo. | Jamás mezclar dos artículos distintos en un mismo chunk ni cortar una norma sin su jerarquía (`LIBRO > TÍTULO > CAPÍTULO`). |
| **Expedientes Judiciales, Sentencias TSJ, Escrituras, Actas, Peritajes y Normas ISO/NIST** (sin artículos) | **Chunking Estructural por Secciones** (`_chunk_non_article_document`, `id: {doc}_sec_{N}`, máx. `2400` chars). | Garantiza que el 100% de las piezas probatorias, linderos, hechos y fundamentos de un expediente sean recuperables y citables. |

### Esquema Forense Obligatorio de cada Chunk JSON
Cada unidad JSON debe incluir, además de `content` y `text` contextualizado (`[doc | rama | vigencia | jerarquía | artículo/sección]`):
- **Trazabilidad normativa:** `document_id`, `instrument_type`, `rama_derecho`, `estado_vigencia`, `anio_norma`, `gaceta_oficial`, `fecha_publicacion`, `article`, `article_number`, `page_number`.
- **Cadena de custodia por chunk:** `chunk_sha256` (SHA-256 del texto exacto del chunk), `hash_pdf_sha256`, `hash_md_sha256` y bloque `chain_of_custody` (`source_sha256`, `md_sha256`, `chunk_sha256`, `audit_hmac_sha256`, `standard`).

---

## 3. Verificación Obligatoria Post-Cambio
```powershell
.\docling_env\Scripts\python.exe -m unittest tests.test_unit -v
```
