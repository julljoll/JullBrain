"""
jullbrain/granite/embedder.py — Embeddings IBM Granite Multilingual R2 (768 dims, Auto GPU / CPU)
=================================================================================================
Motor de embeddings semánticos en español jurídico con `ibm-granite/granite-embedding-311m-multilingual-r2`
(768 dimensiones, 32K tokens de contexto, `trust_remote_code=False`), acelerado automáticamente
en GPU compatible si existe (o CPU como fallback), almacenado en `RAG/modelos_ia/granite_embeddings/`.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from jullbrain.config import (
    GRANITE_EMB_DIR,
    HF_CACHE_DIR,
    is_ibm_model_allowed,
    load_pipeline_config,
)
from jullbrain.runtime.cpu_profiler import configurar_entorno_cpu_docling
from jullbrain.security.audit_logger import default_audit_logger

HOST_INFO = configurar_entorno_cpu_docling()

logger = logging.getLogger("jullbrain.granite.embedder")

_DEFAULT_MODEL = "ibm-granite/granite-embedding-311m-multilingual-r2"
_DEFAULT_BACKEND = "sentence-transformers"
_DEFAULT_BATCH = 32
_DEFAULT_DEVICE = str(HOST_INFO.get("embedding_device", "cpu"))


def load_embedding_config() -> Dict[str, Any]:
    """Lee `pipeline_config.json` y devuelve los parámetros de embedding."""
    return load_pipeline_config()


class GraniteEmbedder:
    """
    Motor de embeddings semánticos usando IBM Granite Embedding 311M Multilingual R2 (Auto GPU / CPU)
    con almacenamiento local aislado en `RAG/modelos_ia/granite_embeddings/`.
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        backend: Optional[str] = None,
        batch_size: Optional[int] = None,
        ollama_url: str = "http://localhost:11434",
    ) -> None:
        cfg = load_embedding_config()
        resolved_model = str(model_name or cfg.get("embedding_model") or _DEFAULT_MODEL)
        if not is_ibm_model_allowed(resolved_model):
            raise ValueError(f"Modelo de embedding no autorizado (solo IBM Granite): {resolved_model}")

        self.model_name = resolved_model
        self.backend = str(backend or cfg.get("embedding_backend", _DEFAULT_BACKEND))
        self.device = str(HOST_INFO.get("embedding_device", _DEFAULT_DEVICE))
        self.batch_size = int(batch_size or cfg.get("embedding_batch_size", _DEFAULT_BATCH))
        self.ollama_url = ollama_url.rstrip("/")
        self.cache_dir = str(GRANITE_EMB_DIR)

        GRANITE_EMB_DIR.mkdir(parents=True, exist_ok=True)
        HF_CACHE_DIR.mkdir(parents=True, exist_ok=True)

        self._model: Any = None
        self._load_time_s: float = 0.0
        self._vector_dim: int = 768

    def local_model_dir(self) -> Path:
        """Ruta local dentro de `RAG/modelos_ia/granite_embeddings/`."""
        return GRANITE_EMB_DIR / self.model_name.replace("/", "--")

    def is_local_model_cached(self) -> bool:
        """Indica si los pesos locales ya están guardados en la bóveda para modo Air-Gapped."""
        subdir = self.local_model_dir()
        return subdir.exists() and any(subdir.iterdir())

    def _ensure_model(self) -> None:
        if self._model is not None:
            return
        if self.backend == "sentence-transformers":
            self._load_st_model()
        elif self.backend == "ollama":
            self._check_ollama_connection()
        else:
            raise ValueError(f"Backend desconocido: '{self.backend}'. Valores válidos: 'sentence-transformers', 'ollama'.")

    def _load_st_model(self) -> None:
        from sentence_transformers import SentenceTransformer

        t0 = time.perf_counter()
        local_model_subdir = self.local_model_dir()
        target_source = str(local_model_subdir) if self.is_local_model_cached() else self.model_name

        self._model = SentenceTransformer(
            target_source,
            device=self.device,
            cache_folder=self.cache_dir,
            trust_remote_code=False,
        )

        if not self.is_local_model_cached():
            try:
                local_model_subdir.mkdir(parents=True, exist_ok=True)
                self._model.save(str(local_model_subdir))
                default_audit_logger.seal_and_verify_model_vault(update_seal=True)
            except Exception as exc:
                logger.warning("No se pudo guardar copia local en %s: %s", local_model_subdir, exc)

        self._load_time_s = time.perf_counter() - t0
        sample_vec = self._model.encode("test", convert_to_numpy=True)
        self._vector_dim = int(sample_vec.shape[0])

    def _check_ollama_connection(self) -> None:
        check_url = f"{self.ollama_url}/api/tags"
        try:
            with urllib.request.urlopen(check_url, timeout=3) as resp:
                _ = json.loads(resp.read())
            self._model = "ollama"
            sample = self._ollama_embed("test")
            self._vector_dim = len(sample)
        except (urllib.error.URLError, OSError) as exc:
            raise ConnectionError(f"No se puede conectar a Ollama en {self.ollama_url}: {exc}") from exc

    def embed_text(self, text: str) -> List[float]:
        """Genera el vector de embedding para un texto en CPU."""
        self._ensure_model()
        if self.backend == "sentence-transformers":
            vec = self._model.encode(text, convert_to_numpy=True)
            return vec.tolist()
        return self._ollama_embed(text)

    def _ollama_embed(self, text: str) -> List[float]:
        payload = json.dumps({"model": self.model_name, "prompt": text}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.ollama_url}/api/embeddings",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
        return result["embedding"]

    def embed_chunks(
        self,
        chunks: List[Dict[str, Any]],
        text_field: str = "content",
        progress_callback: Any | None = None,
    ) -> List[Dict[str, Any]]:
        """Añade el campo `embedding` preservando íntegramente los datos originales del chunk."""
        self._ensure_model()
        total = len(chunks)
        embedded: List[Dict[str, Any]] = []

        for batch_start in range(0, total, self.batch_size):
            batch_slice = chunks[batch_start : batch_start + self.batch_size]
            texts = [str(c.get(text_field) or c.get("text") or "") for c in batch_slice]

            if self.backend == "sentence-transformers":
                vecs = self._model.encode(
                    texts,
                    convert_to_numpy=True,
                    batch_size=self.batch_size,
                    show_progress_bar=False,
                )
                for chunk, vec in zip(batch_slice, vecs):
                    new_chunk = dict(chunk)
                    new_chunk["embedding"] = vec.tolist()
                    new_chunk["embedding_model"] = self.model_name
                    new_chunk["embedding_dim"] = int(vec.shape[0])
                    embedded.append(new_chunk)
            else:
                for chunk, txt in zip(batch_slice, texts):
                    vec = self._ollama_embed(txt)
                    new_chunk = dict(chunk)
                    new_chunk["embedding"] = vec
                    new_chunk["embedding_model"] = self.model_name
                    new_chunk["embedding_dim"] = len(vec)
                    embedded.append(new_chunk)

            if progress_callback:
                progress_callback(min(batch_start + self.batch_size, total), total)

        return embedded

    def validate_model_health(self) -> Dict[str, Any]:
        """Verifica operatividad del modelo IBM Granite Embedding en la bóveda local."""
        try:
            self._ensure_model()
            sample_vec = self.embed_text("Artículo 1. El presente Código regula...")
            vault_status = default_audit_logger.seal_and_verify_model_vault()
            return {
                "status": "ok",
                "model": self.model_name,
                "backend": self.backend,
                "device": self.device,
                "local_vault": self.cache_dir,
                "vault_integrity": vault_status.get("status", "UNKNOWN"),
                "dim": self._vector_dim or len(sample_vec),
                "load_time_s": round(self._load_time_s, 3),
                "sample_preview": [round(v, 6) for v in sample_vec[:5]],
            }
        except Exception as exc:
            return {
                "status": "error",
                "model": self.model_name,
                "backend": self.backend,
                "device": self.device,
                "local_vault": self.cache_dir,
                "error": str(exc),
            }

    def embed_chunks_file(
        self,
        input_path: str | Path,
        output_path: Optional[str | Path] = None,
        text_field: str = "content",
        progress_callback: Any | None = None,
    ) -> Path:
        """Carga un JSON de chunks, genera embeddings IBM Granite y guarda el resultado."""
        in_p = Path(input_path)
        if not in_p.exists():
            raise FileNotFoundError(f"Archivo de chunks no encontrado: {in_p}")

        raw = json.loads(in_p.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and "chunks" in raw:
            raw_chunks = raw["chunks"]
            wrapper = {k: v for k, v in raw.items() if k != "chunks"}
        else:
            raw_chunks = raw
            wrapper = None

        embedded = self.embed_chunks(raw_chunks, text_field=text_field, progress_callback=progress_callback)
        out_p = Path(output_path) if output_path else in_p.parent / f"{in_p.stem.replace('_embedded', '')}_embedded.json"
        out_data = {**wrapper, "chunks": embedded} if wrapper is not None else embedded
        out_p.write_text(json.dumps(out_data, ensure_ascii=False, indent=2), encoding="utf-8")
        return out_p
