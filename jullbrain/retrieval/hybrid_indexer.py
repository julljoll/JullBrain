"""
jullbrain/retrieval/hybrid_indexer.py — Indexador Híbrido Local Puro (BM25 + k-NN 768d + RRF)
===========================================================================================
Motor 100% offline/Air-Gapped de recuperación jurídica sin dependencias de servidores externos:
- Búsqueda léxica Okapi BM25 optimizada para español y coincidencia exacta de artículos.
- Búsqueda vectorial por similitud coseno (768 dims IBM Granite Embedding Multilingual R2).
- Fusión Recíproca de Rangos (RRF) + Reranker jurídico determinista.
"""

from __future__ import annotations

import json
import logging
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import numpy as np

    NUMPY_AVAILABLE = True
except Exception:
    NUMPY_AVAILABLE = False

from jullbrain.config import NOTEBOOKS_DB_DIR

logger = logging.getLogger("jullbrain.hybrid_indexer")


def _tokenize(text: str) -> List[str]:
    """Tokenizador ligero para búsqueda léxica en español jurídico (preserva números 1-9)."""
    if not text:
        return []
    clean = re.sub(r"[^\w\sáéíóúÁÉÍÓÚñÑ]", " ", text.lower())
    return [t for t in clean.split() if len(t) > 1 or t.isdigit()]


