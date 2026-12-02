"""
jullbrain/security/forensic_sync.py — Sellado Forense SHA-256 del Corpus RAG/
=============================================================================
Genera y verifica el manifiesto forense SHA-256 de los Markdowns y Chunks JSON
en `RAG/Informacion_docling_rag` y `RAG/normativas_chunks` para sincronización
Local (Windows CPU) <-> Oracle Cloud Infrastructure (OCI Always Free Tier).
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from jullbrain.config import BASE_DIR, CHUNKS_DIR, DATOS_BRUTOS_DIR, INFORMACION_RAG_DIR, MODELS_VAULT_DIR, RAG_DIR
from jullbrain.security.audit_logger import compute_file_sha256
from jullbrain.version import __version__

MANIFEST_FILE = RAG_DIR / "manifiesto_forense_sha256.json"


def obtener_estado_git() -> Dict[str, Any]:
    """Obtiene información sobre el estado del repositorio git local y remoto."""
    info: Dict[str, Any] = {
        "es_repo_git": False,
        "rama_actual": "N/A",
        "commit_hash": "N/A",
        "cambios_locales": False,
        "remote_url": "N/A",
    }
    try:
        res = subprocess.run(["git", "status", "-s"], capture_output=True, text=True, cwd=str(BASE_DIR))
        if res.returncode == 0:
            info["es_repo_git"] = True
            info["cambios_locales"] = bool(res.stdout.strip())
            b_res = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True, cwd=str(BASE_DIR))
            info["rama_actual"] = b_res.stdout.strip() or "main"
            c_res = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=str(BASE_DIR))
            info["commit_hash"] = c_res.stdout.strip()
            r_res = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True, cwd=str(BASE_DIR))
            info["remote_url"] = r_res.stdout.strip()
    except Exception as e:
        info["error"] = str(e)
    return info


def generar_manifiesto(manifest_file: Path = MANIFEST_FILE) -> Dict[str, Any]:
    """Genera el manifiesto forense SHA-256 de todos los `.md` y `.json` procesados en `RAG/`."""
    manifiesto: Dict[str, str] = {}
    for folder in (INFORMACION_RAG_DIR, CHUNKS_DIR):
        if not folder.exists():
            continue
        for archivo in sorted(folder.rglob("*")):
            if archivo.is_file() and archivo.suffix.lower() in (".md", ".json"):
                rel = str(archivo.relative_to(BASE_DIR)).replace("\\", "/")
                manifiesto[rel] = compute_file_sha256(archivo)

    payload = {
        "version": __version__,
        "generado_en": datetime.now(timezone.utc).isoformat(),
        "total_normativas": len(manifiesto),
        "algoritmo": "SHA-256",
        "hashes": manifiesto,
    }
    manifest_file.parent.mkdir(parents=True, exist_ok=True)
    manifest_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def verificar_integridad(manifest_file: Path = MANIFEST_FILE) -> Dict[str, Any]:
    """Verifica la integridad SHA-256 del corpus frente al manifiesto guardado."""
    if not manifest_file.exists():
        return {"valid": False, "status": "MANIFEST_NOT_FOUND", "correctos": 0, "alterados": [], "faltantes": []}

    data = json.loads(manifest_file.read_text(encoding="utf-8"))
    hashes: Dict[str, str] = data.get("hashes", {})
    correctos = 0
    alterados = []
    faltantes = []

    for rel_path, expected_hash in hashes.items():
        target = BASE_DIR / rel_path
        if not target.exists():
            faltantes.append(rel_path)
            continue
        if compute_file_sha256(target) == expected_hash:
            correctos += 1
        else:
            alterados.append(rel_path)

    return {
        "valid": len(alterados) == 0 and len(faltantes) == 0,
        "status": "CHAIN_VERIFIED" if (not alterados and not faltantes) else "CORPUS_MISMATCH",
        "correctos": correctos,
        "alterados": alterados,
        "faltantes": faltantes,
    }


def resumen_nucleo_rag() -> Dict[str, Any]:
    """Retorna conteos del núcleo `RAG/`."""
    pdfs = list(DATOS_BRUTOS_DIR.rglob("*.pdf")) if DATOS_BRUTOS_DIR.exists() else []
    mds = list(INFORMACION_RAG_DIR.rglob("*.md")) if INFORMACION_RAG_DIR.exists() else []
    chunks = list(CHUNKS_DIR.rglob("*.json")) if CHUNKS_DIR.exists() else []
    modelos = [m for m in MODELS_VAULT_DIR.rglob("*") if m.is_file() and m.name != ".gitkeep"] if MODELS_VAULT_DIR.exists() else []
    return {
        "pdfs_brutos": len(pdfs),
        "markdowns_rag": len(mds),
        "chunks_json": len(chunks),
        "artefactos_modelos": len(modelos),
        "manifiesto_existe": MANIFEST_FILE.exists(),
    }
