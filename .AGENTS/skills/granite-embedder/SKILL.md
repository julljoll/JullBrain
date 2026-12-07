---
name: JullBrain-granite-embedder
description: Skill experto en vectorización jurídica IBM Granite Embedding 311M Multilingual R2 (768d, Auto GPU/CPU), recuperación híbrida BM25 + k-NN RRF (hybrid_indexer.py), grafo de conocimiento LightRAG y bóveda local RAG/modelos_ia/granite_embeddings. Úsalo para depurar embeddings, acelerar búsquedas sobre códigos extensos o configurar OpenRAGAdapter.
---

# 🧬 JullBrain — Embeddings Jurídicos IBM Granite R2 & Recuperación Híbrida

Gobierna [`jullbrain/granite/embedder.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/embedder.py), [`jullbrain/retrieval/hybrid_indexer.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/hybrid_indexer.py), [`jullbrain/granite/lightrag_graph.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/lightrag_graph.py) y [`jullbrain/granite/openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py).

---

## 1. Especificaciones Técnicas de Vectorización Soberana (100% IBM)
| Parámetro | Valor Oficial en JullBrain v1.0.0 |
| :--- | :--- |
| **Modelo Exclusivo** | `ibm-granite/granite-embedding-311m-multilingual-r2` (prohibido `bge-m3` u otros) |
| **Dimensión Vectorial** | `768` (`float32`, contexto 32K tokens, español jurídico nativo) |
| **Dispositivo Adaptativo** | Auto GPU compatible (`cuda`/`mps`) o `cpu` según `configuracion_hardware.py` |
| **Seguridad de Carga** | `trust_remote_code=False`, copia local air-gapped en `RAG/modelos_ia/granite_embeddings/` sellada con `SHA-256` |
| **Orquestación RAG** | `OpenRAGAdapter` (`embedded` local offline o `external` OpenRAG Server con OpenSearch + Langflow) |

---

## 2. Arquitectura de Recuperación Híbrida de Alta Precisión Jurídica
Para evitar que un RAG jurídico devuelva pasajes irrelevantes o confunda artículos parecidos:

1. **Okapi BM25 Cacheado por Cuaderno (`hybrid_indexer.py`):**
   - Indexa `content`, `article`, `chapter`, `document_id`, `rama_derecho` y `estado_vigencia` en memoria (`_bm25_cache`) para respuestas instantáneas incluso en códigos de 2,000 artículos.
   - Reconoce consultas con punto de millar (`"artículo 1.955"`, `"Art. 1955"` → `1955`) aplicando bonificación exacta `+4.0` al chunk correspondiente.
2. **Búsqueda Vectorial k-NN Coseno (`768d`):**
   - Similitud coseno vectorizada en `numpy` sobre los embeddings generados con IBM Granite R2.
3. **Fusión RRF + Reranker Determinista Jurídico:**
   - Combina ranking léxico (precisión exacta en artículos, nombres, fechas y números de expediente) con ranking semántico (conceptos jurídicos equivalentes como prescripción, dolo, cadena de custodia, usucapión).
4. **Grafo Local de Entidades (`lightrag_graph.py`):**
   - Vincula sujetos, bienes, fechas, normas citadas y hechos a través de múltiples documentos de un mismo expediente en `RAG/lightrag_db/`.

---

## 3. Verificación de Salud del Embedder
```powershell
.\docling_env\Scripts\python.exe -c "import json; from jullbrain.granite.embedder import GraniteEmbedder; print(json.dumps(GraniteEmbedder().validate_model_health(), indent=2, ensure_ascii=False))"
```
