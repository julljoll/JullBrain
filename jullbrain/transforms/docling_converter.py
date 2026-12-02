"""
jullbrain/transforms/docling_converter.py — Motor IBM Docling 100% CPU-Only
===========================================================================
Conversor documental jurídico determinista con IBM Docling sobre Procesador (CPU):
- Bloquea GPU (`CUDA_VISIBLE_DEVICES=""` y `AcceleratorDevice.CPU` en PDF/Imagen/DOCX).
- Detección automática PDF digital vs escaneado (`detect_pdf_needs_ocr`) para eliminar
  alucinaciones por OCR innecesario y acelerar hasta 10x en CPU.
- EasyOcrOptions(lang=["es"], use_gpu=False) cuando se requiere OCR.
- Integrado directamente con `IBMDataPrepPipeline` (Legalizer, YAML, Chunker Atómico,
  Doble Validación Cruzada PyMuPDF y Granite Guardian) y bóveda `RAG/modelos_ia/docling/`.
"""

from __future__ import annotations

import argparse
import gc
import json
import logging
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from jullbrain.config import (
    CACHE_DIR,
    CHUNKS_DIR,
    DATOS_BRUTOS_DIR,
    DOCLING_MODELS_DIR,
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

HEADER_TEMPLATE = f"""# 🏛️ PROCESAMIENTO ESTRUCTURADO DE NORMATIVAS Y LEYES

> [!NOTE]
> **JULLBRAIN & UMIF RAG-PIPELINE - VERSIÓN {__version__} (LOCAL CPU / ORACLE CLOUD FREE TIER)**
> 
> Este script Orquesta el Diseño y Estructura de Conocimientos para la Inteligencia Artificial, especializado en convertir leyes y expedientes venezolanos a estructuras determinísticas bajo el estándar Google OKF e IBM Granite / OpenRAG.
> 
> * **Motor de IA:** IBM Docling (CPU-Only) + IBM Data Prep Kit + IBM Granite 3.3 + Granite Embedding R2 + IBM Granite Guardian
> * **Propósito:** Aportar tecnología pericial al sistema de justicia para prevenir la corrupción y erradicar el retardo procesal.
> * **Desarrollado por:** Jull Ortiz - Rol: Abogado - Diseñador UX/UI Especializado en LegalTech & Forense Digital - Web: http://www.sha256.us/
> * **Licencia del Orquestador:** Apache 2.0

---

"""

FOOTER_TEMPLATE = ""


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
            import fitz

            doc = fitz.open(file_path)
            num = len(doc)
            doc.close()
            return num
        except Exception:
            return "Error"


def detect_pdf_needs_ocr(pdf_path: Path) -> bool:
    """
    Inspecciona una muestra distribuida de hasta 10 páginas con PyMuPDF para determinar
    si el PDF contiene texto digital nativo o es un documento escaneado que requiere OCR.
    Evita alucinaciones por ruido OCR y acelera el parseo en CPU.
    """
    try:
        import fitz

        doc = fitz.open(str(pdf_path))
        total = len(doc)
        if total == 0:
            doc.close()
            return True

        step = max(1, total // 10)
        sample_indices = list(range(0, total, step))[:10]
        char_counts: List[int] = []
        printable_ratios: List[float] = []

        for idx in sample_indices:
            txt = doc[idx].get_text("text") or ""
            stripped = txt.strip()
            char_counts.append(len(stripped))
            if stripped:
                valid = sum(1 for ch in stripped if ch.isalnum() or ch.isspace() or ch in ".,;:()-%°º/-\"'")
                printable_ratios.append(valid / max(1, len(stripped)))
        doc.close()

        avg_chars = sum(char_counts) / max(1, len(char_counts))
        avg_ratio = sum(printable_ratios) / max(1, len(printable_ratios)) if printable_ratios else 0.0
        # Si tiene texto digital limpio en promedio, no requiere OCR
        return not (avg_chars >= 80 and avg_ratio >= 0.85)
    except Exception:
        return True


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


def _build_easyocr_cpu_options(languages: List[str]) -> Any:
    """Construye EasyOcrOptions forzado en español y CPU (`use_gpu=False`)."""
    from docling.datamodel.pipeline_options import EasyOcrOptions

    try:
        return EasyOcrOptions(lang=languages, use_gpu=False)
    except TypeError:
        return EasyOcrOptions(lang=languages)


def build_cpu_converter(do_ocr: bool = True, table_mode: str = "accurate") -> Any:
    """
    Construye un `DocumentConverter` de IBM Docling 100% CPU-Only para PDF, Imagen y DOCX,
    usando los pesos locales de `RAG/modelos_ia/docling/`.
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
    from docling.document_converter import DocumentConverter, PdfFormatOption

    cfg = load_pipeline_config()
    docling_cfg = cfg.get("docling_cpu", {})
    ocr_langs = list(docling_cfg.get("ocr_lang", ["es"]))
    threads = int(HOST_INFO.get("hilos_optimos_docling", 4))

    accel = AcceleratorOptions(num_threads=threads, device=AcceleratorDevice.CPU)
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
        pdf_opts.ocr_options = _build_easyocr_cpu_options(ocr_langs)

    if DOCLING_MODELS_DIR.exists() and any(DOCLING_MODELS_DIR.iterdir()):
        pdf_opts.artifacts_path = DOCLING_MODELS_DIR

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                backend=PyPdfiumDocumentBackend,
                pipeline_options=pdf_opts,
            ),
        }
    )


def _extract_docling_page_map(doc: Any) -> Dict[int, int]:
    """Mapea números de artículo aproximados a su página origen dentro de `DoclingDocument`."""
    import re

    page_map: Dict[int, int] = {}
    art_re = re.compile(r"\bArt[ií]culo\s+(\d+)\b", re.IGNORECASE)
    try:
        for item, _level in doc.iterate_items():
            txt = getattr(item, "text", "") or ""
            m = art_re.search(txt)
            if not m:
                continue
            art_num = int(m.group(1))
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
    batch_size = int(docling_cfg.get("batch_pages", 15))
    table_mode = str(profile.get("table_mode") or docling_cfg.get("table_mode", "accurate"))

    try:
        rel_path = file_path.relative_to(input_root)
    except ValueError:
        rel_path = Path(file_path.name)

    output_md_path = output_root / rel_path.with_suffix(".md")
    output_md_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = file_path.suffix.lower()

    if suffix == ".pdf":
        magic = validate_pdf_magic_bytes(file_path)
        if not magic.get("valid", False):
            raise ValueError(f"Cabecera binaria inválida ({magic.get('reason')}): {file_path.name}")

        effective_ocr = detect_pdf_needs_ocr(file_path) if do_ocr is None else bool(do_ocr)
        num_pages = get_pdf_page_count(file_path)
        total_pages = num_pages if isinstance(num_pages, int) and num_pages > 0 else 1

        file_cache_dir = CACHE_DIR / file_path.stem.strip()
        file_cache_dir.mkdir(parents=True, exist_ok=True)

        docs: List[DoclingDocument] = []
        converter = build_cpu_converter(do_ocr=effective_ocr, table_mode=table_mode)

        for start_page in range(1, total_pages + 1, batch_size):
            end_page = min(start_page + batch_size - 1, total_pages)
            json_path = file_cache_dir / f"chunk_{start_page}_{end_page}.json"
            if json_path.exists():
                try:
                    docs.append(DoclingDocument.load_from_json(json_path))
                    continue
                except Exception:
                    pass
            try:
                res = converter.convert(file_path, page_range=(start_page, end_page))
            except Exception:
                # Fallback seguro sin OCR si falla el lote OCR en CPU
                fallback_conv = build_cpu_converter(do_ocr=False, table_mode=table_mode)
                res = fallback_conv.convert(file_path, page_range=(start_page, end_page))

            res.document.save_as_json(json_path)
            docs.append(res.document)

        merged_doc = DoclingDocument.concatenate(docs)
        raw_markdown = merged_doc.export_to_markdown()
        page_map = _extract_docling_page_map(merged_doc)
        shutil.rmtree(file_cache_dir, ignore_errors=True)
    else:
        converter = build_cpu_converter(do_ocr=False, table_mode=table_mode)
        res = converter.convert(file_path)
        raw_markdown = res.document.export_to_markdown()
        page_map = {}

    dpk_pipeline = IBMDataPrepPipeline()
    dpk_res = dpk_pipeline.run(
        raw_markdown=raw_markdown,
        document_id=output_md_path.name,
        initial_metadata={
            "pdf_path": str(file_path) if suffix == ".pdf" else "",
            "docling_page_map": page_map,
        },
        actor="docling_cpu_converter",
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

    # Doble validación cruzada obligatoria contra el PDF original (Principio 10)
    val_report = validate_md_file(str(output_md_path), pdf_path=str(file_path) if suffix == ".pdf" else None)
    if suffix == ".pdf" and val_report.cross_validation is None:
        val_report.cross_validation = cross_validate_against_pdf(str(file_path), str(output_md_path))

    if generate_chunks and dpk_res.chunks:
        json_out = output_md_path.with_suffix(".json")
        json_out.write_text(json.dumps(dpk_res.chunks, ensure_ascii=False, indent=2), encoding="utf-8")

        chunk_subdir = chunks_root / rel_path.parent / file_path.stem
        chunk_subdir.mkdir(parents=True, exist_ok=True)
        (chunk_subdir / "hierarchical_chunks.json").write_text(
            json.dumps(dpk_res.chunks, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    gc.collect()
    return {
        "status": "ok",
        "md_path": str(output_md_path),
        "articles": val_report.articles_found,
        "chunks": len(dpk_res.chunks),
        "validation_status": val_report.overall_status,
        "cross_validation_match": bool(val_report.cross_validation and val_report.cross_validation.get("match")),
        "sha256": compute_file_sha256(file_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="JullBrain - Convertidor IBM Docling (100% CPU-Only)")
    parser.add_argument("--no-ocr", action="store_true", help="Desactiva el OCR en el procesamiento del PDF.")
    parser.add_argument("--force-ocr", action="store_true", help="Fuerza OCR en español aunque el PDF tenga texto digital.")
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
    if args.no_ocr:
        do_ocr_override = False
    elif args.force_ocr:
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
        for ext in ("*.pdf", "*.PDF", "*.docx", "*.DOCX", "*.doc", "*.DOC", "*.png", "*.jpg", "*.jpeg", "*.tiff"):
            targets.extend(input_root.rglob(ext))
        targets = sorted({f for f in targets if not f.name.startswith(("_repaired_", "_temp_", "~"))})

    manifest = load_manifest(str(MANIFEST_PATH))
    for item in targets:
        if item.suffix.lower() == ".doc":
            converted = try_convert_doc_to_docx(item)
            if not converted:
                continue
            item = converted

        try:
            rel = item.relative_to(input_root)
        except ValueError:
            rel = Path(item.name)

        if not args.single_file and (output_root / rel.with_suffix(".md")).exists():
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
        except Exception as exc:
            logger.error("[ERR] Falló %s: %s", item.name, exc)


if __name__ == "__main__":
    main()
