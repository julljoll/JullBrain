---
name: JullBrain-extractor-metadata-legal
description: Skill para jullbrain/transforms/metadata_extractor.py de JullBrain. Úsalo para extraer o corregir YAML frontmatter de normativas venezolanas, Gaceta Oficial, organismo emisor, fecha de publicación o hash SHA-256 del PDF original.
---

# 🏛️ JullBrain — Extractor de Metadata Legal y Forense (`metadata_extractor.py`)

Gobierna [`jullbrain/transforms/metadata_extractor.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/metadata_extractor.py) en **JullBrain v1.0.0**.

## Reglas de Extracción y Trazabilidad
1. **Hash Criptográfico Obligatorio (`SHA-256`)** del PDF original en `RAG/datos_brutos/`.
2. **Detección de Gaceta Oficial, Fecha, Organismo Emisor y Tipo de Instrumento** sin inventar valores ausentes.
3. **Propagación a Chunks Atómicos (`RAG/normativas_chunks/`)** para indexación en [`hybrid_indexer.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/hybrid_indexer.py) y [`openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py).
