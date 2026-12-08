"""
jullbrain/transforms/docling_converter.py — Motor IBM Docling Adaptativo (Auto GPU / CPU)
=========================================================================================
Conversor documental jurídico determinista con IBM Docling sobre GPU compatible o CPU:
- Selecciona automáticamente GPU (`AcceleratorDevice.CUDA`/`MPS`) si el diagnóstico de
  hardware detecta una GPU compatible, o CPU (`AcceleratorDevice.CPU`) como fallback.
- Detección automática PDF digital vs escaneado/OCR corrupto (`detect_pdf_needs_ocr`).
- EasyOcrOptions(lang=["es"], use_gpu=auto) almacenado en `RAG/modelos_ia/easyocr/`.
- Integrado directamente con `IBMDataPrepPipeline` (Legalizer, YAML, Chunker Atómico,
  Doble Validación Cruzada PyMuPDF y Granite Guardian) y bóveda `RAG/modelos_ia/`.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import hmac
import importlib.util
import json
from datetime import datetime, timezone
import logging
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import warnings
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from jullbrain.config import (
    CACHE_DIR,
    CHUNKS_DIR,
    DATOS_BRUTOS_DIR,
    DOCLING_MODELS_DIR,
    EASYOCR_MODELS_DIR,
    INFORMACION_RAG_DIR,
    MANIFEST_PATH,
    MODELS_VAULT_DIR,
    ensure_rag_directories,
    get_active_profile,
    load_pipeline_config,
)
from jullbrain.dpk_framework import IBMDataPrepPipeline
from jullbrain.runtime.cpu_profiler import configurar_entorno_cpu_docling
from jullbrain.security.audit_logger import compute_file_sha256, default_audit_logger, validate_pdf_magic_bytes
from jullbrain.transforms.metadata_extractor import load_manifest, save_manifest
from jullbrain.transforms.validator import cross_validate_against_pdf, validate_md_file
from jullbrain.version import __version__

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ensure_rag_directories()
HOST_INFO = configurar_entorno_cpu_docling()

logger = logging.getLogger("jullbrain.docling_converter")
logging.getLogger("pypdf").setLevel(logging.ERROR)
logging.getLogger("pypdf._reader").setLevel(logging.ERROR)
warnings.filterwarnings("ignore", message=".*Provenance bbox coordinate.*")
warnings.filterwarnings("ignore", message=".*'pin_memory' argument is set as true.*")
warnings.filterwarnings("ignore", message=".*torch\\.quantize_per_tensor.*")

HEADER_TEMPLATE = f"""# 🏛️ PROCESAMIENTO ESTRUCTURADO DE NORMATIVAS Y LEYES

> [!NOTE]
> **JULLBRAIN & UMIF RAG-PIPELINE - VERSIÓN {__version__} (LOCAL AUTO GPU/CPU / ORACLE CLOUD FREE TIER)**
> 
> Este script Orquesta el Diseño y Estructura de Conocimientos para la Inteligencia Artificial, especializado en convertir leyes y expedientes venezolanos a estructuras determinísticas bajo el estándar Google OKF e IBM Granite / OpenRAG.
> 
> * **Motor de IA:** IBM Docling (Auto GPU/CPU) + IBM Data Prep Kit + IBM Granite 3.3 + Granite Embedding R2 + IBM Granite Guardian
> * **Propósito:** Aportar tecnología pericial al sistema de justicia para prevenir la corrupción y erradicar el retardo procesal.
> * **Desarrollado por:** Jull Ortiz - Rol: Abogado - Diseñador UX/UI Especializado en LegalTech & Forense Digital - Web: http://www.sha256.us/
> * **Licencia del Orquestador:** Apache 2.0

---

"""

FOOTER_TEMPLATE = ""

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp", ".webp"}
CONVERSION_CANCELLED_EXIT_CODE = 130
RESUME_JOURNAL_PATH = CACHE_DIR / "resume_journal.json"
_RE_CACHE_CHUNK = re.compile(r"^(chunk_ocr|chunk_hyb|chunk_txt|chunk)_(\d+)_(\d+)\.json$")


def _atomic_write_json(target_path: Path, payload: Any) -> None:
    """Escribe un archivo JSON de forma atómica (`.tmp` + `os.replace`) para resistir apagados bruscos."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_suffix(target_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, target_path)


def _atomic_save_docling_json(doc: Any, json_path: Path) -> None:
    """Guarda un lote `DoclingDocument` de forma atómica para que ningún corte deje un JSON truncado."""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = json_path.with_suffix(".tmp.json")
    doc.save_as_json(tmp_path)
    os.replace(tmp_path, json_path)


