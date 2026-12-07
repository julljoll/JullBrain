"""
jullbrain/granite/openrag_adapter.py — Adaptador Dual IBM OpenRAG (Embedded + External)
========================================================================================
Implementa la arquitectura oficial IBM OpenRAG (Docling + Búsqueda Híbrida + Orquestación +
IBM Granite) para trabajar con cuadernos aislados estilo AnythingLLM en dos modos:
1. `embedded` (por defecto): LocalHybridIndexer + GraniteEmbedder (CPU) + GraniteLegalRAGEngine.
2. `external`: Conector REST hacia un servidor IBM OpenRAG (Langflow + OpenSearch) opcional.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from jullbrain.config import is_ibm_model_allowed, load_pipeline_config
from jullbrain.granite.embedder import GraniteEmbedder
from jullbrain.granite.rag_engine import ABSTENTION_TEXT, default_granite_rag_engine
from jullbrain.retrieval.hybrid_indexer import LocalHybridIndexer, default_hybrid_indexer
from jullbrain.security.audit_logger import default_audit_logger
from jullbrain.security.guardian_guardrail import default_guardian_guardrail


class OpenRAGAdapter:
    """Puente soberano entre JullBrain Notebooks y el ecosistema IBM OpenRAG."""

    def __init__(
        self,
        indexer: Optional[LocalHybridIndexer] = None,
        ollama_host: Optional[str] = None,
    ) -> None:
        self.indexer = indexer or default_hybrid_indexer
        self.ollama_host = (ollama_host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")
        self._embedder: Optional[GraniteEmbedder] = None

    def _get_embedder_if_cached(self) -> Optional[GraniteEmbedder]:
        if self._embedder is None:
            try:
                emb = GraniteEmbedder()
                if emb.is_local_model_cached():
                    self._embedder = emb
            except Exception:
                return None
        return self._embedder

    def list_ollama_models(self, timeout_s: float = 1.5) -> Dict[str, Any]:
        """Consulta los modelos IBM instalados en el servidor Ollama local sin bloquear en Air-Gapped."""
        try:
            req = urllib.request.Request(f"{self.ollama_host}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            ibm_models = [m for m in models if is_ibm_model_allowed(m)]
            return {"ollama_online": True, "all_models": models, "ibm_models": ibm_models}
        except Exception as exc:
            return {"ollama_online": False, "all_models": [], "ibm_models": [], "detail": str(exc)}

    def get_status(self) -> Dict[str, Any]:
        """Retorna el estado operativo del adaptador IBM OpenRAG y Ollama."""
        cfg = load_pipeline_config()
        openrag_cfg = cfg.get("openrag", {})
        mode = str(openrag_cfg.get("mode", "embedded")).lower()
        api_url = str(openrag_cfg.get("api_url", "http://localhost:3000")).rstrip("/")

        external_reachable = False
        if mode == "external":
            try:
                with urllib.request.urlopen(f"{api_url}/health", timeout=1.5) as resp:
                    external_reachable = resp.status == 200
            except Exception:
                external_reachable = False

        ollama_info = self.list_ollama_models(timeout_s=1.0)
        return {
            "mode": mode,
            "api_url": api_url,
            "langflow_url": openrag_cfg.get("langflow_url", "http://localhost:7860"),
            "opensearch_url": openrag_cfg.get("opensearch_url", "http://localhost:9200"),
            "external_reachable": external_reachable,
            "embedded_ready": True,
            "ollama_online": ollama_info["ollama_online"],
            "ibm_models_installed": ollama_info["ibm_models"],
        }

    def index_notebook_documents(
        self,
        notebook_id: str,
        doc_id: str,
        chunks: List[Dict[str, Any]],
        compute_embeddings: bool = True,
    ) -> int:
        """Indexa chunks atómicos en el cuaderno local (con vectores Granite si están en bóveda)."""
        embeddings: Optional[List[List[float]]] = None
        if compute_embeddings and chunks:
            emb = self._get_embedder_if_cached()
            if emb is not None:
                try:
                    enriched = emb.embed_chunks(chunks, text_field="content")
                    embeddings = [c["embedding"] for c in enriched if isinstance(c.get("embedding"), list)]
                except Exception:
                    embeddings = None

        return self.indexer.add_document_chunks(
            notebook_id=notebook_id,
            doc_id=doc_id,
            chunks=chunks,
            embeddings=embeddings,
        )

    def sync_notebook_to_external(self, notebook_id: str) -> Dict[str, Any]:
        """Sincroniza los chunks del cuaderno hacia un servidor IBM OpenRAG externo si está activo."""
        cfg = load_pipeline_config()
        openrag_cfg = cfg.get("openrag", {})
        mode = str(openrag_cfg.get("mode", "embedded")).lower()
        index_data = self.indexer.load_chunks(notebook_id)
        chunks = index_data.get("chunks", [])

        if mode != "external":
            return {
                "status": "embedded_local_only",
                "notebook_id": notebook_id,
                "chunks_count": len(chunks),
                "message": "OpenRAG opera en modo embebido local (CPU); los chunks ya están indexados en el cuaderno.",
            }

        api_url = str(openrag_cfg.get("api_url", "http://localhost:3000")).rstrip("/")
        payload = json.dumps({"notebook_id": notebook_id, "chunks": chunks}, ensure_ascii=False).encode("utf-8")
        try:
            req = urllib.request.Request(
                f"{api_url}/api/v1/ingest",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                return {
                    "status": "synced",
                    "notebook_id": notebook_id,
                    "chunks_count": len(chunks),
                    "http_status": resp.status,
                }
        except Exception as exc:
            return {
                "status": "external_unreachable_fallback_embedded",
                "notebook_id": notebook_id,
                "chunks_count": len(chunks),
                "error": str(exc),
            }

    def query_notebook(
        self,
        notebook_id: str,
        user_message: str,
        user_id: str = "local_user",
        top_k: int = 10,
        redact_pii: Optional[bool] = None,
        vigencia_filter: Optional[str] = None,
        rama_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Ejecuta una consulta jurídica completa sobre un cuaderno:
        1. Pre-guardrail IBM Granite Guardian (Injection, HAP, PII VE).
        2. Búsqueda híbrida BM25 + Vector 768d (si el modelo local está en bóveda) + RRF + Reranker.
        3. Síntesis determinista IBM Granite 3.3 / Extractiva + Post-guardrail Groundedness + Semáforo.
        4. Auditoría inmutable HMAC-SHA256.
        """
        guardrail = default_guardian_guardrail.evaluate_prompt(user_message, force_redact_pii=redact_pii)
        if not guardrail.get("is_safe", True):
            default_audit_logger.log_event(
                event_type="QUERY_BLOCKED_GUARDIAN",
                user_id=user_id,
                notebook_id=notebook_id,
                severity="WARNING",
                action_details={"reason": guardrail.get("reason"), "risk_category": guardrail.get("risk_category")},
            )
            return {
                "status": "blocked",
                "guardian_safe": False,
                "evidence_found": False,
                "response": f"[ALERTA DE SEGURIDAD - GRANITE GUARDIAN] {guardrail.get('reason')}",
                "citations": [],
                "reason": guardrail.get("reason"),
                "semaforo": {
                    "color": "#FF3B30",
                    "label": "BLOQUEADO_SEGURIDAD",
                    "status": "GUARDIAN_BLOCKED",
                },
                "openrag_mode": load_pipeline_config().get("openrag", {}).get("mode", "embedded"),
            }

        sanitized_query = str(guardrail.get("sanitized_prompt") or user_message)
        query_vector: List[float] = []
        emb = self._get_embedder_if_cached()
        if emb is not None:
            try:
                query_vector = emb.embed_text(sanitized_query)
            except Exception:
                query_vector = []

        retrieved_chunks = self.indexer.hybrid_search(
            notebook_id=notebook_id,
            query=sanitized_query,
            query_vector=query_vector,
            top_k=top_k,
            vigencia_filter=vigencia_filter,
            rama_filter=rama_filter,
        )

        rag_result = default_granite_rag_engine.generate_grounded_answer(
            user_query=sanitized_query,
            retrieved_chunks=retrieved_chunks,
            use_ollama=True,
        )
        audit_info = rag_result["guardian_audit"]
        custody = dict(rag_result.get("chain_of_custody") or {})

        audit_entry = default_audit_logger.log_event(
            event_type="QUERY_RAG",
            user_id=user_id,
            notebook_id=notebook_id,
            document_sha256=custody.get("response_sha256"),
            action_details={
                "query": sanitized_query[:200],
                "query_sha256": custody.get("query_sha256", ""),
                "response_sha256": custody.get("response_sha256", ""),
                "evidence_found": rag_result["evidence_found"],
                "citations_count": len(rag_result["citations"]),
                "guardian_status": audit_info.get("status"),
                "inference_mode": rag_result["inference_mode"],
            },
        )
        custody["audit_event_id"] = audit_entry.get("event_id", "")
        custody["audit_hmac_sha256"] = audit_entry.get("hmac_sha256", "")
        custody["audit_prev_hash"] = audit_entry.get("prev_hash", "")
        custody["timestamp_utc"] = audit_entry.get("timestamp_utc", custody.get("timestamp_utc", ""))

        final_response = rag_result["response"] if rag_result["evidence_found"] else ABSTENTION_TEXT
        if rag_result["evidence_found"] and custody.get("audit_hmac_sha256"):
            final_response = (
                f"{final_response}\n\n"
                "---\n"
                "**🔒 Sello de Cadena de Custodia Inmutable (ISO/IEC 27037 · 27042 · 42001):**\n"
                f"- Evento Forense: `{custody['audit_event_id']}` | UTC: `{custody['timestamp_utc']}`\n"
                f"- Firma `HMAC-SHA256`: `{custody['audit_hmac_sha256']}`\n"
                f"- Hash Consulta / Dictamen (`SHA-256`): `{custody.get('query_sha256', '')[:16]}...` / `{custody.get('response_sha256', '')[:16]}...`"
            )

        return {
            "status": "success",
            "guardian_safe": True,
            "evidence_found": rag_result["evidence_found"],
            "response": final_response,
            "citations": rag_result["citations"],
            "chain_of_custody": custody,
            "pii_detected": guardrail.get("pii_detected", False),
            "pii_types": guardrail.get("pii_types", []),
            "model_used": rag_result["model_used"],
            "inference_mode": rag_result["inference_mode"],
            "semaforo": {
                "color": audit_info.get("semaforo_color", "#FECF06"),
                "label": audit_info.get("semaforo_label", "REVISION_HUMANA"),
                "status": audit_info.get("status", "UNKNOWN"),
                "notes": audit_info.get("audit_notes", ""),
            },
            "openrag_mode": load_pipeline_config().get("openrag", {}).get("mode", "embedded"),
        }


default_openrag_adapter = OpenRAGAdapter()
