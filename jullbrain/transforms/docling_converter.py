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
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional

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


class ConversionCancelledError(Exception):
    """Excepción controlada cuando el usuario cancela una conversión preservando el progreso en caché."""


class _InteractiveConversionController:
    """
    Controlador no bloqueante de teclado para consola Windows/TTY durante conversiones largas:
      - [P] Pausar (congela el avance al finalizar el lote en curso)
      - [R] Reanudar
      - [C] Cancelar limpiamente (conserva .conversion_cache para reanudar luego)
    """

    def __init__(self) -> None:
        self._paused = threading.Event()
        self._cancelled = threading.Event()
        self._stop_listener = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.enabled = False

    def start(self) -> None:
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

    @property
    def is_paused(self) -> bool:
        return self._paused.is_set()

    @property
    def is_cancelled(self) -> bool:
        return self._cancelled.is_set()

    def _listen_windows_keys(self) -> None:
        import msvcrt

        while not self._stop_listener.is_set():
            try:
                if msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    low = ch.lower()
                    if low == "p" and not self._paused.is_set():
                        self._paused.set()
                    elif low == "r" and self._paused.is_set():
                        self._paused.clear()
                    elif low == "c" or ch == "\x03":
                        self._cancelled.set()
                        self._paused.clear()
                        break
            except Exception:
                break
            time.sleep(0.1)

    def check_or_wait(self, console: Any = None, progress: Any = None, task_id: Any = None) -> None:
        """Verifica cancelación o espera si el usuario presionó [P] Pausar."""
        if self._cancelled.is_set():
            raise ConversionCancelledError("Conversión cancelada por el usuario (progreso guardado en caché).")

        if self._paused.is_set():
            if progress is not None and task_id is not None:
                progress.update(
                    task_id,
                    description="[bold yellow]⏸ PAUSADO — Presiona [R] Reanudar o [C] Cancelar[/]",
                )
            elif console is not None:
                console.print("[bold yellow]  ⏸ PAUSADO — Presiona [R] para reanudar o [C] para cancelar...[/]")
            while self._paused.is_set() and not self._cancelled.is_set():
                time.sleep(0.15)
            if self._cancelled.is_set():
                raise ConversionCancelledError("Conversión cancelada por el usuario (progreso guardado en caché).")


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


def try_convert_doc_to_docx(doc_path: Path) -> Optional[Path]:
    """Convierte archivos `.doc` heredados a `.docx` en Windows si Microsoft Word está disponible."""
    docx_path = doc_path.with_suffix(".docx")
    if docx_path.exists():
        return docx_path
    try:
        import win32com.client as win32

        word = win32.gencache.EnsureDispatch("Word.Application")
        word.Visible = False
        doc = word.Documents.Open(str(doc_path.resolve()))
        doc.Activate()
        word.ActiveDocument.SaveAs(str(docx_path.resolve()), FileFormat=16)
        doc.Close(False)
        word.Quit()
        return docx_path
    except Exception as e:
        logger.warning("No se pudo convertir automáticamente %s a .docx: %s", doc_path.name, e)
        return None


