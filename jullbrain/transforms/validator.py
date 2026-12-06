"""
jullbrain/transforms/validator.py — Validador Forense de Integridad (Doble Validación Cruzada)
==============================================================================================
Verifica que los archivos Markdown generados contengan todos los artículos sin saltos,
duplicados ni extracciones corruptas, y realiza doble validación cruzada contra el PDF
original mediante PyMuPDF (`cross_validate_against_pdf`).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from jullbrain.config import INFORMACION_RAG_DIR, load_pipeline_config
from jullbrain.security.guardian_guardrail import default_guardian_guardrail

logger = logging.getLogger("jullbrain.validator")

MAX_SHORT_ARTICLES_WARNING = 5

try:
    from rich import box
    from rich.console import Console
    from rich.table import Table

    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


def _get_thresholds() -> Dict[str, Any]:
    cfg = load_pipeline_config()
    return {
        "min_article_chars": int(cfg.get("min_article_chars", 50)),
        "critical": float(cfg.get("quality_threshold_critical", 0.90)),
        "warning": float(cfg.get("quality_threshold_warning", 0.95)),
        "good": 0.98,
        "excellent": 1.00,
    }


@dataclass
class ValidationReport:
    """Resultado de la validación forense de un documento."""

    filename: str = ""
    articles_found: int = 0
    articles_expected: int = 0
    short_articles: List[int] = field(default_factory=list)
    sequence_gaps: List[List[int]] = field(default_factory=list)
    duplicates: List[int] = field(default_factory=list)
    has_toc: bool = False
    has_frontmatter: bool = False
    overall_status: str = "UNKNOWN"
    cross_validation: Optional[Dict[str, Any]] = None

    @property
    def quality_score(self) -> float:
        if self.articles_found == 0:
            return 0.0
        total_missing = sum(len(gap) for gap in self.sequence_gaps) if isinstance(self.sequence_gaps, list) else 0
        penalties = total_missing + (len(self.duplicates) * 2) + len(self.short_articles)
        return max(0.0, 1.0 - (penalties / self.articles_found))

    def is_ok(self) -> bool:
        return self.overall_status == "OK"

    def summary(self) -> str:
        total_missing = sum(len(gap) for gap in self.sequence_gaps)
        lines = [
            f"[VALIDACION] {self.filename}",
            f"  [{'OK' if self.articles_found > 0 else '!'}]  Articulos detectados : {self.articles_found}",
            f"  [{'OK' if not self.sequence_gaps else '!'}]  Saltos de secuencia  : {total_missing} artículos faltantes",
            f"  [{'OK' if not self.duplicates else '!'}]  Duplicados           : {len(self.duplicates)}",
            f"  [{'OK' if len(self.short_articles) <= MAX_SHORT_ARTICLES_WARNING else '!'}]  Articulos cortos     : {len(self.short_articles)}",
            f"  [{'OK' if self.has_toc else 'i'}]  Tabla de contenido   : {'Si' if self.has_toc else 'No'}",
            f"  [{'OK' if self.has_frontmatter else 'i'}]  YAML Frontmatter     : {'Si' if self.has_frontmatter else 'No'}",
            f"  Score de calidad    : {self.quality_score:.1%}",
            f"  >>> Estado global: {self.overall_status}",
        ]
        if self.cross_validation:
            lines.append(
                f"  Cross-Val PDF vs MD : {'OK' if self.cross_validation.get('match') else 'DISCREPANCIA'} "
                f"(PDF={len(self.cross_validation.get('pdf_articles', []))}, "
                f"MD={len(self.cross_validation.get('md_articles', []))})"
            )
        return "\n".join(lines)


def extract_article_blocks(md_text: str) -> List[Dict[str, Any]]:
    """Extrae bloques de artículos del Markdown estructurado o crudo."""
    articles: List[Dict[str, Any]] = []

    header_pattern = re.compile(
        r"#{4,6}\s+Articulo\s+(\d+)(?:\s*[-—]\s*([^\n]+))?\n(.*?)(?=\n#{2,6}\s+|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    for m in header_pattern.finditer(md_text):
        articles.append({
            "number": int(m.group(1)),
            "hint": (m.group(2) or "").strip(),
            "body": m.group(3).strip(),
            "format": "legalizer",
        })

    if not articles:
        for m in re.finditer(
            r"(?<!\w)Art[ií]culo\s+(\d{1,2}\.\d{3}|\d{1,4})\.\s*(.*?)(?=(?<!\w)Art[ií]culo\s+(?:\d{1,2}\.\d{3}|\d{1,4})\.|\Z)",
            md_text,
            re.IGNORECASE | re.DOTALL,
        ):
            articles.append({
                "number": int(m.group(1).replace(".", "")),
                "hint": "",
                "body": m.group(2).strip(),
                "format": "raw",
            })

    return sorted(articles, key=lambda x: x["number"])


def validate_sequence(articles: List[Dict[str, Any]]) -> tuple[List[Dict[str, Any]], List[int]]:
    """Valida continuidad numérica y duplicados."""
    gaps: List[Dict[str, Any]] = []
    duplicates: List[int] = []
    if not articles:
        return gaps, duplicates

    nums = [a["number"] for a in articles]
    for i in range(1, len(nums)):
        expected = nums[i - 1] + 1
        actual = nums[i]
        if actual > expected:
            gaps.append({"between": (nums[i - 1], actual), "missing": list(range(expected, actual))})
        elif actual == nums[i - 1]:
            duplicates.append(actual)
    return gaps, duplicates


def validate_article_length(articles: List[Dict[str, Any]]) -> List[int]:
    """Detecta artículos cuyo cuerpo es menor al umbral mínimo configurado."""
    min_chars = _get_thresholds()["min_article_chars"]
    return [art["number"] for art in articles if len(art["body"]) < min_chars]


def cross_validate_against_pdf(pdf_path: str, md_path: str) -> Dict[str, Any]:
    """
    Doble validación cruzada (Principio 10): contrasta los artículos extraídos
    directamente del PDF original con PyMuPDF frente al Markdown generado.
    """
    result: Dict[str, Any] = {
        "pdf_articles": [],
        "md_articles": [],
        "missing_in_md": [],
        "extra_in_md": [],
        "match": False,
        "error": None,
    }

    md_file = Path(md_path)
    if not md_file.exists():
        result["error"] = f"Archivo MD no encontrado: {md_path}"
        return result

    md_text = md_file.read_text(encoding="utf-8", errors="replace")
    md_articles = extract_article_blocks(md_text)
    result["md_articles"] = sorted(set(a["number"] for a in md_articles))

    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        result["error"] = f"PDF original no encontrado: {pdf_path}"
        return result

    try:
        import pymupdf as fitz

        doc = fitz.open(str(pdf_file))
        full_text = "\n".join(page.get_text() for page in doc)
        doc.close()

        pdf_art_pattern = re.compile(
            r"(?:^|\n)\s*(?:Art[íi]culo|Art\.?)\s*(?:N[°º\.]\s*)?(\d{1,2}\.\d{3}|\d{1,4})\b",
            re.IGNORECASE,
        )
        result["pdf_articles"] = sorted(
            set(int(m.group(1).replace(".", "")) for m in pdf_art_pattern.finditer(full_text))
        )
    except ImportError:
        result["error"] = "PyMuPDF (fitz) no disponible para validación cruzada"
        return result
    except Exception as e:
        result["error"] = f"Error leyendo PDF: {e}"
        return result

    pdf_set = set(result["pdf_articles"])
    md_set = set(result["md_articles"])
    result["missing_in_md"] = sorted(pdf_set - md_set)
    result["extra_in_md"] = sorted(md_set - pdf_set)
    result["match"] = pdf_set == md_set
    return result


def validate_md_file(md_path: str, pdf_path: Optional[str] = None) -> ValidationReport:
    """Valida integridad interna de un `.md` y opcionalmente ejecuta validación cruzada contra su PDF."""
    path = Path(md_path)
    report = ValidationReport(filename=path.name)
    if not path.exists():
        report.overall_status = "ERROR"
        return report

    text = path.read_text(encoding="utf-8", errors="replace")
    report.has_frontmatter = text.startswith("---\n")
    report.has_toc = bool(re.search(r"INDICE\s+DE\s+ARTICULOS", text, re.IGNORECASE))

    articles = extract_article_blocks(text)
    report.articles_found = len(articles)
    if not articles:
        report.overall_status = "WARNING"
        return report

    gaps, duplicates = validate_sequence(articles)
    report.sequence_gaps = [g["missing"] for g in gaps]
    report.duplicates = duplicates
    report.short_articles = validate_article_length(articles)

    if pdf_path and Path(pdf_path).exists():
        report.cross_validation = cross_validate_against_pdf(pdf_path, str(path))

    thresholds = _get_thresholds()
    score = report.quality_score
    total_missing = sum(len(gap) for gap in report.sequence_gaps)

    if score < thresholds["critical"] or total_missing > 5 or len(report.duplicates) > 2:
        report.overall_status = "ERROR"
    elif (
        score < thresholds["good"]
        or total_missing > 0
        or report.duplicates
        or len(report.short_articles) > MAX_SHORT_ARTICLES_WARNING
        or (report.cross_validation and report.cross_validation.get("missing_in_md"))
    ):
        report.overall_status = "WARNING"
    else:
        report.overall_status = "OK"

    return report


def validate_directory(md_dir: str, pdf_root: Optional[str] = None) -> List[ValidationReport]:
    """Valida todos los archivos `.md` en un directorio."""
    md_path = Path(md_dir)
    pdf_base = Path(pdf_root) if pdf_root else None
    reports: List[ValidationReport] = []

    for md_file in sorted(md_path.rglob("*.md")):
        matched_pdf: Optional[str] = None
        if pdf_base and pdf_base.exists():
            try:
                rel = md_file.relative_to(md_path).with_suffix(".pdf")
                candidate = pdf_base / rel
                if candidate.exists():
                    matched_pdf = str(candidate)
            except ValueError:
                pass
        reports.append(validate_md_file(str(md_file), pdf_path=matched_pdf))
    return reports


def print_validation_summary(reports: List[ValidationReport]) -> None:
    """Imprime resumen consolidado en consola Rich o texto plano."""
    if RICH_AVAILABLE:
        console = Console(force_terminal=True, legacy_windows=False)
        table = Table(title="JullBrain — Reporte de Validación Forense de Normativas", show_lines=True, box=box.MINIMAL_DOUBLE_HEAD)
        table.add_column("Documento", style="cyan", max_width=35)
        table.add_column("Artículos", justify="right")
        table.add_column("Faltantes", justify="right", style="yellow")
        table.add_column("Duplicados", justify="right", style="red")
        table.add_column("Cortos", justify="right", style="yellow")
        table.add_column("TOC", justify="center")
        table.add_column("Score", justify="right")
        table.add_column("Estado", justify="center")

        for r in reports:
            score = r.quality_score
            score_color = "green" if score >= 0.98 else "yellow" if score >= 0.95 else "red"
            status = "✅ OK" if r.overall_status == "OK" else "⚠️ WARNING" if r.overall_status == "WARNING" else "❌ ERROR"
            total_missing = sum(len(gap) for gap in r.sequence_gaps)
            table.add_row(
                r.filename[:35],
                str(r.articles_found),
                str(total_missing) if total_missing > 0 else "-",
                str(len(r.duplicates)) if r.duplicates else "-",
                str(len(r.short_articles)) if r.short_articles else "-",
                "✓" if r.has_toc else "✗",
                f"[{score_color}]{score:.1%}[/{score_color}]",
                status,
            )
        console.print(table)
    else:
        for report in reports:
            print(report.summary())


def audit_rag_response_guardian(user_query: str, retrieved_context: Any, generated_response: str) -> Dict[str, Any]:
    """Audita una respuesta RAG utilizando IBM Granite Guardian 6D."""
    return default_guardian_guardrail.audit_rag_response(user_query, retrieved_context, generated_response)


if __name__ == "__main__":
    import argparse
    import sys

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Validador de integridad forense JullBrain")
    parser.add_argument("path", nargs="?", default=str(INFORMACION_RAG_DIR), help="Archivo .md o directorio")
    args = parser.parse_args()

    target = Path(args.path)
    if target.is_dir():
        reps = validate_directory(str(target))
    elif target.is_file():
        reps = [validate_md_file(str(target))]
    else:
        print(f"[ERR] No existe: {target}")
        sys.exit(1)

    print_validation_summary(reps)
    sys.exit(1 if any(r.overall_status == "ERROR" for r in reps) else 0)
