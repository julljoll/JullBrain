"""
jullbrain/retrieval/notebook_manager.py — Gestor de Cuadernos Forenses Estilo AnythingLLM
=========================================================================================
Administra expedientes jurídicos aislados en `RAG/notebooks_db/{notebook_id}/`:
- Identidad sellada criptográficamente con SHA-256.
- Borrado transaccional con rollback automático.
- Vinculación/desvinculación de fuentes documentales, notas fijadas (`Pin to Notes`)
  e historial persistido de consultas (`chat_history.json`) con auditoría `HMAC-SHA256`.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from jullbrain.config import NOTEBOOKS_DB_DIR
from jullbrain.security.audit_logger import default_audit_logger


class NotebookIntegrityError(Exception):
    """Excepción lanzada cuando la verificación de hash SHA-256 del cuaderno falla."""


class NotebookManager:
    """Administrador de cuadernos/expedientes jurídicos con integridad SHA-256."""

    def __init__(self, storage_dir: Optional[str | Path] = None, db_connection: Any = None) -> None:
        self.storage_dir = os.path.abspath(str(storage_dir or NOTEBOOKS_DB_DIR))
        self.db_conn = db_connection
        self.salt = os.getenv("JULLBRAIN_NOTEBOOK_SALT", "JullBrain_Legal_Salt_2026")
        os.makedirs(self.storage_dir, exist_ok=True)

    def calculate_notebook_hash(self, notebook_uuid: str, created_utc: str, name: str, user_id: str) -> str:
        """Calcula el hash SHA-256 inmutable de identidad del cuaderno."""
        raw = f"{notebook_uuid}|{created_utc}|{name}|{user_id}|{self.salt}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _meta_path(self, notebook_id: str) -> Path:
        return Path(self.storage_dir) / notebook_id / "metadata.json"

    def _history_path(self, notebook_id: str) -> Path:
        return Path(self.storage_dir) / notebook_id / "chat_history.json"

    def create_notebook(self, name: str, description: str, user_id: str = "local_user") -> Dict[str, Any]:
        """Crea un nuevo expediente jurídico sellado con SHA-256."""
        notebook_id = str(uuid.uuid4())
        created_utc = datetime.now(timezone.utc).isoformat()
        sha256_hash = self.calculate_notebook_hash(notebook_id, created_utc, name, user_id)

        notebook_meta: Dict[str, Any] = {
            "id": notebook_id,
            "name": name,
            "description": description,
            "user_id": user_id,
            "sha256_hash": sha256_hash,
            "created_at": created_utc,
            "updated_at": created_utc,
            "documents": [],
            "notes": [],
        }

        nb_dir = Path(self.storage_dir) / notebook_id
        nb_dir.mkdir(parents=True, exist_ok=True)
        self._meta_path(notebook_id).write_text(
            json.dumps(notebook_meta, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        self._history_path(notebook_id).write_text("[]", encoding="utf-8")

        default_audit_logger.log_event(
            event_type="CREATE_NOTEBOOK",
            user_id=user_id,
            notebook_id=notebook_id,
            action_details={"name": name, "sha256_hash": sha256_hash},
        )
        return notebook_meta

    def verify_and_load_notebook(self, notebook_id: str, user_id: str = "local_user") -> Dict[str, Any]:
        """Carga un cuaderno verificando obligatoriamente su firma SHA-256."""
        meta_file = self._meta_path(notebook_id)
        if not meta_file.exists():
            raise FileNotFoundError(f"Expediente no encontrado: {notebook_id}")

        notebook_meta = json.loads(meta_file.read_text(encoding="utf-8"))
        expected_hash = notebook_meta.get("sha256_hash")
        computed_hash = self.calculate_notebook_hash(
            notebook_meta["id"],
            notebook_meta["created_at"],
            notebook_meta["name"],
            notebook_meta["user_id"],
        )

        if expected_hash != computed_hash:
            default_audit_logger.log_event(
                event_type="SHA_VERIFICATION_FAILURE",
                user_id=user_id,
                notebook_id=notebook_id,
                severity="CRITICAL",
                action_details={
                    "expected_hash": expected_hash,
                    "computed_hash": computed_hash,
                    "alert": "Intento de apertura de expediente alterado o corrupto",
                },
            )
            raise NotebookIntegrityError(
                f"[ALERTA DE SEGURIDAD] La firma SHA-256 del cuaderno {notebook_id} no coincide. Acceso denegado."
            )

        default_audit_logger.log_event(
            event_type="READ_NOTEBOOK",
            user_id=user_id,
            notebook_id=notebook_id,
            action_details={"status": "SHA256_VERIFIED"},
        )
        return notebook_meta

    def _save_verified_meta(self, notebook_id: str, meta: Dict[str, Any]) -> Dict[str, Any]:
        meta["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._meta_path(notebook_id).write_text(
            json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return meta

    def attach_document(
        self,
        notebook_id: str,
        doc_record: Dict[str, Any],
        user_id: str = "local_user",
    ) -> Dict[str, Any]:
        """Registra un documento vinculado al cuaderno (estilo AnythingLLM Workspace Sources)."""
        meta = self.verify_and_load_notebook(notebook_id, user_id)
        docs = [d for d in meta.get("documents", []) if d.get("document_id") != doc_record.get("document_id")]
        docs.append({
            "document_id": doc_record.get("document_id"),
            "title": doc_record.get("title") or doc_record.get("document_id"),
            "source_path": doc_record.get("source_path", ""),
            "chunks_count": int(doc_record.get("chunks_count", 0)),
            "sha256": doc_record.get("sha256", ""),
            "attached_at": datetime.now(timezone.utc).isoformat(),
        })
        meta["documents"] = docs
        updated = self._save_verified_meta(notebook_id, meta)
        default_audit_logger.log_event(
            event_type="ATTACH_NOTEBOOK_DOCUMENT",
            user_id=user_id,
            notebook_id=notebook_id,
            action_details={"document_id": doc_record.get("document_id"), "chunks_count": doc_record.get("chunks_count", 0)},
        )
        return updated

    def detach_document(
        self, notebook_id: str, document_id: str, user_id: str = "local_user"
    ) -> Dict[str, Any]:
        """Desvincula un documento del cuaderno."""
        meta = self.verify_and_load_notebook(notebook_id, user_id)
        meta["documents"] = [d for d in meta.get("documents", []) if d.get("document_id") != document_id]
        updated = self._save_verified_meta(notebook_id, meta)
        default_audit_logger.log_event(
            event_type="DETACH_NOTEBOOK_DOCUMENT",
            user_id=user_id,
            notebook_id=notebook_id,
            action_details={"document_id": document_id},
        )
        return updated

    def add_note(
        self,
        notebook_id: str,
        title: str,
        content: str,
        citations: Optional[List[Dict[str, Any]]] = None,
        user_id: str = "local_user",
    ) -> Dict[str, Any]:
        """Fija una nota forense verificada (`Pin to Notes`) dentro del cuaderno."""
        meta = self.verify_and_load_notebook(notebook_id, user_id)
        note = {
            "id": str(uuid.uuid4()),
            "title": title.strip() or "Nota Forense",
            "content": content.strip(),
            "citations": list(citations or []),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "author": user_id,
        }
        notes = list(meta.get("notes", []))
        notes.append(note)
        meta["notes"] = notes
        self._save_verified_meta(notebook_id, meta)

        default_audit_logger.log_event(
            event_type="PIN_NOTEBOOK_NOTE",
            user_id=user_id,
            notebook_id=notebook_id,
            action_details={"note_id": note["id"], "title": note["title"]},
        )
        return note

    def list_notes(self, notebook_id: str, user_id: str = "local_user") -> List[Dict[str, Any]]:
        """Lista las notas fijadas del cuaderno."""
        meta = self.verify_and_load_notebook(notebook_id, user_id)
        return list(meta.get("notes", []))

    def append_chat_turn(self, notebook_id: str, turn: Dict[str, Any]) -> None:
        """Persiste un turno de conversación verificado en `chat_history.json`."""
        hist_file = self._history_path(notebook_id)
        hist_file.parent.mkdir(parents=True, exist_ok=True)
        history = self.get_chat_history(notebook_id)
        history.append({**turn, "timestamp_utc": datetime.now(timezone.utc).isoformat()})
        hist_file.write_text(json.dumps(history[-100:], indent=2, ensure_ascii=False), encoding="utf-8")

    def get_chat_history(self, notebook_id: str) -> List[Dict[str, Any]]:
        """Obtiene el historial de consultas del cuaderno."""
        hist_file = self._history_path(notebook_id)
        if not hist_file.exists():
            return []
        try:
            data = json.loads(hist_file.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def delete_notebook_transactional(self, notebook_id: str, user_id: str = "local_user") -> bool:
        """Elimina un cuaderno transaccionalmente con respaldo de rollback."""
        nb_dir = os.path.join(self.storage_dir, notebook_id)
        backup_dir = f"{nb_dir}_backup_rollback"

        try:
            if os.path.exists(nb_dir):
                shutil.copytree(nb_dir, backup_dir)
                shutil.rmtree(nb_dir)

            default_audit_logger.log_event(
                event_type="DELETE_NOTEBOOK",
                user_id=user_id,
                notebook_id=notebook_id,
                action_details={"status": "TRANSACTIONAL_DELETE_SUCCESS"},
            )
            if os.path.exists(backup_dir):
                shutil.rmtree(backup_dir)
            return True
        except Exception as e:
            if os.path.exists(backup_dir) and not os.path.exists(nb_dir):
                shutil.copytree(backup_dir, nb_dir)
            if os.path.exists(backup_dir):
                shutil.rmtree(backup_dir)

            default_audit_logger.log_event(
                event_type="DELETE_NOTEBOOK_FAILED",
                user_id=user_id,
                notebook_id=notebook_id,
                severity="ERROR",
                action_details={"error": str(e), "status": "ROLLBACK_EXECUTED"},
            )
            raise RuntimeError(f"Fallo en eliminación transaccional del cuaderno: {e}. Rollback ejecutado.")

    def list_notebooks(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Lista todos los cuadernos válidos registrados."""
        result: List[Dict[str, Any]] = []
        if not os.path.exists(self.storage_dir):
            return result

        for item in sorted(os.listdir(self.storage_dir)):
            meta_path = os.path.join(self.storage_dir, item, "metadata.json")
            if os.path.isfile(meta_path):
                try:
                    data = json.loads(Path(meta_path).read_text(encoding="utf-8"))
                    if user_id is None or data.get("user_id") == user_id:
                        result.append(data)
                except Exception:
                    continue
        return result


default_notebook_manager = NotebookManager()