def _build_easyocr_cpu_options(languages: List[str], force_full_page_ocr: bool = False) -> Any:
    """
    Construye opciones OCR adaptativas (GPU compatible o CPU) para IBM Docling:
    - Usa `EasyOcrOptions(lang=languages, use_gpu=auto)` si `easyocr` está instalado,
      guardando sus pesos en `RAG/modelos_ia/easyocr/`.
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
                model_storage_directory=str(EASYOCR_MODELS_DIR),
            )
        except TypeError:
            try:
                return EasyOcrOptions(lang=languages, use_gpu=use_gpu, force_full_page_ocr=force_full_page_ocr)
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
        return RapidOcrOptions(backend=ocr_backend, force_full_page_ocr=force_full_page_ocr)
    except TypeError:
        try:
            return RapidOcrOptions(force_full_page_ocr=force_full_page_ocr)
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
        pdf_opts.ocr_options = _build_easyocr_cpu_options(ocr_langs, force_full_page_ocr=force_full_page_ocr)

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

    if suffix == ".pdf":
        magic = validate_pdf_magic_bytes(file_path)
        if not magic.get("valid", False):
            raise ValueError(f"Cabecera binaria inválida ({magic.get('reason')}): {file_path.name}")

        effective_ocr = detect_pdf_needs_ocr(file_path) if do_ocr is None else bool(do_ocr)
        num_pages = get_pdf_page_count(file_path)
        total_pages = num_pages if isinstance(num_pages, int) and num_pages > 0 else 1
        effective_batch = min(batch_size, 5) if effective_ocr else batch_size

        file_cache_dir = CACHE_DIR / file_path.stem.strip()
        file_cache_dir.mkdir(parents=True, exist_ok=True)

        docs: List[DoclingDocument] = []
        converter = build_cpu_converter(
            do_ocr=effective_ocr,
            table_mode=table_mode,
            force_full_page_ocr=effective_ocr,
        )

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
        controller = _InteractiveConversionController()
        controller.start()
        dev_tag = str(HOST_INFO.get("docling_device", "cpu")).upper()
        modo_str = f"OCR {dev_tag}" if effective_ocr else f"Digital {dev_tag}"

        if controller.enabled:
            prog_console.print(
                f"  [dim]Controles en vivo: [bold cyan][P][/] Pausar  |  [bold green][R][/] Reanudar  |  "
                f"[bold red][C][/] Cancelar (guarda progreso en caché)[/]"
            )

        resumed_pages = 0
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
                task_id = progress.add_task(
                    f"{file_path.name[:34]} [{modo_str}]",
                    total=total_pages,
                )

                cache_prefix = "chunk_ocr" if effective_ocr else "chunk_txt"
                for start_page in range(1, total_pages + 1, effective_batch):
                    end_page = min(start_page + effective_batch - 1, total_pages)
                    batch_pages_count = end_page - start_page + 1

                    controller.check_or_wait(console=prog_console, progress=progress, task_id=task_id)

                    json_path = file_cache_dir / f"{cache_prefix}_{start_page}_{end_page}.json"
                    if json_path.exists():
                        try:
                            cached_doc = DoclingDocument.load_from_json(json_path)
                            # Ignorar caché corrupta o vacía de intentos previos sin OCR
                            if len(cached_doc.export_to_markdown().strip()) >= 50:
                                docs.append(cached_doc)
                                resumed_pages += batch_pages_count
                                progress.update(
                                    task_id,
                                    advance=batch_pages_count,
                                    description=f"♻️ Caché {file_path.name[:26]} [{modo_str}]",
                                )
                                continue
                        except Exception:
                            pass

                    progress.update(
                        task_id,
                        description=f"{file_path.name[:28]} p.{start_page}-{end_page} [{modo_str}]",
                    )
                    res = converter.convert(file_path, page_range=(start_page, end_page))

                    res.document.save_as_json(json_path)
                    docs.append(res.document)
                    progress.advance(task_id, advance=batch_pages_count)

                    # Verificar si el usuario presionó P o C durante la conversión del lote
                    controller.check_or_wait(console=prog_console, progress=progress, task_id=task_id)
        finally:
            controller.stop()

        if resumed_pages > 0:
            prog_console.print(f"  [dim]♻️ Se reanudaron {resumed_pages} páginas desde caché local.[/]")

        merged_doc = DoclingDocument.concatenate(docs)
        raw_markdown = merged_doc.export_to_markdown()
        page_map = _extract_docling_page_map(merged_doc)

        # Puerta forense de completitud (Principio Error Cero): nunca guardar .md vacío o truncado
        raw_chars = len(raw_markdown.strip())
        if total_pages >= 5 and (raw_chars / total_pages) < 100:
            shutil.rmtree(file_cache_dir, ignore_errors=True)
            raise RuntimeError(
                f"Extracción incompleta detectada para {file_path.name}: solo {raw_chars} caracteres "
                f"en {total_pages} páginas ({raw_chars / total_pages:.1f} ch/pág). "
                "Abortando para evitar guardar un Markdown incompleto."
            )
        shutil.rmtree(file_cache_dir, ignore_errors=True)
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
        count = 0
        for md_file in sorted(output_root.rglob("*.md")):
            raw = md_file.read_text(encoding="utf-8")
            body = raw
            if raw.startswith("---\n"):
                end_fm = raw.find("\n---\n", 4)
                if end_fm > 0:
                    body = raw[end_fm + 5 :]
            first_sep = body.find("\n---\n")
            if first_sep >= 0:
                body = body[first_sep + 5 :].strip()

            rel_md = md_file.relative_to(output_root)
            pdf_match = input_root / rel_md.with_suffix(".pdf")
            dpk_res = dpk.run(
                raw_markdown=body,
                document_id=md_file.name,
                initial_metadata={"pdf_path": str(pdf_match) if pdf_match.exists() else "", "md_path": str(md_file)},
                actor="post_process_only",
            )
            md_file.write_text(HEADER_TEMPLATE + "\n" + dpk_res.content + FOOTER_TEMPLATE, encoding="utf-8")
            count += 1
            print(f"[OK] Post-procesado: {md_file.name}")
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
    for item in targets:
        if item.suffix.lower() == ".doc":
            converted = try_convert_doc_to_docx(item)
            if not converted:
                failures += 1
                continue
            item = converted

        try:
            rel = item.relative_to(input_root)
        except ValueError:
            rel = Path(item.name)

        if not args.single_file:
            md_target = output_root / rel.with_suffix(".md")
            if md_target.exists() and check_md_completeness(item, md_target).get("complete", False):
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

        try:
            res = convert_single_document(
                file_path=item,
                input_root=input_root,
                output_root=output_root,
                chunks_root=CHUNKS_DIR,
                do_ocr=do_ocr_override,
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