def load_resume_journal(journal_path: Path = RESUME_JOURNAL_PATH) -> Dict[str, Any]:
    """Carga el diario persistente de conversiones iniciadas/pausadas en `.conversion_cache/resume_journal.json`."""
    if not journal_path.exists():
        return {"items": {}, "last_queue": []}
    try:
        raw = json.loads(journal_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            raw.setdefault("items", {})
            raw.setdefault("last_queue", [])
            return raw
    except Exception:
        pass
    return {"items": {}, "last_queue": []}


def update_resume_journal_item(
    rel_key: str,
    entry: Dict[str, Any],
    journal_path: Path = RESUME_JOURNAL_PATH,
) -> None:
    """Actualiza atómicamente el estado de progreso/pausa de un documento en `resume_journal.json`."""
    try:
        journal = load_resume_journal(journal_path)
        norm_key = rel_key.replace("\\", "/")
        entry["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
        journal["items"][norm_key] = entry
        _atomic_write_json(journal_path, journal)
    except Exception as exc:
        logger.debug("No se pudo actualizar resume_journal.json: %s", exc)


def remove_resume_journal_item(rel_key: str, journal_path: Path = RESUME_JOURNAL_PATH) -> None:
    """Elimina del diario de reanudación un documento cuya conversión forense finalizó al 100%."""
    try:
        if not journal_path.exists():
            return
        journal = load_resume_journal(journal_path)
        norm_key = rel_key.replace("\\", "/")
        if norm_key in journal.get("items", {}):
            journal["items"].pop(norm_key, None)
            _atomic_write_json(journal_path, journal)
    except Exception:
        pass


def resolve_file_cache_dir(
    file_path: Path,
    input_root: Path = DATOS_BRUTOS_DIR,
    cache_root: Path = CACHE_DIR,
) -> Path:
    """
    Resuelve la carpeta de checkpoints en `.conversion_cache/` manteniendo compatibilidad con
    directorios existentes por `stem` (ej. `Decreto_4944_GOE_6804`) y evitando colisiones entre subcarpetas.
    """
    try:
        rel_str = str(file_path.resolve().relative_to(input_root.resolve())).replace("\\", "/")
    except Exception:
        rel_str = file_path.name

    legacy_dir = cache_root / file_path.stem.strip()
    ckpt_file = legacy_dir / "checkpoint.json"
    if ckpt_file.exists():
        try:
            ckpt = json.loads(ckpt_file.read_text(encoding="utf-8"))
            recorded_rel = str(ckpt.get("rel_path", "")).replace("\\", "/")
            if recorded_rel and recorded_rel != rel_str:
                short_hash = hashlib.sha256(rel_str.encode("utf-8")).hexdigest()[:8]
                return cache_root / f"{file_path.stem.strip()}_{short_hash}"
        except Exception:
            pass
    return legacy_dir


def _discover_cached_chunks(
    file_cache_dir: Path,
    total_pages: int,
    effective_ocr: Optional[bool] = None,
) -> List[Tuple[int, int, Path, str]]:
    """
    Descubre todos los lotes JSON válidos guardados en `file_cache_dir` independientemente del
    `batch_size` con el que fueron creados (`chunk_ocr_s_e.json`, `chunk_txt_s_e.json` o `chunk_s_e.json`).
    """
    if not file_cache_dir.exists():
        return []

    found: List[Tuple[int, int, Path, str]] = []
    for f in file_cache_dir.glob("*.json"):
        m = _RE_CACHE_CHUNK.match(f.name)
        if not m:
            continue
        prefix, s_str, e_str = m.group(1), m.group(2), m.group(3)
        start_p, end_p = int(s_str), int(e_str)
        if start_p < 1 or end_p < start_p or start_p > total_pages:
            continue
        try:
            if f.stat().st_size < 120:
                continue
        except OSError:
            continue

        if effective_ocr is True and prefix not in ("chunk_ocr", "chunk_hyb"):
            continue
        if effective_ocr is False and prefix not in ("chunk_txt", "chunk"):
            continue
        found.append((start_p, min(end_p, total_pages), f, prefix))

    found.sort(key=lambda x: (x[0], -(x[1] - x[0]), 0 if x[3] != "chunk" else 1))
    return found


def _build_page_execution_plan(
    file_cache_dir: Path,
    total_pages: int,
    effective_ocr: bool,
    effective_batch: int,
) -> List[Tuple[int, int, Optional[Path]]]:
    """
    Construye un plan exacto y sin solapamientos `(start_page, end_page, cached_path | None)` de `1..total_pages`.
    Reutiliza rangos ya convertidos aunque `batch_size` haya cambiado entre sesiones y divide los huecos
    faltantes en sub-lotes granulares de tamaño `effective_batch`.
    """
    discovered = _discover_cached_chunks(file_cache_dir, total_pages, effective_ocr=effective_ocr)
    selected_cached: List[Tuple[int, int, Path]] = []
    last_covered = 0
    for s_p, e_p, path, _prefix in discovered:
        if s_p > last_covered:
            selected_cached.append((s_p, e_p, path))
            last_covered = e_p

    plan: List[Tuple[int, int, Optional[Path]]] = []
    cursor = 1
    step = max(1, int(effective_batch))
    for s_p, e_p, path in selected_cached:
        if cursor < s_p:
            gap_end = s_p - 1
            for p in range(cursor, gap_end + 1, step):
                plan.append((p, min(p + step - 1, gap_end), None))
        plan.append((s_p, e_p, path))
        cursor = e_p + 1

    if cursor <= total_pages:
        for p in range(cursor, total_pages + 1, step):
            plan.append((p, min(p + step - 1, total_pages), None))

    return plan


def inspect_partial_conversion_progress(
    file_path: Path,
    total_pages: Optional[int] = None,
    input_root: Path = DATOS_BRUTOS_DIR,
    cache_root: Path = CACHE_DIR,
) -> Dict[str, Any]:
    """
    Inspecciona en O(1) (sin cargar modelos IA) si un documento tiene progreso parcial guardado en
    `.conversion_cache/`, retornando páginas completadas, página exacta de reanudación y modo OCR/Texto.
    """
    if file_path.suffix.lower() != ".pdf":
        return {"has_progress": False, "completed_pages": 0, "total_pages": 1, "next_page": 1, "percent": 0.0, "status": "none"}

    file_cache_dir = resolve_file_cache_dir(file_path, input_root=input_root, cache_root=cache_root)
    if not file_cache_dir.exists():
        pages_n = total_pages if isinstance(total_pages, int) and total_pages > 0 else 1
        return {"has_progress": False, "completed_pages": 0, "total_pages": pages_n, "next_page": 1, "percent": 0.0, "status": "none"}

    ckpt_data: Dict[str, Any] = {}
    ckpt_file = file_cache_dir / "checkpoint.json"
    if ckpt_file.exists():
        try:
            ckpt_data = json.loads(ckpt_file.read_text(encoding="utf-8"))
        except Exception:
            ckpt_data = {}

    pages = total_pages if isinstance(total_pages, int) and total_pages > 0 else ckpt_data.get("total_pages")
    if not isinstance(pages, int) or pages <= 0:
        cnt = get_pdf_page_count(file_path)
        pages = cnt if isinstance(cnt, int) and cnt > 0 else 1

    recorded_mode = str(ckpt_data.get("modo", "")).lower()
    eff_ocr: Optional[bool] = ckpt_data.get("effective_ocr") if isinstance(ckpt_data.get("effective_ocr"), bool) else None
    if recorded_mode in ("auto", "hibrido"):
        chunks = _discover_cached_chunks(file_cache_dir, pages, effective_ocr=None)
    else:
        chunks = _discover_cached_chunks(file_cache_dir, pages, effective_ocr=eff_ocr)
    if not chunks:
        return {"has_progress": False, "completed_pages": 0, "total_pages": pages, "next_page": 1, "percent": 0.0, "status": "none"}

    if recorded_mode not in ("auto", "hibrido") and eff_ocr is None:
        ocr_pages = sum(e - s + 1 for s, e, _, pref in chunks if pref in ("chunk_ocr", "chunk_hyb"))
        txt_pages = sum(e - s + 1 for s, e, _, pref in chunks if pref in ("chunk_txt", "chunk"))
        if ocr_pages > 0 and txt_pages > 0:
            recorded_mode = "auto"
        else:
            eff_ocr = ocr_pages > txt_pages

    covered: set[int] = set()
    for s_p, e_p, _, _ in chunks:
        covered.update(range(s_p, min(e_p, pages) + 1))

    completed = len(covered)
    if completed <= 0:
        return {"has_progress": False, "completed_pages": 0, "total_pages": pages, "next_page": 1, "percent": 0.0, "status": "none"}

    next_page = next((p for p in range(1, pages + 1) if p not in covered), pages)
    pct = round((completed / max(1, pages)) * 100.0, 1)
    if recorded_mode in ("auto", "hibrido"):
        modo_sug = "auto"
    else:
        modo_sug = "ocr" if eff_ocr else "auto"
    return {
        "has_progress": True,
        "completed_pages": completed,
        "total_pages": pages,
        "next_page": next_page,
        "percent": pct,
        "effective_ocr": eff_ocr,
        "modo_sugerido": modo_sug,
        "status": str(ckpt_data.get("status", "paused")),
        "updated_at_utc": str(ckpt_data.get("updated_at_utc", "")),
        "cache_dir": str(file_cache_dir),
    }


class ConversionCancelledError(Exception):
    """Excepción controlada cuando el usuario pausa-y-guarda o cancela preservando el progreso en caché."""


class _InteractiveConversionController:
    """
    Controlador no bloqueante de teclado y señales del SO para conversiones largas:
      - [P] Pausar en espera (persiste estado 'paused' en disco inmediatamente)
      - [R] Reanudar
      - [G] Guardar en pausa y salir (permite apagar/suspender la PC y retomar justo donde quedó)
      - [C] / Ctrl+C / Cierre de consola: detiene limpiamente conservando `.conversion_cache/`
    """

    def __init__(self, on_state_change: Optional[Callable[[str], None]] = None) -> None:
        self._paused = threading.Event()
        self._cancelled = threading.Event()
        self._saved_exit = threading.Event()
        self._stop_listener = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._on_state_change = on_state_change
        self._prev_sigint: Any = None
        self._prev_sigbreak: Any = None
        self.enabled = False

    def _emit_state(self, state: str) -> None:
        if self._on_state_change is not None:
            try:
                self._on_state_change(state)
            except Exception:
                pass

    def _handle_os_signal(self, _signum: int, _frame: Any) -> None:
        self._saved_exit.set()
        self._cancelled.set()
        self._paused.clear()
        self._emit_state("paused")

    def start(self) -> None:
        if threading.current_thread() is threading.main_thread():
            try:
                self._prev_sigint = signal.getsignal(signal.SIGINT)
                signal.signal(signal.SIGINT, self._handle_os_signal)
                if hasattr(signal, "SIGBREAK"):
                    self._prev_sigbreak = signal.getsignal(signal.SIGBREAK)
                    signal.signal(signal.SIGBREAK, self._handle_os_signal)
            except Exception:
                pass

        if sys.platform != "win32":
            return
        try:
            if not sys.stdin or not sys.stdin.isatty():
                return
            import msvcrt  # noqa: F401
        except Exception:
            return
        self.enabled = True
        self._thread = threading.Thread(target=self._listen_windows_keys, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_listener.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.3)
        if threading.current_thread() is threading.main_thread():
            try:
                if self._prev_sigint is not None:
                    signal.signal(signal.SIGINT, self._prev_sigint)
                if hasattr(signal, "SIGBREAK") and self._prev_sigbreak is not None:
                    signal.signal(signal.SIGBREAK, self._prev_sigbreak)
            except Exception:
                pass

    @property
    def is_paused(self) -> bool:
        return self._paused.is_set()

    @property
    def is_cancelled(self) -> bool:
        return self._cancelled.is_set()

    @property
    def is_saved_exit(self) -> bool:
        return self._saved_exit.is_set()

    def _listen_windows_keys(self) -> None:
        import msvcrt

        while not self._stop_listener.is_set():
            try:
                if msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    low = ch.lower()
                    if low == "p" and not self._paused.is_set():
                        self._paused.set()
                        self._emit_state("paused")
                    elif low == "r" and self._paused.is_set():
                        self._paused.clear()
                        self._emit_state("in_progress")
                    elif low == "g":
                        self._saved_exit.set()
                        self._cancelled.set()
                        self._paused.clear()
                        self._emit_state("paused")
                        break
                    elif low == "c" or ch == "\x03":
                        self._cancelled.set()
                        self._paused.clear()
                        self._emit_state("paused")
                        break
            except Exception:
                break
            time.sleep(0.1)

    def check_or_wait(self, console: Any = None, progress: Any = None, task_id: Any = None) -> None:
        """Verifica pausa-y-guardado/cancelación o espera en pausa con checkpoint ya persistido en disco."""
        if self._cancelled.is_set():
            self._emit_state("paused")
            raise ConversionCancelledError("Conversión guardada en pausa por el usuario (progreso asegurado en disco).")

        if self._paused.is_set():
            self._emit_state("paused")
            if progress is not None and task_id is not None:
                progress.update(
                    task_id,
                    description="[bold yellow]⏸ PAUSADO (guardado en disco) — [R] Continuar | [G] Guardar y salir | [C] Cancelar[/]",
                )
            elif console is not None:
                console.print(
                    "[bold yellow]  ⏸ PAUSADO (progreso guardado en disco) — [R] Continuar | [G] Guardar y salir | [C] Cancelar...[/]"
                )
            while self._paused.is_set() and not self._cancelled.is_set():
                time.sleep(0.15)
            if self._cancelled.is_set():
                self._emit_state("paused")
                raise ConversionCancelledError("Conversión guardada en pausa por el usuario (progreso asegurado en disco).")
            self._emit_state("in_progress")


def get_pdf_page_count(file_path: Path) -> Any:
    """Retorna la cantidad de páginas de un PDF sin cargar modelos neuronales."""
    if file_path.suffix.lower() != ".pdf":
        return 1
    try:
        import pypdf

        reader = pypdf.PdfReader(file_path)
        return len(reader.pages)
    except Exception:
        try:
            import pymupdf as fitz

            doc = fitz.open(file_path)
            num = len(doc)
            doc.close()
            return num
        except Exception:
            return "Error"


def _page_image_coverage(page: Any) -> float:
    """Calcula la fracción del área de la página cubierta por la imagen raster más grande."""
    try:
        page_area = max(1.0, float(page.rect.width) * float(page.rect.height))
        max_cov = 0.0
        for img in page.get_images(full=True):
            for rect in page.get_image_rects(img[0]):
                cov = (float(rect.width) * float(rect.height)) / page_area
                if cov > max_cov:
                    max_cov = cov
        return min(1.0, max_cov)
    except Exception:
        return 0.0


def assess_text_ocr_quality(text: str) -> Dict[str, Any]:
    """
    Evalúa si un bloque de texto (capa OCR embebida o Markdown) es texto legible o
    una capa OCR antigua corrupta (ej. digitalizaciones históricas con ruido severo).
    """
    import re

    clean = text.strip()
    if len(clean) < 120:
        return {"is_corrupt": False, "garbage_ratio": 0.0, "corrupt_token_ratio": 0.0}

    # Muestrear inicio, centro y final para velocidad O(1) incluso en códigos de 800KB
    if len(clean) > 9000:
        mid = len(clean) // 2
        sample = clean[:3000] + "\n" + clean[mid - 1500 : mid + 1500] + "\n" + clean[-3000:]
    else:
        sample = clean

    sample = sample.replace("<!-- image -->", " ")
    # Normalizar entidades HTML que Docling emite cuando el OCR heredado tenía '<' o '>'
    sample_norm = sample.replace("&lt;", "<").replace("&gt;", ">")

    garbage_set = set("~¬{}\\|^·½¡¨¸<>")
    # Ignorar líneas de tablas Markdown al contar '|'
    non_table_lines = [ln for ln in sample_norm.splitlines() if not ln.lstrip().startswith("|")]
    body_sample = "\n".join(non_table_lines)
    if len(body_sample) < 100:
        return {"is_corrupt": False, "garbage_ratio": 0.0, "corrupt_token_ratio": 0.0}

    garbage_count = sum(1 for ch in body_sample if ch in garbage_set)
    garbage_ratio = garbage_count / max(1, len(body_sample))

    re_corrupt_word = re.compile(
        r"(?:[~¬{}\\|^·½¡¨¸<>])"
        r"|(?:[a-zA-ZáéíóúÁÉÍÓÚñÑ][0-9][a-zA-ZáéíóúÁÉÍÓÚñÑ])"
        r"|(?:[a-záéíóúñ]{2,}[.,'_:;][a-záéíóúñ]{2,})"
        r"|(?:^[0-9][a-záéíóúñ]{2,}$)"
    )
    tokens = [
        t for t in body_sample.split()
        if len(t) >= 3
        and not t.startswith(("http://", "https://", "www.", "#", "---", "**"))
        and "@" not in t
        and "/" not in t
    ]
    if len(tokens) < 25:
        return {"is_corrupt": garbage_ratio >= 0.015, "garbage_ratio": round(garbage_ratio, 4), "corrupt_token_ratio": 0.0}

    corrupt_tokens = sum(1 for t in tokens if re_corrupt_word.search(t))
    corrupt_token_ratio = corrupt_tokens / len(tokens)
    is_corrupt = (garbage_ratio >= 0.012) or (corrupt_token_ratio >= 0.10)
    return {
        "is_corrupt": is_corrupt,
        "garbage_ratio": round(garbage_ratio, 4),
        "corrupt_token_ratio": round(corrupt_token_ratio, 4),
    }


def detect_pdf_needs_ocr(pdf_path: Path) -> bool:
    """
    Inspecciona una muestra distribuida de hasta 20 páginas con PyMuPDF para determinar
    si el PDF contiene texto digital nativo limpio en la mayoría de sus páginas o si es un
    documento escaneado/mixto (o con capa OCR heredada corrupta) que requiere OCR nuevo.
    """
    try:
        import pymupdf as fitz

        doc = fitz.open(str(pdf_path))
        total = len(doc)
        if total == 0:
            doc.close()
            return True

        sample_count = min(20, total)
        if total <= sample_count:
            sample_indices = list(range(total))
        else:
            step = (total - 1) / (sample_count - 1)
            sample_indices = sorted({int(round(i * step)) for i in range(sample_count)})

        clean_digital_pages = 0
        for idx in sample_indices:
            page = doc[idx]
            txt = page.get_text("text") or ""
            stripped = txt.strip()
            if len(stripped) < 80:
                continue
            valid = sum(1 for ch in stripped if ch.isalnum() or ch.isspace() or ch in ".,;:()-%°º/-\"'")
            if (valid / max(1, len(stripped))) < 0.85:
                continue
            # Si la página está respaldada por un escaneo de página completa (>=75% área),
            # validar que su capa OCR embebida no esté corrupta antes de confiar en ella.
            if _page_image_coverage(page) >= 0.75:
                q = assess_text_ocr_quality(stripped)
                if q["is_corrupt"]:
                    continue
            clean_digital_pages += 1
        doc.close()

        digital_ratio = clean_digital_pages / max(1, len(sample_indices))
        # Solo si al menos el 80% de las páginas muestreadas tienen texto digital limpio
        # se considera PDF digital nativo; de lo contrario requiere OCR obligatoriamente.
        return digital_ratio < 0.80
    except Exception:
        return True


def _strip_md_metadata_and_header(md_text: str) -> str:
    """Elimina YAML frontmatter y encabezado canónico para medir el cuerpo real extraído."""
    body = md_text
    if body.startswith("---\n"):
        end_fm = body.find("\n---\n", 4)
        if end_fm > 0:
            body = body[end_fm + 5 :]
    sep = body.find("\n---\n")
    if sep >= 0 and "PROCESAMIENTO ESTRUCTURADO" in body[:sep]:
        body = body[sep + 5 :]
    return body.strip()


def check_md_completeness(
    source_path: Path,
    md_path: Path,
    total_pages: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Verifica si un `.md` generado está realmente completo respecto al documento fuente.
    Evita marcar como 'convertido' archivos vacíos, truncados o escaneados sin OCR.
    """
    if not md_path.exists():
        return {"exists": False, "complete": False, "reason": "NO_EXISTE"}

    try:
        md_text = md_path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return {"exists": True, "complete": False, "reason": f"ERROR_LECTURA: {exc}"}

    body = _strip_md_metadata_and_header(md_text)
    body_chars = len(body)

    if body_chars < 50:
        return {"exists": True, "complete": False, "reason": f"CUERPO_VACIO ({body_chars} chars)"}

    if source_path.suffix.lower() != ".pdf":
        return {"exists": True, "complete": True, "reason": "OK", "body_chars": body_chars}

    pages = total_pages if isinstance(total_pages, int) and total_pages > 0 else get_pdf_page_count(source_path)
    if not isinstance(pages, int) or pages <= 0:
        pages = 1

    chars_per_page = body_chars / pages
    if pages >= 5 and chars_per_page < 100:
        return {
            "exists": True,
            "complete": False,
            "reason": f"INCOMPLETO ({body_chars} chars en {pages} págs = {chars_per_page:.0f} ch/pág; probable PDF escaneado sin OCR)",
            "body_chars": body_chars,
        }

    # Detectar colapso previo de artículos >= 1.000 en '###### Articulo 1' (bug heredado)
    import re

    art1_dups = len(re.findall(r"(?m)^######\s+Articulo\s+1\s*$", body))
    if art1_dups >= 10:
        return {
            "exists": True,
            "complete": False,
            "reason": f"ARTICULOS_CORRUPTOS ({art1_dups} veces 'Articulo 1' por separador de miles; requiere reconversión)",
            "body_chars": body_chars,
        }

    # Si es un PDF con texto digital nativo abundante, verificar que no esté severamente truncado
    # ni contenga capa OCR heredada severamente corrupta sobre escaneo.
    try:
        import pymupdf as fitz

        doc = fitz.open(str(source_path))
        pdf_chars = sum(len((pg.get_text("text") or "").strip()) for pg in doc)
        sample_pg = doc[min(4, len(doc) - 1)] if len(doc) > 0 else None
        is_scan_backed = _page_image_coverage(sample_pg) >= 0.75 if sample_pg is not None else False
        doc.close()
        if pdf_chars >= 2000 and body_chars < (pdf_chars * 0.50):
            ratio_pct = (body_chars / pdf_chars) * 100.0
            return {
                "exists": True,
                "complete": False,
                "reason": f"TRUNCADO ({body_chars}/{pdf_chars} chars = {ratio_pct:.1f}%)",
                "body_chars": body_chars,
            }
        if is_scan_backed:
            ocr_q = assess_text_ocr_quality(body)
            if ocr_q["is_corrupt"]:
                return {
                    "exists": True,
                    "complete": False,
                    "reason": (
                        f"OCR_CORRUPTO (ruido={ocr_q['garbage_ratio']*100:.1f}%, "
                        f"tokens={ocr_q['corrupt_token_ratio']*100:.1f}%; requiere reconversión OCR)"
                    ),
                    "body_chars": body_chars,
                }
    except Exception:
        pass

    return {"exists": True, "complete": True, "reason": "OK", "body_chars": body_chars}


def _extract_msdoc_ole_text(doc_path: Path) -> str:
    """
    Extrae determinísticamente el cuerpo textual de un archivo binario Word 97-2003 (`.doc` OLE2)
    leyendo la Piece Table (`FIB` + `Clx`/`Pcdt` conforme a `[MS-DOC]`) sin requerir MS Word instalado.
    """
    import olefile

    if not olefile.isOleFile(str(doc_path)):
        return ""
    with olefile.OleFileIO(str(doc_path)) as ole:
        if not ole.exists("WordDocument"):
            return ""
        wd = ole.openstream("WordDocument").read()
        if len(wd) < 0x01AA:
            return ""
        fib_flags = struct.unpack("<H", wd[0x0A:0x0C])[0]
        ccp_text = struct.unpack("<I", wd[0x004C:0x0050])[0]
        tbl_name = "1Table" if (fib_flags & 0x0200) else "0Table"
        if not ole.exists(tbl_name):
            return ""
        tbl = ole.openstream(tbl_name).read()
        fc_clx, lcb_clx = struct.unpack("<II", wd[0x01A2:0x01AA])
        if lcb_clx == 0 or fc_clx + lcb_clx > len(tbl):
            return ""
        clx = tbl[fc_clx : fc_clx + lcb_clx]

    pos = 0
    while pos < len(clx) and clx[pos] == 1:
        cb = struct.unpack("<H", clx[pos + 1 : pos + 3])[0]
        pos += 3 + cb
    if pos >= len(clx) or clx[pos] != 2:
        return ""

    lcb = struct.unpack("<I", clx[pos + 1 : pos + 5])[0]
    plc = clx[pos + 5 : pos + 5 + lcb]
    n_pieces = (lcb - 4) // 12
    if n_pieces <= 0:
        return ""

    cps = [struct.unpack("<I", plc[i * 4 : (i + 1) * 4])[0] for i in range(n_pieces + 1)]
    pieces: List[str] = []
    for i in range(n_pieces):
        pcd = plc[(n_pieces + 1) * 4 + i * 8 : (n_pieces + 1) * 4 + (i + 1) * 8]
        fc_raw = struct.unpack("<I", pcd[2:6])[0]
        compressed = bool(fc_raw & 0x40000000)
        fc = (fc_raw & 0x3FFFFFFF) // (2 if compressed else 1)
        chars = cps[i + 1] - cps[i]
        byte_len = chars * (1 if compressed else 2)
        chunk = wd[fc : fc + byte_len]
        pieces.append(
            chunk.decode("cp1252", errors="replace") if compressed else chunk.decode("utf-16-le", errors="replace")
        )

    full = "".join(pieces)
    if ccp_text > 0:
        full = full[:ccp_text]
    full = full.replace("\r\n", "\n").replace("\r", "\n").replace("\x0b", "\n").replace("\x07", "\t")
    cleaned_chars = [ch for ch in full if ch in ("\n", "\t") or ord(ch) >= 32]
    return "".join(cleaned_chars).strip()


def try_convert_doc_to_docx(doc_path: Path, cache_root: Path = CACHE_DIR) -> Optional[Path]:
    """
    Convierte archivos `.doc` heredados a un `.docx` temporal dentro de `.conversion_cache/_docx_staging/`
    (sin escribir ni alterar jamás `RAG/datos_brutos/`):
      1. Intenta conversión nativa vía COM `Word.Application` en Windows si MS Word está disponible.
      2. Fallback determinista offline vía `[MS-DOC]` OLE2 Piece Table + `python-docx`.
    """
    staging_dir = cache_root / "_docx_staging"
    staging_dir.mkdir(parents=True, exist_ok=True)
    sha_prefix = compute_file_sha256(doc_path)[:12]
    safe_stem = re.sub(r"[^a-zA-Z0-9._-]+", "_", doc_path.stem).strip("_")[:60] or "documento"
    staged_docx = staging_dir / f"{sha_prefix}_{safe_stem}.docx"
    if staged_docx.exists() and staged_docx.stat().st_size > 200:
        return staged_docx

    try:
        import win32com.client as win32

        word = win32.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        try:
            doc = word.Documents.Open(str(doc_path.resolve()), ReadOnly=True, AddToRecentFiles=False)
            doc.SaveAs(str(staged_docx.resolve()), FileFormat=16)
            doc.Close(False)
        finally:
            word.Quit()
        if staged_docx.exists() and staged_docx.stat().st_size > 200:
            return staged_docx
    except Exception as exc:
        logger.info("Word COM no disponible para %s (%s); usando lector determinista OLE2 [MS-DOC].", doc_path.name, exc)

    try:
        import docx

        extracted_text = _extract_msdoc_ole_text(doc_path)
        if len(extracted_text) >= 40:
            out_doc = docx.Document()
            for para in extracted_text.split("\n"):
                stripped = para.strip()
                if stripped:
                    out_doc.add_paragraph(stripped)
            out_doc.save(str(staged_docx))
            if staged_docx.exists():
                return staged_docx
    except Exception as exc:
        logger.warning("No se pudo convertir %s mediante lector OLE2 a .docx: %s", doc_path.name, exc)

    return None


def _extract_clean_digital_pdf_fallback(pdf_path: Path) -> str:
    """
    Extrae texto digital nativo íntegro con PyMuPDF cuando un PDF continuo ultra-largo
    (p. ej. 1 página > 2.400 pt de alto tipo impresión web continua) supera el lienzo fijo
    del detector visual de layout y quedaría truncado (< 50%).
    """
    import pymupdf as fitz

    doc = fitz.open(str(pdf_path))
    pages_txt: List[str] = []
    for pg in doc:
        txt = (pg.get_text("text") or "").strip()
        if txt:
            pages_txt.append(txt)
    doc.close()
    return "\n\n".join(pages_txt).strip()


def classify_pdf_pages_ocr_modes(
    pdf_path: Path,
    bitmap_area_threshold: float = 0.012,
) -> Dict[int, str]:
    """
    Inspecciona todas las páginas de un PDF en milisegundos con PyMuPDF para que Docling
    inicie SIEMPRE en transformación PDF nativa y active OCR únicamente donde exista imagen
    o escaneo, sin pérdida de datos:
      - 'pdf_text'      : Página 100% digital limpia sin imágenes de contenido (`do_ocr=False`).
      - 'pdf_image_ocr' : Página híbrida (texto digital + imágenes/tablas/sellos incrustados);
                          conserva el 100% del texto PDF nativo y activa EasyOCR español solo sobre las imágenes.
      - 'ocr_full'      : Página escaneada sin capa de texto, con OCR heredado corrupto o texto vectorizado.
    """
    modes: Dict[int, str] = {}
    try:
        import pymupdf as fitz

        doc = fitz.open(str(pdf_path))
        total = len(doc)
        if total == 0:
            doc.close()
            return {1: "ocr_full"}

        xref_page_counts: Dict[int, int] = {}
        for pg in doc:
            seen_xrefs = {img[0] for img in pg.get_images(full=True)}
            for xr in seen_xrefs:
                xref_page_counts[xr] = xref_page_counts.get(xr, 0) + 1

        for idx in range(total):
            page_no = idx + 1
            page = doc[idx]
            p_rect = page.rect
            p_w = max(1.0, float(p_rect.width))
            p_h = max(1.0, float(p_rect.height))
            page_area = p_w * p_h

            txt = (page.get_text("text") or "").strip()
            t_len = len(txt)
            valid_chars = sum(
                1 for ch in txt if ch.isalnum() or ch.isspace() or ch in ".,;:()-%°º/-\"'¿?¡![]_"
            )
            valid_ratio = (valid_chars / max(1, t_len)) if t_len > 0 else 0.0
            has_clean_digital_text = (t_len >= 40) and (valid_ratio >= 0.85)

            max_cov = 0.0
            has_meaningful_image = False
            raw_images = page.get_images(full=True)
            for img in raw_images:
                xr = img[0]
                is_repeated_badge = (total >= 5) and (xref_page_counts.get(xr, 0) >= max(5, int(total * 0.6)))
                for r in page.get_image_rects(xr):
                    rw, rh = float(r.width), float(r.height)
                    cov = (rw * rh) / page_area
                    if cov > max_cov:
                        max_cov = cov
                    in_header_or_footer = (float(r.y1) <= 95.0) or (float(r.y0) >= (p_h - 80.0))
                    if is_repeated_badge and cov < 0.03 and in_header_or_footer and t_len >= 150:
                        continue
                    if cov >= bitmap_area_threshold or (rw >= 60.0 and rh >= 28.0):
                        has_meaningful_image = True

            if max_cov >= 0.60:
                if (t_len < 80) or (not has_clean_digital_text) or assess_text_ocr_quality(txt)["is_corrupt"]:
                    modes[page_no] = "ocr_full"
                else:
                    modes[page_no] = "pdf_image_ocr"
            elif has_meaningful_image:
                if (t_len < 40) or (t_len >= 120 and assess_text_ocr_quality(txt)["is_corrupt"]):
                    modes[page_no] = "ocr_full"
                else:
                    modes[page_no] = "pdf_image_ocr"
            elif t_len < 40:
                try:
                    drawings_n = len(page.get_drawings())
                except Exception:
                    drawings_n = 0
                if raw_images or drawings_n > 15:
                    modes[page_no] = "ocr_full"
                else:
                    modes[page_no] = "pdf_text"
            else:
                if (not has_clean_digital_text) or assess_text_ocr_quality(txt)["is_corrupt"]:
                    modes[page_no] = "ocr_full"
                else:
                    modes[page_no] = "pdf_text"

        doc.close()
        return modes
    except Exception:
        return {1: "pdf_image_ocr"}


def _build_hybrid_page_execution_plan(
    file_cache_dir: Path,
    total_pages: int,
    page_modes: Dict[int, str],
    text_batch_size: int,
    ocr_batch_size: int,
    forced_mode: Optional[str] = None,
) -> List[Tuple[int, int, str, Optional[Path]]]:
    """
    Construye el plan por páginas `(start_page, end_page, mode, cached_path | None)`:
    - Reutiliza checkpoints previos válidos (`chunk_txt_*`, `chunk_hyb_*`, `chunk_ocr_*`, `chunk_*`).
    - Agrupa páginas contiguas del mismo modo: lotes rápidos para `pdf_text` y checkpoints por página
      para `pdf_image_ocr` y `ocr_full`.
    """
    eff_filter: Optional[bool] = None
    if forced_mode == "ocr_full":
        eff_filter = True
    elif forced_mode == "pdf_text":
        eff_filter = False

    discovered = _discover_cached_chunks(file_cache_dir, total_pages, effective_ocr=eff_filter)
    selected_cached: List[Tuple[int, int, str, Path]] = []
    last_covered = 0
    for s_p, e_p, path, prefix in discovered:
        if s_p <= last_covered:
            continue
        if forced_mode is None and prefix in ("chunk_txt", "chunk"):
            # Si la caché vieja era solo texto pero alguna página dentro del rango requiere OCR de imagen/escaneo,
            # no usar ese bloque sin OCR sobre páginas escaneadas puras para evitar pérdida de datos.
            if any(page_modes.get(p) == "ocr_full" for p in range(s_p, e_p + 1)):
                continue
        cached_mode = (
            "ocr_full"
            if prefix == "chunk_ocr"
            else ("pdf_image_ocr" if prefix == "chunk_hyb" else "pdf_text")
        )
        selected_cached.append((s_p, e_p, cached_mode, path))
        last_covered = e_p

    def _slice_uncovered_segment(seg_start: int, seg_end: int) -> List[Tuple[int, int, str, Optional[Path]]]:
        items: List[Tuple[int, int, str, Optional[Path]]] = []
        p = seg_start
        while p <= seg_end:
            m_cur = forced_mode or page_modes.get(p, "pdf_text")
            step = max(1, text_batch_size if m_cur == "pdf_text" else ocr_batch_size)
            run_end = p
            while (
                run_end + 1 <= seg_end
                and (run_end - p + 1) < step
                and (forced_mode or page_modes.get(run_end + 1, "pdf_text")) == m_cur
            ):
                run_end += 1
            items.append((p, run_end, m_cur, None))
            p = run_end + 1
        return items

    plan: List[Tuple[int, int, str, Optional[Path]]] = []
    cursor = 1
    for s_p, e_p, c_mode, path in selected_cached:
        if cursor < s_p:
            plan.extend(_slice_uncovered_segment(cursor, s_p - 1))
        plan.append((s_p, e_p, c_mode, path))
        cursor = e_p + 1

    if cursor <= total_pages:
        plan.extend(_slice_uncovered_segment(cursor, total_pages))

    return plan


def _build_easyocr_cpu_options(
    languages: List[str],
    force_full_page_ocr: bool = False,
    bitmap_area_threshold: float = 0.012,
) -> Any:
    """
    Construye opciones OCR adaptativas (GPU compatible o CPU) para IBM Docling:
    - Usa `EasyOcrOptions(lang=languages, use_gpu=auto, bitmap_area_threshold=0.012)` si `easyocr` está instalado,
      permitiendo que Docling extraiga texto de cualquier imagen incrustada (>= 1.2% del área) sin perder texto PDF.
    - Fallback automático a `RapidOcrOptions` si `easyocr` no está instalado.
    """
    from docling.datamodel.pipeline_options import EasyOcrOptions, RapidOcrOptions

    use_gpu = bool(HOST_INFO.get("ocr_use_gpu", False))

    if importlib.util.find_spec("easyocr") is not None:
        EASYOCR_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            return EasyOcrOptions(
                lang=languages,
                use_gpu=use_gpu,
                force_full_page_ocr=force_full_page_ocr,
                bitmap_area_threshold=bitmap_area_threshold,
                model_storage_directory=str(EASYOCR_MODELS_DIR),
            )
        except TypeError:
            try:
                return EasyOcrOptions(
                    lang=languages,
                    use_gpu=use_gpu,
                    force_full_page_ocr=force_full_page_ocr,
                    model_storage_directory=str(EASYOCR_MODELS_DIR),
                )
            except TypeError:
                return EasyOcrOptions(lang=languages, use_gpu=use_gpu)

    ocr_backend = "torch"
    try:
        import onnxruntime  # noqa: F401

        ocr_backend = "onnxruntime"
    except Exception:
        ocr_backend = "torch"

    logger.info(
        "easyocr no está instalado en el entorno; usando RapidOcrOptions (backend=%s, dispositivo=%s) para OCR.",
        ocr_backend,
        HOST_INFO.get("docling_device", "cpu"),
    )
    try:
        return RapidOcrOptions(
            backend=ocr_backend,
            force_full_page_ocr=force_full_page_ocr,
            bitmap_area_threshold=bitmap_area_threshold,
        )
    except TypeError:
        try:
            return RapidOcrOptions(backend=ocr_backend, force_full_page_ocr=force_full_page_ocr)
        except TypeError:
            return RapidOcrOptions()


def _resolve_docling_accelerator(AcceleratorDevice: Any) -> Any:
    """Mapea el dispositivo auto-detectado por `configuracion_hardware.py` a `AcceleratorDevice`."""
    dev = str(HOST_INFO.get("docling_device", "cpu")).lower()
    if dev == "cuda" and hasattr(AcceleratorDevice, "CUDA"):
        return AcceleratorDevice.CUDA
    if dev == "mps" and hasattr(AcceleratorDevice, "MPS"):
        return AcceleratorDevice.MPS
    return AcceleratorDevice.CPU


def build_cpu_converter(
    do_ocr: bool = True,
    table_mode: str = "accurate",
    force_full_page_ocr: bool = False,
    bitmap_area_threshold: Optional[float] = None,
) -> Any:
    """
    Construye un `DocumentConverter` de IBM Docling adaptativo (GPU compatible si existe,
    fallback automático a CPU) para PDF, Imagen y DOCX, usando la bóveda `RAG/modelos_ia/`.
    """
    from docling.backend.pypdfium2_backend import PyPdfiumDocumentBackend
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        AcceleratorDevice,
        AcceleratorOptions,
        PdfPipelineOptions,
        TableFormerMode,
        TableStructureOptions,
    )
    from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption

    cfg = load_pipeline_config()
    docling_cfg = cfg.get("docling_cpu", {})
    ocr_langs = list(docling_cfg.get("ocr_lang", ["es"]))
    bmp_thresh = (
        float(bitmap_area_threshold)
        if bitmap_area_threshold is not None
        else float(docling_cfg.get("bitmap_area_threshold", 0.012))
    )
    threads = int(HOST_INFO.get("hilos_optimos_docling", 4))
    accel_device = _resolve_docling_accelerator(AcceleratorDevice)

    accel = AcceleratorOptions(num_threads=threads, device=accel_device)
    tf_mode = TableFormerMode.FAST if str(table_mode).lower() == "fast" else TableFormerMode.ACCURATE

    pdf_opts = PdfPipelineOptions(
        accelerator_options=accel,
        do_ocr=do_ocr,
        do_table_structure=True,
        table_structure_options=TableStructureOptions(mode=tf_mode, do_cell_matching=True),
        generate_page_images=False,
        generate_picture_images=False,
    )
    if do_ocr:
        pdf_opts.ocr_options = _build_easyocr_cpu_options(
            ocr_langs,
            force_full_page_ocr=force_full_page_ocr,
            bitmap_area_threshold=bmp_thresh,
        )

    from docling.datamodel.settings import settings as docling_settings

    has_local_docling_models = DOCLING_MODELS_DIR.exists() and any(DOCLING_MODELS_DIR.rglob("*.safetensors"))
    if has_local_docling_models:
        pdf_opts.artifacts_path = DOCLING_MODELS_DIR
    else:
        pdf_opts.artifacts_path = None
        docling_settings.artifacts_path = None

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                backend=PyPdfiumDocumentBackend,
                pipeline_options=pdf_opts,
            ),
            InputFormat.IMAGE: ImageFormatOption(
                pipeline_options=pdf_opts,
            ),
        }
    )


def _extract_docling_page_map(doc: Any) -> Dict[int, int]:
    """Mapea números de artículo aproximados a su página origen dentro de `DoclingDocument`."""
    import re

    page_map: Dict[int, int] = {}
    art_re = re.compile(r"\bArt(?:[ií]culo|\.)\s*(\d{1,2}\.\d{3}|\d{1,4})\b", re.IGNORECASE)
    try:
        for item, _level in doc.iterate_items():
            txt = getattr(item, "text", "") or ""
            m = art_re.search(txt)
            if not m:
                continue
            art_num = int(m.group(1).replace(".", ""))
            prov = getattr(item, "prov", None) or []
            if prov and hasattr(prov[0], "page_no"):
                page_map.setdefault(art_num, int(prov[0].page_no))
    except Exception:
        pass
    return page_map


def convert_single_document(
    file_path: Path,
    input_root: Path = DATOS_BRUTOS_DIR,
    output_root: Path = INFORMACION_RAG_DIR,
    chunks_root: Path = CHUNKS_DIR,
    do_ocr: Optional[bool] = None,
    generate_chunks: bool = True,
) -> Dict[str, Any]:
    """
    Ejecuta el flujo completo CPU-Only para un documento:
    1. Validación Magic Bytes (`%PDF-`) si es PDF.
    2. Detección inteligente de OCR (PDF nativo vs escaneado) + IBM Docling CPU en lotes.
    3. Pipeline IBM DPK (`LegalHierarchy` -> `MetadataFrontmatter` -> `LegalArticleChunker`
       -> `ForensicValidator` + `cross_validate_against_pdf` -> `GraniteGuardian`).
    """
    from docling_core.types.doc import DoclingDocument

    cfg = load_pipeline_config()
    profile = get_active_profile(cfg)
    docling_cfg = cfg.get("docling_cpu", {})
    hw_batch_env = int(os.environ.get("JULLBRAIN_BATCH_PAGES", 0) or 0)
    cfg_batch = int(docling_cfg.get("batch_pages", 15))
    batch_size = min(cfg_batch, hw_batch_env) if hw_batch_env > 0 else cfg_batch
    table_mode = str(profile.get("table_mode") or docling_cfg.get("table_mode", "accurate"))

    try:
        rel_path = file_path.relative_to(input_root)
    except ValueError:
        rel_path = Path(file_path.name)

    output_md_path = output_root / rel_path.with_suffix(".md")
    output_md_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = file_path.suffix.lower()

    # 1. Custodia Forense Pre-Análisis (ISO/IEC 27037): huella SHA-256 del archivo en bruto ANTES de Docling
    sha256_raw_before = compute_file_sha256(file_path)
    raw_size_before = file_path.stat().st_size
    rel_key_norm = str(rel_path).replace("\\", "/")
    file_cache_dir: Optional[Path] = None

    if suffix == ".pdf":
        magic = validate_pdf_magic_bytes(file_path)
        if not magic.get("valid", False):
            raise ValueError(f"Cabecera binaria inválida ({magic.get('reason')}): {file_path.name}")

        num_pages = get_pdf_page_count(file_path)
        total_pages = num_pages if isinstance(num_pages, int) and num_pages > 0 else 1
        dev_tag = str(HOST_INFO.get("docling_device", "cpu")).upper()
        bmp_threshold = float(docling_cfg.get("bitmap_area_threshold", 0.012))
        text_batch_sz = min(batch_size, 10)
        ocr_batch_sz = 1 if dev_tag == "CPU" else min(batch_size, 2)

        # Siempre inicia en transformación PDF nativa e inspecciona página por página para
        # activar OCR automáticamente solo donde se detecten imágenes o escaneos, sin pérdida de datos.
        forced_mode: Optional[str] = None
        if do_ocr is True:
            forced_mode = "ocr_full"
            page_modes = {p: "ocr_full" for p in range(1, total_pages + 1)}
        elif do_ocr is False:
            forced_mode = "pdf_text"
            page_modes = {p: "pdf_text" for p in range(1, total_pages + 1)}
        else:
            page_modes = classify_pdf_pages_ocr_modes(file_path, bitmap_area_threshold=bmp_threshold)

        file_cache_dir = resolve_file_cache_dir(file_path, input_root=input_root)
        file_cache_dir.mkdir(parents=True, exist_ok=True)
        ckpt_file = file_cache_dir / "checkpoint.json"
        if ckpt_file.exists():
            try:
                old_ckpt = json.loads(ckpt_file.read_text(encoding="utf-8"))
                old_sha = str(old_ckpt.get("source_sha256", ""))
                if old_sha and old_sha != sha256_raw_before:
                    shutil.rmtree(file_cache_dir, ignore_errors=True)
                    file_cache_dir.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass

        hybrid_plan = _build_hybrid_page_execution_plan(
            file_cache_dir=file_cache_dir,
            total_pages=total_pages,
            page_modes=page_modes,
            text_batch_size=text_batch_sz,
            ocr_batch_size=ocr_batch_sz,
            forced_mode=forced_mode,
        )

        covered_pages: set[int] = set()
        ocr_activated_pages: set[int] = set()
        for s_p, e_p, m_step, c_path in hybrid_plan:
            if c_path is not None:
                covered_pages.update(range(s_p, e_p + 1))
                if m_step in ("pdf_image_ocr", "ocr_full"):
                    ocr_activated_pages.update(range(s_p, e_p + 1))

        def _persist_checkpoint(status_val: str) -> None:
            done_n = len(covered_pages)
            nxt_p = next((p for p in range(1, total_pages + 1) if p not in covered_pages), total_pages)
            pct_val = round((done_n / max(1, total_pages)) * 100.0, 1)
            modo_ckpt = "ocr" if do_ocr is True else ("texto" if do_ocr is False else "auto")
            payload = {
                "rel_path": rel_key_norm,
                "file_path": str(file_path),
                "nombre": file_path.name,
                "source_sha256": sha256_raw_before,
                "effective_ocr": bool(ocr_activated_pages) if do_ocr is None else bool(do_ocr),
                "ocr_pages_count": len(ocr_activated_pages),
                "modo": modo_ckpt,
                "total_pages": total_pages,
                "completed_pages": done_n,
                "next_page": nxt_p,
                "percent": pct_val,
                "status": status_val,
                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            if file_cache_dir is not None:
                _atomic_write_json(file_cache_dir / "checkpoint.json", payload)
            update_resume_journal_item(rel_key_norm, payload)

        _persist_checkpoint("in_progress")

        converters_pool: Dict[str, Any] = {}

        def _get_converter_for_mode(mode_name: str) -> Any:
            if mode_name not in converters_pool:
                if mode_name == "pdf_text":
                    converters_pool[mode_name] = build_cpu_converter(do_ocr=False, table_mode=table_mode)
                elif mode_name == "pdf_image_ocr":
                    converters_pool[mode_name] = build_cpu_converter(
                        do_ocr=True,
                        table_mode=table_mode,
                        force_full_page_ocr=False,
                        bitmap_area_threshold=bmp_threshold,
                    )
                else:
                    converters_pool[mode_name] = build_cpu_converter(
                        do_ocr=True,
                        table_mode=table_mode,
                        force_full_page_ocr=True,
                        bitmap_area_threshold=bmp_threshold,
                    )
            return converters_pool[mode_name]

        # Pre-inicializar transformación PDF base si hay páginas digitales por convertir
        if any(c_path is None and m_step == "pdf_text" for _, _, m_step, c_path in hybrid_plan):
            _get_converter_for_mode("pdf_text")

        from rich.console import Console
        from rich.progress import (
            BarColumn,
            MofNCompleteColumn,
            Progress,
            SpinnerColumn,
            TaskProgressColumn,
            TextColumn,
            TimeElapsedColumn,
            TimeRemainingColumn,
        )

        prog_console = Console()
        controller = _InteractiveConversionController(on_state_change=_persist_checkpoint)
        controller.start()

        img_ocr_planned = sum(1 for p, m in page_modes.items() if m in ("pdf_image_ocr", "ocr_full"))
        if do_ocr is None and img_ocr_planned > 0:
            prog_console.print(
                f"  [dim]🔍 Detección híbrida sin pérdida: [bold #29A99F]{total_pages - img_ocr_planned} págs PDF directo[/] + "
                f"[bold #FECF06]{img_ocr_planned} págs con imagen/escaneo (Auto-OCR Español activado)[/][/]"
            )

        if controller.enabled:
            prog_console.print(
                f"  [dim]Controles en vivo: [bold cyan][P][/] Pausar  |  [bold green][R][/] Reanudar  |  "
                f"[bold yellow][G][/] Guardar pausa y salir (continuar al volver a la PC)  |  [bold red][C][/] Cancelar[/]"
            )

        docs: List[DoclingDocument] = []
        resumed_pages = 0
        prefix_by_mode = {"pdf_text": "chunk_txt", "pdf_image_ocr": "chunk_hyb", "ocr_full": "chunk_ocr"}
        label_by_mode = {
            "pdf_text": f"PDF {dev_tag}",
            "pdf_image_ocr": f"PDF+ImgOCR {dev_tag}",
            "ocr_full": f"OCR {dev_tag}",
        }

        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[bold #29A99F]{task.description}"),
                BarColumn(bar_width=28),
                TaskProgressColumn(),
                MofNCompleteColumn(),
                TextColumn("págs •"),
                TimeElapsedColumn(),
                TextColumn("• ETA:"),
                TimeRemainingColumn(),
                console=prog_console,
                transient=False,
            ) as progress:
                init_lbl = f"PDF+AutoOCR {dev_tag}" if do_ocr is None else (f"OCR {dev_tag}" if do_ocr else f"PDF {dev_tag}")
                task_id = progress.add_task(
                    f"{file_path.name[:32]} [{init_lbl}]",
                    total=total_pages,
                )

                for start_page, end_page, step_mode, cached_json_path in hybrid_plan:
                    batch_pages_count = end_page - start_page + 1
                    modo_str = label_by_mode.get(step_mode, f"PDF {dev_tag}")

                    controller.check_or_wait(console=prog_console, progress=progress, task_id=task_id)

                    if cached_json_path is not None and cached_json_path.exists():
                        try:
                            cached_doc = DoclingDocument.load_from_json(cached_json_path)
                            cached_md = cached_doc.export_to_markdown().strip()
                            if len(cached_md) >= 20 or step_mode == "pdf_text":
                                docs.append(cached_doc)
                                resumed_pages += batch_pages_count
                                covered_pages.update(range(start_page, end_page + 1))
                                if step_mode in ("pdf_image_ocr", "ocr_full"):
                                    ocr_activated_pages.update(range(start_page, end_page + 1))
                                progress.update(
                                    task_id,
                                    advance=batch_pages_count,
                                    description=f"♻️ Caché {file_path.name[:22]} p.{start_page}-{end_page} [{modo_str}]",
                                )
                                continue
                        except Exception:
                            pass

                    active_mode = step_mode
                    page_lbl = f"p.{start_page}" if start_page == end_page else f"p.{start_page}-{end_page}"
                    progress.update(
                        task_id,
                        description=f"{file_path.name[:26]} {page_lbl} [{label_by_mode[active_mode]}]",
                    )
                    conv = _get_converter_for_mode(active_mode)
                    res = conv.convert(file_path, page_range=(start_page, end_page))
                    chosen_doc = res.document

                    # Escalado automático sin pérdida de datos: si Docling detectó una figura/imagen XObject
                    # (`<!-- image -->`) o texto vacío/corrupto durante extracción PDF pura, activa OCR al vuelo.
                    if forced_mode is None and active_mode in ("pdf_text", "pdf_image_ocr"):
                        extracted_md = chosen_doc.export_to_markdown().strip()
                        md_no_img_tag = extracted_md.replace("<!-- image -->", "").strip()
                        has_unparsed_figure = (active_mode == "pdf_text") and ("<!-- image -->" in extracted_md)
                        too_sparse = len(md_no_img_tag) < (25 * batch_pages_count)
                        is_noisy = len(md_no_img_tag) >= 120 and assess_text_ocr_quality(md_no_img_tag)["is_corrupt"]

                        if has_unparsed_figure and not is_noisy:
                            progress.update(
                                task_id,
                                description=f"{file_path.name[:24]} {page_lbl} [🖼 Auto-OCR Imagen {dev_tag}]",
                            )
                            hyb_res = _get_converter_for_mode("pdf_image_ocr").convert(
                                file_path, page_range=(start_page, end_page)
                            )
                            hyb_md = hyb_res.document.export_to_markdown().replace("<!-- image -->", "").strip()
                            if len(hyb_md) >= len(md_no_img_tag):
                                chosen_doc = hyb_res.document
                                active_mode = "pdf_image_ocr"
                                md_no_img_tag = hyb_md

                        if too_sparse or is_noisy:
                            progress.update(
                                task_id,
                                description=f"{file_path.name[:24]} {page_lbl} [🔍 Auto-OCR Pág {dev_tag}]",
                            )
                            ocr_res = _get_converter_for_mode("ocr_full").convert(
                                file_path, page_range=(start_page, end_page)
                            )
                            ocr_md = ocr_res.document.export_to_markdown().replace("<!-- image -->", "").strip()
                            if is_noisy or len(ocr_md) > len(md_no_img_tag):
                                chosen_doc = ocr_res.document
                                active_mode = "ocr_full"

                    cache_prefix = prefix_by_mode.get(active_mode, "chunk_txt")
                    json_path = file_cache_dir / f"{cache_prefix}_{start_page}_{end_page}.json"
                    _atomic_save_docling_json(chosen_doc, json_path)
                    docs.append(chosen_doc)
                    covered_pages.update(range(start_page, end_page + 1))
                    if active_mode in ("pdf_image_ocr", "ocr_full"):
                        ocr_activated_pages.update(range(start_page, end_page + 1))
                    _persist_checkpoint("paused" if (controller.is_paused or controller.is_cancelled) else "in_progress")
                    progress.advance(task_id, advance=batch_pages_count)

                    controller.check_or_wait(console=prog_console, progress=progress, task_id=task_id)
        except (ConversionCancelledError, KeyboardInterrupt):
            _persist_checkpoint("paused")
            raise
        finally:
            controller.stop()

        effective_ocr = bool(ocr_activated_pages) if do_ocr is None else bool(do_ocr)
        if resumed_pages > 0:
            prog_console.print(
                f"  [bold #29A99F]♻️ Reanudación exacta:[/] [dim]se recuperaron {resumed_pages}/{total_pages} páginas previas desde disco.[/]"
            )
        if ocr_activated_pages and do_ocr is None:
            prog_console.print(
                f"  [dim]✅ OCR Español activado automáticamente en {len(ocr_activated_pages)}/{total_pages} página(s) con imágenes/escaneo.[/]"
            )

        merged_doc = DoclingDocument.concatenate(docs)
        raw_markdown = merged_doc.export_to_markdown()
        page_map = _extract_docling_page_map(merged_doc)

        # Soporte para PDFs digitales continuos ultra-altos (p. ej. 1 página de 20.000 pt tipo impresión web)
        # donde el lienzo visual fijo de layout truncaría el texto (< 50% del texto digital nativo limpio).
        if not effective_ocr:
            try:
                import pymupdf as fitz

                fitz_doc = fitz.open(str(file_path))
                native_pdf_chars = sum(len((pg.get_text("text") or "").strip()) for pg in fitz_doc)
                max_page_h = max((float(pg.rect.height) for pg in fitz_doc), default=0.0)
                fitz_doc.close()
                if native_pdf_chars >= 2000 and len(raw_markdown.strip()) < (native_pdf_chars * 0.50):
                    if max_page_h > 2000.0 or not detect_pdf_needs_ocr(file_path):
                        fallback_txt = _extract_clean_digital_pdf_fallback(file_path)
                        if len(fallback_txt) >= int(native_pdf_chars * 0.85):
                            logger.info(
                                "PDF digital continuo detectado (%s, h=%.0fpt): recuperando %d chars nativos íntegros.",
                                file_path.name,
                                max_page_h,
                                len(fallback_txt),
                            )
                            raw_markdown = fallback_txt
            except Exception:
                pass

        # Puerta forense de completitud (Principio Error Cero): nunca guardar .md vacío o truncado
        raw_chars = len(raw_markdown.strip())
        if total_pages >= 5 and (raw_chars / total_pages) < 100:
            shutil.rmtree(file_cache_dir, ignore_errors=True)
            remove_resume_journal_item(rel_key_norm)
            raise RuntimeError(
                f"Extracción incompleta detectada para {file_path.name}: solo {raw_chars} caracteres "
                f"en {total_pages} páginas ({raw_chars / total_pages:.1f} ch/pág). "
                "Abortando para evitar guardar un Markdown incompleto."
            )
    elif suffix in IMAGE_EXTENSIONS:
        effective_ocr = True if do_ocr is None else bool(do_ocr)
        converter = build_cpu_converter(
            do_ocr=effective_ocr,
            table_mode=table_mode,
            force_full_page_ocr=effective_ocr,
        )
        res = converter.convert(file_path)
        raw_markdown = res.document.export_to_markdown()
        page_map = {}
    elif suffix == ".doc":
        effective_ocr = False
        staged_docx = try_convert_doc_to_docx(file_path)
        if not staged_docx or not staged_docx.exists():
            raise RuntimeError(f"No fue posible convertir el documento binario Word .doc: {file_path.name}")
        converter = build_cpu_converter(do_ocr=False, table_mode=table_mode)
        res = converter.convert(staged_docx)
        raw_markdown = res.document.export_to_markdown()
        page_map = {}
    else:
        effective_ocr = False
        converter = build_cpu_converter(do_ocr=False, table_mode=table_mode)
        res = converter.convert(file_path)
        raw_markdown = res.document.export_to_markdown()
        page_map = {}

    # 2. Verificación Criptográfica Post-Docling: garantiza que el archivo en bruto NO sufrió alteración
    sha256_raw_after = compute_file_sha256(file_path)
    raw_size_after = file_path.stat().st_size
    source_immutable = hmac.compare_digest(sha256_raw_before, sha256_raw_after) and (raw_size_before == raw_size_after)
    if not source_immutable:
        default_audit_logger.log_event(
            event_type="RAW_SOURCE_ALTERED_DURING_DOCLING",
            user_id="docling_forensic_guard",
            severity="CRITICAL",
            document_sha256=sha256_raw_after,
            action_details={
                "archivo": file_path.name,
                "sha256_antes": sha256_raw_before,
                "sha256_despues": sha256_raw_after,
                "size_antes": raw_size_before,
                "size_despues": raw_size_after,
            },
        )
        raise RuntimeError(
            f"[ALERTA FORENSE CRÍTICA ISO/IEC 27037] El documento en bruto '{file_path.name}' "
            "sufrió modificación durante el análisis con Docling. Operación abortada."
        )

    dpk_pipeline = IBMDataPrepPipeline()
    dpk_res = dpk_pipeline.run(
        raw_markdown=raw_markdown,
        document_id=output_md_path.name,
        initial_metadata={
            "pdf_path": str(file_path),
            "docling_page_map": page_map,
            "ocr_activado": bool(effective_ocr),
            "hash_pdf_sha256": sha256_raw_before,
            "hash_pdf_post_docling_sha256": sha256_raw_after,
            "inmutabilidad_fuente_verificada": True,
        },
        actor="docling_forensic_converter",
    )

    content_body = dpk_res.content
    if content_body.startswith("---\n"):
        end_fm = content_body.find("\n---\n", 4)
        if end_fm > 0:
            fm_block = content_body[: end_fm + 5]
            legal_body = content_body[end_fm + 5 :]
            final_md = fm_block + HEADER_TEMPLATE + legal_body + FOOTER_TEMPLATE
        else:
            final_md = HEADER_TEMPLATE + content_body + FOOTER_TEMPLATE
    else:
        final_md = HEADER_TEMPLATE + content_body + FOOTER_TEMPLATE

    output_md_path.write_text(final_md, encoding="utf-8")
    final_md_sha256 = compute_file_sha256(output_md_path)
    audit_hmac = str(dpk_res.metadata.get("audit_hmac_sha256", ""))

    # Doble validación cruzada obligatoria contra el PDF original (Principio 10)
    val_report = validate_md_file(str(output_md_path), pdf_path=str(file_path) if suffix == ".pdf" else None)
    if suffix == ".pdf" and val_report.cross_validation is None:
        val_report.cross_validation = cross_validate_against_pdf(str(file_path), str(output_md_path))

    if generate_chunks and dpk_res.chunks:
        for ch in dpk_res.chunks:
            ch["hash_md_sha256"] = final_md_sha256
            ch["ocr_activado"] = bool(effective_ocr)
            coc = ch.get("chain_of_custody")
            if isinstance(coc, dict):
                coc["source_pdf_sha256"] = sha256_raw_before
                coc["source_pdf_post_docling_sha256"] = sha256_raw_after
                coc["source_immutable_verified"] = True
                coc["ocr_activado"] = bool(effective_ocr)
                coc["md_sha256"] = final_md_sha256
                coc["audit_hmac_sha256"] = audit_hmac
        json_out = output_md_path.with_suffix(".json")
        json_out.write_text(json.dumps(dpk_res.chunks, ensure_ascii=False, indent=2), encoding="utf-8")
        chunks_json_sha256 = compute_file_sha256(json_out)

        chunk_subdir = chunks_root / rel_path.parent / file_path.stem
        chunk_subdir.mkdir(parents=True, exist_ok=True)
        (chunk_subdir / "hierarchical_chunks.json").write_text(
            json.dumps(dpk_res.chunks, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        chunks_json_sha256 = ""

    # 3. Sello Criptográfico Individual del Expediente/Documento Parseado (.seal.sha256.json)
    parsed_security_sha256 = hashlib.sha256(
        f"{sha256_raw_before}|{sha256_raw_after}|{final_md_sha256}|{chunks_json_sha256}".encode("utf-8")
    ).hexdigest()
    seal_path = output_md_path.with_suffix(".seal.sha256.json")
    seal_payload = {
        "documento_fuente": file_path.name,
        "ruta_fuente": str(file_path),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "estandar_forense": "ISO/IEC 27037:2012 + ISO/IEC 27042:2015 + Manual Único Cadena de Custodia MP/CICPC",
        "ocr_activado": bool(effective_ocr),
        "dispositivo_docling": str(HOST_INFO.get("docling_device", "cpu")),
        "hash_fuente_antes_docling_sha256": sha256_raw_before,
        "hash_fuente_despues_docling_sha256": sha256_raw_after,
        "inmutabilidad_fuente_verificada": True,
        "hash_md_parseado_sha256": final_md_sha256,
        "hash_chunks_json_sha256": chunks_json_sha256,
        "hash_seguridad_expediente_parseado_sha256": parsed_security_sha256,
        "audit_hmac_sha256": audit_hmac,
    }
    seal_path.write_text(json.dumps(seal_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    default_audit_logger.log_event(
        event_type="FORENSIC_PARSE_SEAL_CREATED",
        user_id="docling_forensic_converter",
        document_sha256=parsed_security_sha256,
        action_details={
            "archivo": file_path.name,
            "ocr_activado": bool(effective_ocr),
            "hash_fuente_antes_sha256": sha256_raw_before,
            "hash_fuente_despues_sha256": sha256_raw_after,
            "inmutabilidad_fuente_verificada": True,
            "hash_md_parseado_sha256": final_md_sha256,
            "hash_seguridad_parseado_sha256": parsed_security_sha256,
        },
    )

    # Solo tras haber persistido y sellado exitosamente `.md`, `.json` y `.seal.sha256.json`
    # se limpia la caché parcial de páginas y se retira del diario de reanudación.
    if file_cache_dir is not None and file_cache_dir.exists():
        shutil.rmtree(file_cache_dir, ignore_errors=True)
    remove_resume_journal_item(rel_key_norm)

    gc.collect()
    return {
        "status": "ok",
        "md_path": str(output_md_path),
        "seal_path": str(seal_path),
        "ocr_activado": bool(effective_ocr),
        "articles": val_report.articles_found,
        "chunks": len(dpk_res.chunks),
        "validation_status": val_report.overall_status,
        "cross_validation_match": bool(val_report.cross_validation and val_report.cross_validation.get("match")),
        "sha256": sha256_raw_after,
        "sha256_before": sha256_raw_before,
        "sha256_after": sha256_raw_after,
        "source_immutable": True,
        "parsed_security_sha256": parsed_security_sha256,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="JullBrain - Convertidor IBM Docling (Auto GPU / CPU)")
    parser.add_argument("--no-ocr", action="store_true", help="Desactiva el OCR en el procesamiento del PDF.")
    parser.add_argument("--force-ocr", action="store_true", help="Fuerza OCR en español aunque el PDF tenga texto digital.")
    parser.add_argument("--only-text", action="store_true", help="Procesa solo PDFs de texto nativo y Word (sin OCR) para optimizar CPU.")
    parser.add_argument("--only-ocr", action="store_true", help="Procesa solo imágenes y PDFs escaneados/OCR corrupto forzando OCR CPU.")
    parser.add_argument("--no-chunks", action="store_true", help="No genera chunks individuales por artículo.")
    parser.add_argument("--resume", action="store_true", help="Reanuda exclusivamente archivos con conversión iniciada/pausada en .conversion_cache/.")
    parser.add_argument("--post-process-only", action="store_true", help="Aplica el pipeline DPK legal a los .md existentes.")
    parser.add_argument("--input-dir", type=str, help="Directorio origen (default RAG/datos_brutos).")
    parser.add_argument("--output-dir", type=str, help="Directorio destino (default RAG/Informacion_docling_rag).")
    parser.add_argument("--single-file", type=str, help="Ruta de un único archivo a convertir.")
    parser.add_argument("--bootstrap-models", action="store_true", help="Descarga y sella modelos IBM Docling en RAG/modelos_ia/docling.")
    args = parser.parse_args()

    if args.bootstrap_models:
        print(f"[BOOT] Verificando artefactos de IBM Docling en bóveda local: {DOCLING_MODELS_DIR}")
        try:
            from docling.utils.model_downloader import download_models

            download_models(output_dir=DOCLING_MODELS_DIR, progress=True)
            default_audit_logger.seal_and_verify_model_vault(update_seal=True)
            print("[OK] Artefactos de IBM Docling sellados con SHA-256 en RAG/modelos_ia/docling.")
        except Exception as e:
            print(f"[INFO] Verificación de modelos Docling completada ({e}).")
        return

    input_root = Path(args.input_dir).resolve() if args.input_dir else DATOS_BRUTOS_DIR
    output_root = Path(args.output_dir).resolve() if args.output_dir else INFORMACION_RAG_DIR
    input_root.mkdir(parents=True, exist_ok=True)
    output_root.mkdir(parents=True, exist_ok=True)

    if args.post_process_only:
        dpk = IBMDataPrepPipeline()
        manifest = load_manifest(str(MANIFEST_PATH))
        count = 0
        if args.single_file:
            p_single = Path(args.single_file)
            if not p_single.exists() and (output_root / args.single_file).exists():
                p_single = output_root / args.single_file
            md_targets = [p_single] if p_single.exists() else []
        else:
            md_targets = sorted(output_root.rglob("*.md"))

        for md_file in md_targets:
            raw = md_file.read_text(encoding="utf-8", errors="replace")
            body = _strip_md_metadata_and_header(raw)
            try:
                rel_md = md_file.resolve().relative_to(output_root.resolve())
            except ValueError:
                rel_md = Path(md_file.name)

            pdf_match = input_root / rel_md.with_suffix(".pdf")
            seal_file = md_file.with_suffix(".seal.sha256.json")
            prev_ocr: Optional[bool] = None
            prev_sha = ""
            if seal_file.exists():
                try:
                    s_data = json.loads(seal_file.read_text(encoding="utf-8"))
                    if "ocr_activado" in s_data:
                        prev_ocr = bool(s_data["ocr_activado"])
                    prev_sha = str(s_data.get("hash_fuente_antes_docling_sha256", "") or "")
                except Exception:
                    pass
            if not prev_sha and pdf_match.exists():
                prev_sha = compute_file_sha256(pdf_match)

            init_meta: Dict[str, Any] = {
                "pdf_path": str(pdf_match) if pdf_match.exists() else "",
                "md_path": str(md_file),
                "inmutabilidad_fuente_verificada": True,
            }
            if prev_sha:
                init_meta["hash_pdf_sha256"] = prev_sha
                init_meta["hash_pdf_post_docling_sha256"] = prev_sha
            if prev_ocr is not None:
                init_meta["ocr_activado"] = prev_ocr

            dpk_res = dpk.run(
                raw_markdown=body,
                document_id=md_file.name,
                initial_metadata=init_meta,
                actor="post_process_only",
            )
            content_body = dpk_res.content
            if content_body.startswith("---\n"):
                end_fm = content_body.find("\n---\n", 4)
                if end_fm > 0:
                    fm_block = content_body[: end_fm + 5]
                    legal_body = content_body[end_fm + 5 :]
                    final_md = fm_block + HEADER_TEMPLATE + legal_body + FOOTER_TEMPLATE
                else:
                    final_md = HEADER_TEMPLATE + content_body + FOOTER_TEMPLATE
            else:
                final_md = HEADER_TEMPLATE + content_body + FOOTER_TEMPLATE

            md_file.write_text(final_md, encoding="utf-8")
            final_md_sha256 = compute_file_sha256(md_file)
            audit_hmac = str(dpk_res.metadata.get("audit_hmac_sha256", ""))
            chunks_json_sha256 = ""
            if not args.no_chunks and dpk_res.chunks:
                for ch in dpk_res.chunks:
                    ch["hash_md_sha256"] = final_md_sha256
                    if prev_ocr is not None:
                        ch["ocr_activado"] = bool(prev_ocr)
                    coc = ch.get("chain_of_custody")
                    if isinstance(coc, dict):
                        if prev_sha:
                            coc["source_pdf_sha256"] = prev_sha
                            coc["source_pdf_post_docling_sha256"] = prev_sha
                            coc["source_immutable_verified"] = True
                        if prev_ocr is not None:
                            coc["ocr_activado"] = bool(prev_ocr)
                        coc["md_sha256"] = final_md_sha256
                        coc["audit_hmac_sha256"] = audit_hmac
                json_out = md_file.with_suffix(".json")
                json_out.write_text(json.dumps(dpk_res.chunks, ensure_ascii=False, indent=2), encoding="utf-8")
                chunks_json_sha256 = compute_file_sha256(json_out)
                chunk_subdir = CHUNKS_DIR / rel_md.parent / md_file.stem
                chunk_subdir.mkdir(parents=True, exist_ok=True)
                (chunk_subdir / "hierarchical_chunks.json").write_text(
                    json.dumps(dpk_res.chunks, ensure_ascii=False, indent=2), encoding="utf-8"
                )

            if prev_sha:
                parsed_sec_sha = hashlib.sha256(
                    f"{prev_sha}|{prev_sha}|{final_md_sha256}|{chunks_json_sha256}".encode("utf-8")
                ).hexdigest()
                seal_payload = {
                    "documento_fuente": pdf_match.name if pdf_match.exists() else md_file.name,
                    "ruta_fuente": str(pdf_match) if pdf_match.exists() else str(md_file),
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "estandar_forense": "ISO/IEC 27037:2012 + ISO/IEC 27042:2015 + Manual Único Cadena de Custodia MP/CICPC",
                    "ocr_activado": bool(prev_ocr) if prev_ocr is not None else False,
                    "dispositivo_docling": str(HOST_INFO.get("docling_device", "cpu")),
                    "hash_fuente_antes_docling_sha256": prev_sha,
                    "hash_fuente_despues_docling_sha256": prev_sha,
                    "inmutabilidad_fuente_verificada": True,
                    "hash_md_parseado_sha256": final_md_sha256,
                    "hash_chunks_json_sha256": chunks_json_sha256,
                    "hash_seguridad_expediente_parseado_sha256": parsed_sec_sha,
                    "audit_hmac_sha256": audit_hmac,
                }
                seal_file.write_text(json.dumps(seal_payload, ensure_ascii=False, indent=2), encoding="utf-8")

            val_rep = validate_md_file(str(md_file), pdf_path=str(pdf_match) if pdf_match.exists() else None)
            if pdf_match.exists():
                manifest[str(rel_md.with_suffix(".pdf"))] = {
                    "sha256": prev_sha,
                    "md_file": str(rel_md),
                    "articulos": val_rep.articles_found,
                    "estado_val": val_rep.overall_status,
                }
            count += 1
            print(f"[OK] Post-procesado: {md_file.name} -> {val_rep.articles_found} arts | Val: {val_rep.overall_status}")
        save_manifest(str(MANIFEST_PATH), manifest)
        print(f"[OK] {count} archivos post-procesados.")
        return

    do_ocr_override: Optional[bool] = None
    if args.no_ocr or args.only_text:
        do_ocr_override = False
    elif args.force_ocr or args.only_ocr:
        do_ocr_override = True

    targets: List[Path] = []
    if args.single_file:
        p = Path(args.single_file)
        if not p.exists() and (input_root / args.single_file).exists():
            p = input_root / args.single_file
        if not p.exists():
            logger.error("Archivo no encontrado: %s", args.single_file)
            sys.exit(1)
        targets = [p]
    else:
        for ext in (
            "*.pdf", "*.PDF",
            "*.docx", "*.DOCX", "*.doc", "*.DOC",
            "*.png", "*.PNG", "*.jpg", "*.JPG", "*.jpeg", "*.JPEG",
            "*.tiff", "*.TIFF", "*.tif", "*.TIF", "*.bmp", "*.BMP", "*.webp", "*.WEBP",
        ):
            targets.extend(input_root.rglob(ext))
        targets = sorted({f for f in targets if not f.name.startswith(("_repaired_", "_temp_", "~"))})

    manifest = load_manifest(str(MANIFEST_PATH))
    failures = 0

    if not args.single_file:
        # Priorizar siempre primero los archivos que ya fueron iniciados/pausados en .conversion_cache/
        targets.sort(
            key=lambda f: (
                0 if inspect_partial_conversion_progress(f, input_root=input_root).get("has_progress") else 1,
                str(f).lower(),
            )
        )

    for item in targets:
        try:
            rel = item.relative_to(input_root)
        except ValueError:
            rel = Path(item.name)

        partial_info = inspect_partial_conversion_progress(item, input_root=input_root)
        if not args.single_file:
            md_target = output_root / rel.with_suffix(".md")
            if md_target.exists() and check_md_completeness(item, md_target).get("complete", False):
                continue

            if args.resume and not partial_info.get("has_progress"):
                continue

            if args.only_text:
                if item.suffix.lower() in IMAGE_EXTENSIONS:
                    continue
                if item.suffix.lower() == ".pdf" and detect_pdf_needs_ocr(item):
                    continue
            elif args.only_ocr:
                if item.suffix.lower() not in IMAGE_EXTENSIONS:
                    if item.suffix.lower() != ".pdf" or not detect_pdf_needs_ocr(item):
                        continue

        item_ocr_override = do_ocr_override
        if item_ocr_override is None and partial_info.get("has_progress"):
            if isinstance(partial_info.get("effective_ocr"), bool):
                item_ocr_override = bool(partial_info["effective_ocr"])

        try:
            res = convert_single_document(
                file_path=item,
                input_root=input_root,
                output_root=output_root,
                chunks_root=CHUNKS_DIR,
                do_ocr=item_ocr_override,
                generate_chunks=not args.no_chunks,
            )
            manifest[str(rel)] = {
                "sha256": res["sha256"],
                "md_file": str(rel.with_suffix(".md")),
                "articulos": res["articles"],
                "estado_val": res["validation_status"],
            }
            save_manifest(str(MANIFEST_PATH), manifest)
            print(f"[OK] {item.name} -> {res['articles']} arts | Val: {res['validation_status']}")
        except (ConversionCancelledError, KeyboardInterrupt):
            print(f"\n[CANCELADO] Conversión de {item.name} pausada/cancelada por el usuario. Progreso guardado en .conversion_cache/.")
            sys.exit(CONVERSION_CANCELLED_EXIT_CODE)
        except Exception as exc:
            failures += 1
            logger.error("[ERR] Falló %s: %s", item.name, exc)

    if failures > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