class LocalHybridIndexer:
    """
    Motor Híbrido Local Nativo 100% Offline (BM25 + Vector Coseno + RRF + Reranker).
    Persistencia JSON por cuaderno en `RAG/notebooks_db/{notebook_id}/index_chunks.json`.
    """

    def __init__(self, storage_dir: Optional[str | Path] = None) -> None:
        self.storage_dir = Path(storage_dir or NOTEBOOKS_DB_DIR)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._bm25_cache: Dict[str, Dict[str, Any]] = {}

    def _get_index_file(self, notebook_id: str) -> Path:
        nb_dir = self.storage_dir / notebook_id
        nb_dir.mkdir(parents=True, exist_ok=True)
        return nb_dir / "index_chunks.json"

    def save_chunks(
        self, notebook_id: str, chunks: List[Dict[str, Any]], embeddings: List[List[float]]
    ) -> bool:
        """Guarda chunks y vectores en disco y caché para un cuaderno."""
        data = {
            "notebook_id": notebook_id,
            "chunks": chunks,
            "embeddings": embeddings,
        }
        self._cache[notebook_id] = data
        self._bm25_cache.pop(notebook_id, None)
        try:
            filepath = self._get_index_file(notebook_id)
            filepath.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            return True
        except Exception as e:
            logger.error("[LocalIndexer] Error al persistir chunks: %s", e)
            return False

    def load_chunks(self, notebook_id: str) -> Dict[str, Any]:
        """Carga chunks y vectores desde caché o disco."""
        if notebook_id in self._cache:
            return self._cache[notebook_id]

        filepath = self._get_index_file(notebook_id)
        if filepath.exists():
            try:
                data = json.loads(filepath.read_text(encoding="utf-8"))
                self._cache[notebook_id] = data
                self._bm25_cache.pop(notebook_id, None)
                return data
            except Exception as e:
                logger.error("[LocalIndexer] Error al leer índice local: %s", e)

        return {"notebook_id": notebook_id, "chunks": [], "embeddings": []}

    def add_document_chunks(
        self,
        notebook_id: str,
        doc_id: str,
        chunks: List[Dict[str, Any]],
        embeddings: Optional[List[List[float]]] = None,
    ) -> int:
        """Agrega o reemplaza los chunks de `doc_id` dentro del índice del cuaderno."""
        current = self.load_chunks(notebook_id)
        existing_chunks = current.get("chunks", [])
        existing_embs = current.get("embeddings", [])

        kept_chunks: List[Dict[str, Any]] = []
        kept_embs: List[List[float]] = []
        for idx, chunk in enumerate(existing_chunks):
            if chunk.get("document_id") != doc_id:
                kept_chunks.append(chunk)
                if idx < len(existing_embs):
                    kept_embs.append(existing_embs[idx])

        normalized_chunks: List[Dict[str, Any]] = []
        for idx, c in enumerate(chunks):
            item = dict(c)
            item.setdefault("document_id", doc_id)
            item.setdefault("id", f"{doc_id}_{idx}")
            normalized_chunks.append(item)

        new_embs = list(embeddings) if embeddings is not None else []
        if not new_embs:
            new_embs = [c["embedding"] for c in normalized_chunks if isinstance(c.get("embedding"), list)]

        all_chunks = kept_chunks + normalized_chunks
        all_embs = (kept_embs + new_embs) if (len(kept_embs) == len(kept_chunks) and len(new_embs) == len(normalized_chunks)) else []

        self.save_chunks(notebook_id, all_chunks, all_embs)
        return len(normalized_chunks)

    def remove_document_chunks(self, notebook_id: str, doc_id: str) -> int:
        """Elimina todos los chunks pertenecientes a `doc_id` en el cuaderno."""
        current = self.load_chunks(notebook_id)
        existing_chunks = current.get("chunks", [])
        existing_embs = current.get("embeddings", [])

        kept_chunks: List[Dict[str, Any]] = []
        kept_embs: List[List[float]] = []
        removed = 0
        for idx, chunk in enumerate(existing_chunks):
            if chunk.get("document_id") == doc_id:
                removed += 1
                continue
            kept_chunks.append(chunk)
            if idx < len(existing_embs):
                kept_embs.append(existing_embs[idx])

        self.save_chunks(notebook_id, kept_chunks, kept_embs)
        return removed

    def list_indexed_documents(self, notebook_id: str) -> List[Dict[str, Any]]:
        """Resume los documentos indexados actualmente en un cuaderno."""
        current = self.load_chunks(notebook_id)
        counts: Dict[str, int] = {}
        for chunk in current.get("chunks", []):
            did = str(chunk.get("document_id", "desconocido"))
            counts[did] = counts.get(did, 0) + 1
        return [{"document_id": k, "chunks_count": v} for k, v in sorted(counts.items())]

    def bm25_search(self, notebook_id: str, query: str, top_k: int = 20) -> List[Dict[str, Any]]:
        """Búsqueda léxica Okapi BM25 con bonificación por coincidencia exacta de artículo."""
        index_data = self.load_chunks(notebook_id)
        chunks = index_data.get("chunks", [])
        if not chunks:
            return []

        query_tokens = _tokenize(query)
        if not query_tokens:
            return []

        cached_bm25 = self._bm25_cache.get(notebook_id)
        if cached_bm25 is None or cached_bm25.get("count") != len(chunks):
            doc_tf_list: List[Dict[str, int]] = []
            doc_lens: List[int] = []
            df: Dict[str, int] = {}
            for c in chunks:
                text = (
                    f"{c.get('content', '')} {c.get('article', '')} {c.get('chapter', '')} "
                    f"{c.get('document_id', '')} {c.get('rama_derecho', '')} "
                    f"{c.get('estado_vigencia', '')} {c.get('anio_norma', '')}"
                )
                tokens = _tokenize(text)
                doc_lens.append(len(tokens))
                tc: Dict[str, int] = {}
                for t in tokens:
                    tc[t] = tc.get(t, 0) + 1
                doc_tf_list.append(tc)
                for t in tc:
                    df[t] = df.get(t, 0) + 1
            n_docs = len(chunks)
            avgdl = sum(doc_lens) / max(1, n_docs)
            cached_bm25 = {
                "count": n_docs,
                "doc_tf_list": doc_tf_list,
                "doc_lens": doc_lens,
                "df": df,
                "avgdl": avgdl,
            }
            self._bm25_cache[notebook_id] = cached_bm25

        doc_tf_list = cached_bm25["doc_tf_list"]
        doc_lens = cached_bm25["doc_lens"]
        df = cached_bm25["df"]
        n_docs = cached_bm25["count"]
        avgdl = cached_bm25["avgdl"]
        k1 = 1.5
        b = 0.75

        art_query_nums = {
            m.replace(".", "")
            for m in re.findall(r"\bart(?:[ií]culo|\.)\s*(\d{1,2}\.\d{3}|\d{1,4})\b", query, re.IGNORECASE)
        }
        scores: List[Dict[str, Any]] = []

        for idx, (chunk, token_counts, doc_len) in enumerate(zip(chunks, doc_tf_list, doc_lens)):
            score = 0.0

            for qt in query_tokens:
                if qt in df:
                    n_q = df[qt]
                    idf = math.log((n_docs - n_q + 0.5) / (n_q + 0.5) + 1.0)
                    tf = token_counts.get(qt, 0)
                    denom = tf + k1 * (1 - b + b * (doc_len / avgdl))
                    score += idf * (tf * (k1 + 1)) / max(1e-6, denom)

            art_text = str(chunk.get("article", "")).lower()
            if any(qt in art_text for qt in query_tokens):
                score += 2.0
            if art_query_nums and str(chunk.get("article_number", "")) in art_query_nums:
                score += 4.0

            if score > 0:
                item = chunk.copy()
                item["score"] = round(score, 4)
                item["chunk_id"] = chunk.get("id", str(idx))
                scores.append(item)

        scores.sort(key=lambda x: x["score"], reverse=True)
        return scores[:top_k]

    def vector_search(
        self, notebook_id: str, query_vector: List[float], top_k: int = 20
    ) -> List[Dict[str, Any]]:
        """Búsqueda vectorial por similitud coseno."""
        if not query_vector:
            return []

        index_data = self.load_chunks(notebook_id)
        chunks = index_data.get("chunks", [])
        embeddings = index_data.get("embeddings", [])
        if not chunks or not embeddings or len(chunks) != len(embeddings):
            return []

        try:
            if NUMPY_AVAILABLE:
                q_vec = np.array(query_vector, dtype=np.float32)
                q_norm = np.linalg.norm(q_vec)
                if q_norm == 0:
                    return []
                q_vec = q_vec / q_norm

                emb_mat = np.array(embeddings, dtype=np.float32)
                norms = np.linalg.norm(emb_mat, axis=1, keepdims=True)
                norms[norms == 0] = 1e-10
                emb_norm = emb_mat / norms
                similarities = [float(x) for x in np.dot(emb_norm, q_vec)]
            else:
                q_norm = math.sqrt(sum(float(x) * float(x) for x in query_vector))
                if q_norm == 0:
                    return []
                similarities = []
                for emb in embeddings:
                    e_norm = math.sqrt(sum(float(x) * float(x) for x in emb)) or 1e-10
                    dot = sum(float(a) * float(b) for a, b in zip(emb, query_vector))
                    similarities.append(dot / (e_norm * q_norm))

            indexed_sims = sorted(
                enumerate(similarities),
                key=lambda pair: (round(pair[1], 6), pair[0]),
                reverse=True,
            )[:top_k]

            results: List[Dict[str, Any]] = []
            for i, sim in indexed_sims:
                if sim > 0.05:
                    item = chunks[i].copy()
                    item["score"] = round(sim, 4)
                    item["chunk_id"] = item.get("id", str(i))
                    results.append(item)
            return results
        except Exception as e:
            logger.error("[LocalIndexer] Error en vector_search: %s", e)
            return []

    def reciprocal_rank_fusion(
        self, bm25_results: List[Dict[str, Any]], vector_results: List[Dict[str, Any]], k: int = 60
    ) -> List[Dict[str, Any]]:
        """Aplica Fusión Recíproca de Rangos (RRF) para combinar BM25 y similitud vectorial."""
        scores: Dict[str, float] = {}
        doc_map: Dict[str, Dict[str, Any]] = {}

        for rank, doc in enumerate(bm25_results):
            doc_id = str(doc.get("chunk_id", rank))
            doc_map[doc_id] = doc
            scores[doc_id] = scores.get(doc_id, 0.0) + (1.0 / (k + rank + 1))

        for rank, doc in enumerate(vector_results):
            doc_id = str(doc.get("chunk_id", rank))
            doc_map[doc_id] = doc
            scores[doc_id] = scores.get(doc_id, 0.0) + (1.0 / (k + rank + 1))

        sorted_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
        merged: List[Dict[str, Any]] = []
        for doc_id in sorted_ids:
            item = doc_map[doc_id].copy()
            item["rrf_score"] = round(scores[doc_id], 5)
            merged.append(item)
        return merged

    def rerank_results(
        self, query: str, candidate_docs: List[Dict[str, Any]], top_k: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Aplica reranking léxico-jurídico determinista:
        - Bonificación fuerte por coincidencia exacta de número de artículo (`1`–`9.999`).
        - Prioridad normativa `VIGENTE` / `EXPEDIENTE_CASO` frente a `HISTORICO`, salvo consulta histórica explícita.
        """
        query_lower = query.lower()
        query_terms = {t for t in _tokenize(query) if t not in ("articulo", "artículo", "art")}
        art_query_nums = {
            m.replace(".", "")
            for m in re.findall(r"\bart(?:[ií]culo|\.)\s*(?:n[°º\.]\s*)?(\d{1,2}\.\d{3}|\d{1,4})\b", query, re.IGNORECASE)
        }
        year_mentions = set(re.findall(r"\b(18\d{2}|19\d{2}|20\d{2})\b", query))
        asks_historical = bool(re.search(r"\b(hist[oó]ric|derogad|antigu)\w*", query_lower)) or any(
            int(y) < 1950 for y in year_mentions if y.isdigit()
        )

        for doc in candidate_docs:
            content = str(doc.get("content", "")).lower()
            article = str(doc.get("article", "")).lower()
            overlap = sum(1 for term in query_terms if term in content)

            exact_art_bonus = 0.0
            doc_art_num = str(doc.get("article_number", "")).replace(".", "")
            if art_query_nums and doc_art_num in art_query_nums:
                exact_art_bonus = 5.0
            elif any(term in article for term in query_terms):
                exact_art_bonus = 1.2

            vigencia = str(doc.get("estado_vigencia", "VIGENTE")).upper()
            anio = str(doc.get("anio_norma", "")).strip()
            vigencia_bonus = 0.0
            if anio and anio in year_mentions:
                vigencia_bonus += 2.5
            if not asks_historical:
                if vigencia in ("VIGENTE", "EXPEDIENTE_CASO"):
                    vigencia_bonus += 0.35
            elif vigencia == "HISTORICO":
                vigencia_bonus += 0.5

            base_score = float(doc.get("rrf_score", doc.get("score", 0.5)))
            doc["reranker_score"] = round(base_score + (overlap * 0.1) + exact_art_bonus + vigencia_bonus, 4)

        candidate_docs.sort(key=lambda x: x["reranker_score"], reverse=True)
        return candidate_docs[:top_k]

    @staticmethod
    def _matches_filters(
        chunk: Dict[str, Any],
        vigencia_filter: Optional[str] = None,
        rama_filter: Optional[str] = None,
    ) -> bool:
        if vigencia_filter:
            vf = vigencia_filter.strip().upper()
            doc_v = str(chunk.get("estado_vigencia", "VIGENTE")).upper()
            if vf == "VIGENTE_O_CASO" and doc_v not in ("VIGENTE", "EXPEDIENTE_CASO"):
                return False
            elif vf in ("VIGENTE", "HISTORICO", "EXPEDIENTE_CASO") and doc_v != vf:
                return False
        if rama_filter:
            rf = rama_filter.strip().lower()
            if rf and rf != "todas" and str(chunk.get("rama_derecho", "general")).lower() != rf:
                return False
        return True

    def hybrid_search(
        self,
        notebook_id: str,
        query: str,
        query_vector: Optional[List[float]] = None,
        top_k: int = 20,
        k: int = 60,
        vigencia_filter: Optional[str] = None,
        rama_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Ejecuta búsqueda híbrida local completa: BM25 + Vector + RRF + Filtro Vigencia/Rama + Reranker."""
        pool_k = max(top_k * 2, 30) if (vigencia_filter or rama_filter) else top_k
        bm25_hits = self.bm25_search(notebook_id, query, top_k=pool_k)
        vector_hits = self.vector_search(notebook_id, query_vector, top_k=pool_k) if query_vector else []
        fused = self.reciprocal_rank_fusion(bm25_hits, vector_hits, k=k)
        if vigencia_filter or rama_filter:
            fused = [c for c in fused if self._matches_filters(c, vigencia_filter, rama_filter)]
        return self.rerank_results(query, fused, top_k=top_k)


default_hybrid_indexer = LocalHybridIndexer()
