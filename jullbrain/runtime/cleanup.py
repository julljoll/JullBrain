"""
jullbrain/runtime/cleanup.py — Mantenimiento y Purgado Seguro del Workspace
===========================================================================
Permite purgar cachés temporales (`__pycache__`, `.conversion_cache`) y artefactos
regenerables sin alterar nunca `RAG/datos_brutos/` ni `RAG/modelos_ia/`.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Dict

from jullbrain.config import (
    BASE_DIR,
    CACHE_DIR,
    CHUNKS_DIR,
    INFORMACION_RAG_DIR,
    LIGHTRAG_DB_DIR,
    NOTEBOOKS_DB_DIR,
)


def purge_pycache(root_dir: Path = BASE_DIR) -> int:
    """Elimina directorios `__pycache__` fuera del entorno virtual `docling_env`."""
    removed = 0
    for path in root_dir.rglob("__pycache__"):
        if path.is_dir() and "docling_env" not in path.parts:
            shutil.rmtree(path, ignore_errors=True)
            removed += 1
    return removed


def purge_conversion_cache(cache_dir: Path = CACHE_DIR, preserve_in_progress: bool = True) -> int:
    """
    Limpia archivos temporales de conversión en `.conversion_cache`.
    Si `preserve_in_progress=True` (por defecto), conserva los checkpoints de archivos iniciados/pausados
    que aún tienen lotes de páginas guardados para reanudación.
    """
    removed = 0
    if not cache_dir.exists():
        return 0
    protected_files = {"manifest.json", "scan_index_cache.json"}
    if preserve_in_progress:
        protected_files.add("resume_journal.json")

    for item in cache_dir.iterdir():
        if item.name in protected_files:
            continue
        if item.is_dir():
            if preserve_in_progress and item.name != "_docx_staging":
                has_chunks = any(item.glob("chunk_*.json")) or any(item.glob("page_*.json"))
                if has_chunks:
                    continue
            shutil.rmtree(item, ignore_errors=True)
            removed += 1
        elif item.is_file():
            item.unlink(missing_ok=True)
            removed += 1
    return removed


def purge_generated_artifacts(
    chunks_dir: Path = CHUNKS_DIR,
    md_dir: Path = INFORMACION_RAG_DIR,
    keep_gitkeep: bool = True,
) -> Dict[str, int]:
    """Limpia los archivos JSON y Markdown generados por el pipeline dentro de `RAG/`."""
    stats = {"chunks_removed": 0, "md_removed": 0}

    if chunks_dir.exists():
        for f in chunks_dir.rglob("*.json"):
            if keep_gitkeep and f.name == ".gitkeep":
                continue
            if f.is_file():
                f.unlink()
                stats["chunks_removed"] += 1

    if md_dir.exists():
        for f in md_dir.rglob("*"):
            if keep_gitkeep and f.name == ".gitkeep":
                continue
            if f.is_file() and f.suffix in (".md", ".json"):
                f.unlink()
                stats["md_removed"] += 1

    return stats


def purge_databases(
    notebooks_dir: Path = NOTEBOOKS_DB_DIR,
    lightrag_dir: Path = LIGHTRAG_DB_DIR,
) -> Dict[str, bool]:
    """Limpia bases locales de cuadernos y LightRAG preservando `.gitkeep`."""
    stats = {"notebooks_cleared": False, "lightrag_cleared": False}
    for key, target_dir in (("notebooks_cleared", notebooks_dir), ("lightrag_cleared", lightrag_dir)):
        if target_dir.exists():
            for entry in target_dir.iterdir():
                if entry.name == ".gitkeep":
                    continue
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)
            stats[key] = True
    return stats
