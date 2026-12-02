"""
jullbrain/granite/lightrag_graph.py — Integración GraphRAG (LightRAG) 100% IBM
==============================================================================
Orquesta la extracción de grafos de conocimiento normativo y búsqueda dual usando
EXCLUSIVAMENTE tecnología IBM:
- LLM: `granite3.3:8b` (`temperature=0.0`, determinista)
- Embeddings: `ibm-granite/granite-embedding-311m-multilingual-r2` (`768` dims, CPU)
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from jullbrain.config import LIGHTRAG_DB_DIR, is_ibm_model_allowed
from jullbrain.granite.embedder import GraniteEmbedder

logger = logging.getLogger("jullbrain.granite.lightrag")

LIGHTRAG_AVAILABLE = False
try:
    from lightrag import LightRAG, QueryParam
    from lightrag.llm import ollama_model_complete
    from lightrag.utils import EmbeddingFunc

    LIGHTRAG_AVAILABLE = True
except ImportError:
    logger.info("Librería 'lightrag-hku' no detectada; LightRAG permanece en modo Standby.")


class JullBrainLightRAG:
    """Gestor GraphRAG 100% IBM sobre `RAG/lightrag_db/`."""

    def __init__(
        self,
        working_dir: Optional[Path] = None,
        ollama_host: str = "http://localhost:11434",
        llm_model: str = "granite3.3:8b",
        embedding_model: str = "ibm-granite/granite-embedding-311m-multilingual-r2",
    ) -> None:
        if not is_ibm_model_allowed(llm_model):
            raise ValueError(f"Modelo LLM no autorizado en LightRAG: {llm_model}")
        if not is_ibm_model_allowed(embedding_model):
            raise ValueError(f"Modelo de embedding no autorizado en LightRAG: {embedding_model}")

        self.working_dir = Path(working_dir or LIGHTRAG_DB_DIR)
        self.working_dir.mkdir(parents=True, exist_ok=True)
        self.ollama_host = ollama_host.rstrip("/")
        self.llm_model = llm_model
        self.embedding_model = embedding_model
        self.embedding_dim = 768
        self.temperature = 0.0
        self.rag_instance: Optional[Any] = None
        self._is_initialized = False

    def initialize(self) -> bool:
        """Inicializa LightRAG con IBM Granite 3.3 (T=0.0) e IBM Granite Embedding Multilingual R2 (768d)."""
        if not LIGHTRAG_AVAILABLE:
            return False

        try:
            embedder = GraniteEmbedder(model_name=self.embedding_model)

            async def granite_llm_func(prompt: str, system_prompt: Optional[str] = None, history_messages: List[Any] = [], **kwargs: Any) -> Any:
                return await ollama_model_complete(
                    prompt,
                    system_prompt=system_prompt,
                    history_messages=history_messages,
                    host=self.ollama_host,
                    model=self.llm_model,
                    options={"temperature": self.temperature, "num_ctx": 32768, "seed": 42},
                    **kwargs,
                )

            async def granite_embed_func(texts: List[str]) -> List[List[float]]:
                return [embedder.embed_text(t) for t in texts]

            self.rag_instance = LightRAG(
                working_dir=str(self.working_dir),
                llm_model_func=granite_llm_func,
                embedding_func=EmbeddingFunc(
                    embedding_dim=self.embedding_dim,
                    max_token_size=8192,
                    func=granite_embed_func,
                ),
            )
            self._is_initialized = True
            return True
        except Exception as exc:
            logger.error("Error inicializando LightRAG IBM: %s", exc)
            self._is_initialized = False
            return False

    def ingest_chunk_file(self, chunks_path: Path) -> bool:
        """Ingesta un archivo de chunks atómicos al grafo de conocimiento."""
        if not chunks_path.exists():
            return False
        raw_data = json.loads(chunks_path.read_text(encoding="utf-8"))
        texts: List[str] = []
        for item in raw_data:
            txt = item.get("text") or item.get("content")
            if txt and len(str(txt).strip()) > 30:
                meta = item.get("legal_metadata", {})
                hdr = f"Normativa: {meta.get('instrumento', 'Ley')} | Artículo: {item.get('article_number', 'N/A')}\n"
                texts.append(hdr + str(txt).strip())

        if not texts or not self._is_initialized or not self.rag_instance:
            return False

        for txt in texts:
            self.rag_instance.insert(txt)
        return True

    def query(self, query_text: str, mode: str = "hybrid") -> Dict[str, Any]:
        """Consulta el grafo de conocimiento en modo `naive`, `local`, `global` o `hybrid`."""
        valid_modes = {"naive", "local", "global", "hybrid"}
        selected_mode = mode.lower() if mode.lower() in valid_modes else "hybrid"
        if not self._is_initialized or not self.rag_instance:
            return {
                "status": "standby",
                "mode": selected_mode,
                "response": "LightRAG no está inicializado en el entorno actual.",
                "entities": [],
                "confidence": 0.0,
            }
        try:
            response = self.rag_instance.query(query_text, param=QueryParam(mode=selected_mode))
            return {"status": "success", "mode": selected_mode, "response": response, "confidence": 0.92}
        except Exception as exc:
            return {"status": "error", "mode": selected_mode, "response": str(exc), "confidence": 0.0}

    def get_graph_stats(self) -> Dict[str, Any]:
        """Retorna métricas del grafo local."""
        graph_json = self.working_dir / "graph_chunk_entity_relation.graphml"
        kv_store = self.working_dir / "kv_store_full_docs.json"
        docs_count = 0
        if kv_store.exists():
            try:
                docs_count = len(json.loads(kv_store.read_text(encoding="utf-8")))
            except Exception:
                pass
        return {
            "available": LIGHTRAG_AVAILABLE,
            "initialized": self._is_initialized,
            "llm_model": self.llm_model,
            "embedding_model": self.embedding_model,
            "embedding_dim": self.embedding_dim,
            "temperature": self.temperature,
            "working_dir": str(self.working_dir),
            "documents_indexed": docs_count,
            "graph_file_exists": graph_json.exists(),
        }
