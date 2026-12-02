"""
jullbrain.granite — Modelos Fundacionales IBM Granite, Embeddings Multilingual R2 (768d) y Adaptador IBM OpenRAG
"""

from jullbrain.granite.embedder import GraniteEmbedder, load_embedding_config
from jullbrain.granite.lightrag_graph import JullBrainLightRAG
from jullbrain.granite.openrag_adapter import OpenRAGAdapter, default_openrag_adapter
from jullbrain.granite.rag_engine import ABSTENTION_TEXT, GraniteLegalRAGEngine, default_granite_rag_engine

__all__ = [
    "GraniteEmbedder",
    "load_embedding_config",
    "GraniteLegalRAGEngine",
    "default_granite_rag_engine",
    "ABSTENTION_TEXT",
    "OpenRAGAdapter",
    "default_openrag_adapter",
    "JullBrainLightRAG",
]
