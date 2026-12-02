---
name: JullBrain-granite-embedder
description: Skill para jullbrain/granite/embedder.py y openrag_adapter.py de JullBrain. Úsalo para depurar embeddings semánticos con IBM Granite Embedding 311M Multilingual R2 (768d CPU), gestionar la bóveda RAG/modelos_ia/granite_embeddings o configurar el Workspace IBM OpenRAG.
---

# 🧬 JullBrain — Embeddings IBM Granite Multilingual R2 & OpenRAG (`jullbrain/granite/`)

Administra [`embedder.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/embedder.py) y [`openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py) en **JullBrain v1.0.0**.

## Especificaciones Técnicas (100% IBM CPU-Only)
| Parámetro | Valor en JullBrain v1.0.0 |
| :--- | :--- |
| **Modelo Oficial** | `ibm-granite/granite-embedding-311m-multilingual-r2` |
| **Dimensión Vectorial** | `768` (`float32`, contexto 32K tokens, español nativo) |
| **Dispositivo** | `cpu` únicamente (`CUDA_VISIBLE_DEVICES=""`) |
| **Bóveda Local** | `RAG/modelos_ia/granite_embeddings` (`trust_remote_code=False`) |
| **Orquestación RAG** | `OpenRAGAdapter` (`embedded` local o `external` OpenRAG Server) |
