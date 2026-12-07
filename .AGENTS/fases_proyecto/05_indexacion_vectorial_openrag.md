# Fase 05 — Indexación Híbrida Local e IBM OpenRAG (`v1.0.0`)

## 1. Rol responsable
**R1 (diseño de la estrategia de recuperación) + R2 (implementación de `jullbrain/granite/` y `jullbrain/retrieval/`)**.

## 2. Propósito
Generar representaciones vectoriales semánticas (`768` dimensiones, Auto GPU compatible / CPU) con **IBM Granite Embedding 311M Multilingual R2** ([`jullbrain/granite/embedder.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/embedder.py)) e indexar los chunks atómicos producidos en la Fase 04 dentro del motor híbrido local [`LocalHybridIndexer`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/hybrid_indexer.py) y el adaptador dual **IBM OpenRAG** ([`OpenRAGAdapter`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py)).

## 3. Entradas
- Chunks atómicos por artículo generados por `LegalArticleChunker` en `RAG/normativas_chunks/` o vinculados directamente a un cuaderno en `RAG/notebooks_db/`.

## 4. Salidas
- Índices por cuaderno aislados en `RAG/notebooks_db/{notebook_id}/index_chunks.json` (modo `embedded`) o sincronizados con servidor **IBM OpenRAG** (`Langflow` + `OpenSearch`, modo `external`).
- Recuperación híbrida `hybrid_search(notebook_id, query, query_vector, top_k)` con Fusión Recíproca de Rangos (RRF) y Reranker jurídico que preserva todos los metadatos de origen.

## 5. Dependencias tecnológicas
- Python `3.12–3.14` (Auto GPU compatible / CPU vía `configuracion_hardware.py`).
- `ibm-granite/granite-embedding-311m-multilingual-r2` (`768` dims, bóveda local `RAG/modelos_ia/granite_embeddings/`, `trust_remote_code=False`).
- `LocalHybridIndexer` (BM25 español + Similitud Coseno NumPy + RRF + Reranker) y `OpenRAGAdapter`.

## 6. Reglas obligatorias
1. **Aislamiento de cuadernos y corpus normativo:** cada cuaderno en `RAG/notebooks_db/` mantiene su propio índice e identidad firmada con `SHA-256` (`NotebookManager`); las normas de `RAG/Informacion_docling_rag/` se versionan aparte y se vinculan explícitamente al cuaderno.
2. **Trazabilidad íntegra:** todo resultado recuperado conserva `document_id`, `article`, `article_number`, `page_number` y `gaceta_oficial` para que la Fase 08 (`verify_groundedness`) valide cada cita.
3. **Búsqueda híbrida obligatoria:** la combinación de BM25 léxico (con bonificación por número exacto de artículo) y similitud coseno `768d` + RRF evita perder citas exactas como `"Artículo 309 COPP"`.

## 7. Implementación de referencia en el repositorio

```python
from jullbrain.granite.openrag_adapter import default_openrag_adapter
from jullbrain.retrieval.hybrid_indexer import default_hybrid_indexer

# Indexar chunks atómicos en un cuaderno (calcula embeddings Granite R2 si están en bóveda)
count = default_openrag_adapter.index_notebook_documents(
    notebook_id="causa_penal_001",
    doc_id="COPP_Venezuela",
    chunks=chunks_atomicos,
    compute_embeddings=True,
)

# Recuperación híbrida BM25 + Coseno 768d + RRF + Reranker
resultados = default_hybrid_indexer.hybrid_search(
    notebook_id="causa_penal_001",
    query="artículo 309 audiencia preliminar",
    query_vector=vector_consulta,
    top_k=10,
)
```

## 8. Criterios de aceptación
- [x] Cuadernos aislados con identidad verificada `SHA-256` en `RAG/notebooks_db/`.
- [x] 100% de los resultados devueltos por `hybrid_search()` conservan metadatos de origen y `reranker_score`.
- [x] Consulta por número exacto de artículo recupera el chunk correcto en el top-3 (`tests/test_qa_offline.py` y `tests/test_unit.py`).

## 9. Relación con otras fases
Consume los chunks atómicos de la Fase 04 (`legal_chunker.py`) y alimenta la inferencia determinista de la Fase 07 (`rag_engine.py`) dentro del **OpenRAG Workspace (`/ui`)**.
