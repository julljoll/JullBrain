"""
jullbrain/transforms/metadata_extractor.py — Extractor de Metadatos Jurídicos OKF & YAML
======================================================================================
Extrae metadatos estructurados (tipo de instrumento, título oficial, Gaceta Oficial,
fecha de publicación, organismo emisor, país, categorías jurídicas y SHA-256 del PDF)
sin inventar datos ausentes en el texto fuente.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from jullbrain.version import __version__

logger = logging.getLogger("jullbrain.metadata_extractor")

RE_GACETA = re.compile(
    r"Gaceta\s+Oficial\s+(?:de\s+la\s+Rep[uú]blica\s+(?:Bolivariana\s+de\s+)?Venezuela\s+)?"
    r"N[°º\.]\s*([\d.,]+\s*(?:Extraordinario)?)",
    re.IGNORECASE,
)

RE_FECHA = re.compile(
    r"(\d{1,2})\s+de\s+"
    r"(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)"
    r"\s+(?:de\s+)?(\d{4})",
    re.IGNORECASE,
)

RE_ORGANISMO = re.compile(
    r"\b(ASAMBLEA\s+NACIONAL|TRIBUNAL\s+SUPREMO\s+DE\s+JUSTICIA|MINISTERIO\s+P[UÚ]BLICO|"
    r"PRESIDENCIA\s+DE\s+LA\s+REP[UÚ]BLICA|CONGRESO\s+DE\s+LA\s+REP[UÚ]BLICA|"
    r"ASAMBLEA\s+NACIONAL\s+CONSTITUYENTE|SUSCERTE|CICPC|CENIF)\b",
    re.IGNORECASE,
)

MESES_ES = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12",
}

TIPOS_INSTRUMENTO = [
    ("CONSTITUCION", "Constitucion"),
    ("CODIGO", "Codigo"),
    ("LEY ORGANICA", "Ley Organica"),
    ("LEY ESPECIAL", "Ley Especial"),
    ("DECRETO CON RANGO", "Decreto con Rango de Ley"),
    ("DECRETO", "Decreto"),
    ("RESOLUCION", "Resolucion"),
    ("MANUAL", "Manual"),
    ("REGLAMENTO", "Reglamento"),
    ("NORMA", "Norma"),
    ("GUIA", "Guia"),
    ("LEY", "Ley"),
]

CATEGORIAS_JURIDICAS = {
    "penal": ["penal", "delito", "delitos", "procesal penal", "pena"],
    "civil": ["civil", "contratos", "obligaciones", "familia"],
    "administrativo": ["administracion publica", "administrativo", "procedimiento administrativo"],
    "laboral": ["trabajo", "laboral", "empleo", "trabajadores"],
    "tributario": ["tributario", "impuesto", "renta", "fiscal", "aduanas"],
    "informatico": ["informatico", "informacion", "datos", "electronico", "digital"],
    "constitucional": ["constituc", "derechos", "garantias"],
    "comercial": ["comercio", "mercantil", "empresa", "sociedad"],
    "ambiental": ["ambiente", "ambiental", "ecolog"],
    "forense": ["forense", "evidencia", "cadena de custodia", "criminalistica"],
    "internacional": ["iso", "nist", "internacional", "norma internacional"],
}


def sha256_file(file_path: str) -> str:
    """Calcula el hash SHA-256 de un archivo."""
    h = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception as e:
        logger.warning("No se pudo calcular SHA-256 para %s: %s", file_path, e)
        return ""


def detect_instrument_type(text: str) -> str:
    """Detecta el tipo de instrumento jurídico."""
    text_upper = text[:3000].upper()
    for keyword, tipo in TIPOS_INSTRUMENTO:
        if keyword in text_upper:
            return tipo
    return "Instrumento Legal"


def detect_legal_category(text: str) -> List[str]:
    """Detecta categorías jurídicas del documento."""
    text_lower = text[:5000].lower()
    return [cat for cat, keywords in CATEGORIAS_JURIDICAS.items() if any(kw in text_lower for kw in keywords)]


def extract_official_title(text: str, filename: str = "") -> str:
    """Extrae el título oficial del documento ignorando encabezados estructurales genéricos."""
    generic_headings = (
        "PREAMBULO",
        "PREÁMBULO",
        "INDICE DE ARTICULOS",
        "ÍNDICE DE ARTÍCULOS",
        "PROCESAMIENTO ESTRUCTURADO",
        "DIGITALIZADO POR",
        "DISPOSICIONES",
        "LIBRO ",
        "TITULO ",
        "TÍTULO ",
        "CAPITULO ",
        "CAPÍTULO ",
        "SECCION ",
        "SECCIÓN ",
    )
    for line in text.splitlines()[:45]:
        stripped = line.strip()
        if stripped.startswith("## ") and len(stripped) > 5:
            title = stripped.lstrip("#").strip()
            if len(title) > 5 and not title.startswith("[") and not title.upper().startswith(generic_headings):
                return title

    for line in text.splitlines()[:65]:
        stripped = line.strip()
        if (
            10 < len(stripped) < 200
            and stripped.isupper()
            and not stripped.startswith(generic_headings)
            and not stripped.startswith(("#", ">", "|", "-"))
        ):
            return stripped.title()

    if filename:
        stem = Path(filename).stem.rstrip(".").replace("_", " ").replace("-", " ")
        stem = re.sub(r"\s+", " ", stem).strip()
        return stem or "Instrumento Legal"
    return "Instrumento Legal"


def count_articles(text: str) -> int:
    """Cuenta los artículos detectados en el texto."""
    matches = re.findall(r"^######\s+Articulo\s+\d+", text, re.IGNORECASE | re.MULTILINE)
    if matches:
        return len(matches)
    return len(re.findall(r"(?<!\w)Art(?:iculo|ículo)?\.?\s+\d+", text, re.IGNORECASE))


def extract_metadata(md_text: str, pdf_path: str = "", filename: str = "") -> Dict[str, Any]:
    """Extrae todos los metadatos verificables de un documento Markdown."""
    meta: Dict[str, Any] = {}
    meta["tipo_instrumento"] = detect_instrument_type(md_text)
    meta["nombre_oficial"] = extract_official_title(md_text, filename)

    gaceta_match = RE_GACETA.search(md_text[:4500])
    meta["gaceta_oficial"] = gaceta_match.group(1).strip() if gaceta_match else ""

    fecha_match = RE_FECHA.search(md_text[:4500])
    if fecha_match:
        dia = fecha_match.group(1).zfill(2)
        mes = MESES_ES.get(fecha_match.group(2).lower(), "??")
        anio = fecha_match.group(3)
        meta["fecha_publicacion"] = f"{anio}-{mes}-{dia}"
    else:
        meta["fecha_publicacion"] = ""

    org_match = RE_ORGANISMO.search(md_text[:4500])
    meta["organismo_emisor"] = org_match.group(1).strip().title() if org_match else ""
    meta["pais"] = "Venezuela" if ("venezuela" in md_text[:4500].lower() or meta["gaceta_oficial"]) else ""

    meta["articulos_detectados"] = count_articles(md_text)
    meta["categorias"] = detect_legal_category(md_text)
    meta["hash_pdf_sha256"] = sha256_file(pdf_path) if (pdf_path and Path(pdf_path).exists()) else ""
    meta["autor_procesamiento"] = "Jull Ortiz (LegalTech & Informática Forense)"
    meta["sistema"] = f"IBM Docling CPU + IBM DPK JullBrain v{__version__}"
    meta["version_md"] = "2.1"
    meta["procesado_en"] = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    return meta


def generate_yaml_frontmatter(meta: Dict[str, Any]) -> str:
    """Genera el bloque YAML frontmatter estándar."""
    def safe_str(v: Any) -> str:
        if isinstance(v, list):
            return "[" + ", ".join(f'"{x}"' for x in v) + "]"
        if v:
            escaped = str(v).replace('"', '\\"')
            return f'"{escaped}"'
        return '""'

    lines = [
        "---",
        f'tipo_instrumento: {safe_str(meta.get("tipo_instrumento", ""))}',
        f'nombre_oficial: {safe_str(meta.get("nombre_oficial", ""))}',
        f'pais: {safe_str(meta.get("pais", ""))}',
        f'organismo_emisor: {safe_str(meta.get("organismo_emisor", ""))}',
        f'gaceta_oficial: {safe_str(meta.get("gaceta_oficial", ""))}',
        f'fecha_publicacion: {safe_str(meta.get("fecha_publicacion", ""))}',
        f'articulos_detectados: {meta.get("articulos_detectados", 0)}',
        f'categorias: {safe_str(meta.get("categorias", []))}',
        f'hash_pdf_sha256: {safe_str(meta.get("hash_pdf_sha256", ""))}',
        f'autor_procesamiento: {safe_str(meta.get("autor_procesamiento", ""))}',
        f'sistema: {safe_str(meta.get("sistema", ""))}',
        f'version_md: {safe_str(meta.get("version_md", ""))}',
        f'procesado_en: {safe_str(meta.get("procesado_en", ""))}',
        "---\n",
    ]
    return "\n".join(lines)


def inject_frontmatter(md_text: str, pdf_path: str = "", filename: str = "") -> str:
    """Inyecta o reemplaza el YAML frontmatter al inicio del documento Markdown."""
    if md_text.startswith("---\n"):
        end = md_text.find("\n---\n", 4)
        if end > 0:
            md_text = md_text[end + 5 :]

    meta = extract_metadata(md_text, pdf_path, filename)
    return generate_yaml_frontmatter(meta) + md_text


def save_manifest(manifest_path: str, manifest: Dict[str, Any]) -> None:
    """Guarda el manifiesto de conversión JSON."""
    Path(manifest_path).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def load_manifest(manifest_path: str) -> Dict[str, Any]:
    """Carga el manifiesto de conversión JSON."""
    p = Path(manifest_path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
