"""
jullbrain.retrieval — Recuperación Híbrida Local (BM25 + k-NN 768d RRF) y Cuadernos Forenses SHA-256
"""

from jullbrain.retrieval.hybrid_indexer import LocalHybridIndexer, default_hybrid_indexer
from jullbrain.retrieval.notebook_manager import (
    NotebookIntegrityError,
    NotebookManager,
    default_notebook_manager,
)

__all__ = [
    "NotebookManager",
    "NotebookIntegrityError",
    "default_notebook_manager",
    "LocalHybridIndexer",
    "default_hybrid_indexer",
]
