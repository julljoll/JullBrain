"""
jullbrain/transforms/legalizer.py — Analizador Determinista de Jerarquía Legal Venezolana
=========================================================================================
Toma el Markdown crudo generado por IBM Docling (CPU) y produce un Markdown
estructurado con jerarquía legal venezolana formal:
  LIBRO > TÍTULO > CAPÍTULO > SECCIÓN > SUBSECCIÓN > Artículo > Parágrafo / Disposición / Anexo

Correcciones y optimizaciones anti-alucinación:
- Elimina encabezados/pies repetidos de Gaceta Oficial y números de página insertados entre páginas,
  reconstruyendo artículos partidos sin alterar ni resumir el texto jurídico.
- Usa offsets exactos de posición (`start_pos`) por cada artículo (elimina el bug de `text.find()`
  cuando existen artículos duplicados o anexos).
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Any, Dict, List, Tuple

logger = logging.getLogger("jullbrain.legalizer")

RE_LIBRO = re.compile(r"^\s*#*\s*LIBRO\s+([IVXLCDM]+|[0-9]+|PRIMERO|SEGUNDO|TERCERO)\b(.*)$", re.IGNORECASE | re.MULTILINE)
RE_TITULO = re.compile(r"^\s*#*\s*T[IÍ]TULO\s+([IVXLCDM]+|[0-9]+|PRELIMINAR|PRIMERO|SEGUNDO|TERCERO)\b(.*)$", re.IGNORECASE | re.MULTILINE)
RE_CAPITULO = re.compile(r"^\s*#*\s*CAP[IÍ]TULO\s+([IVXLCDM]+|[0-9]+|[A-Z])\b(.*)$", re.IGNORECASE | re.MULTILINE)
RE_SECCION = re.compile(r"^\s*#*\s*SECCI[OÓ]N\s+([IVXLCDM]+|[0-9]+|[A-Z]+|PRIMERA|SEGUNDA|TERCERA)\b(.*)$", re.IGNORECASE | re.MULTILINE)
RE_SUBSECCION = re.compile(r"^\s*#*\s*SUBSECCI[OÓ]N\s+([IVXLCDM]+|[0-9]+|[A-Z]+)\b(.*)$", re.IGNORECASE | re.MULTILINE)
RE_DISPOSICION = re.compile(
    r"^\s*#*\s*(DISPOSICIONES?\s+(?:GENERALES?|COMPLEMENTARIAS?|TRANSITORIAS?|DEROGATORIAS?|FINALES?)\b.*)$",
    re.IGNORECASE | re.MULTILINE,
)
RE_ANEXO = re.compile(r"^\s*#*\s*(ANEXO\s*(?:[IVXLCDM0-9A-Z]+)?\b.*)$", re.IGNORECASE | re.MULTILINE)
RE_PARAGRAFO = re.compile(
    r"^\s*(PAR[AÁ]GRAFO\s+(?:[UÚ]NICO|PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|[IVXLCDM]+|\d+))\b[:\.\-]?\s*(.*)$",
    re.IGNORECASE | re.MULTILINE,
)

RE_PAGE_NUM = re.compile(
    r"(?:^|\n)\s*-\s*\d{1,4}\s*-\s*(?:\n|$)"
    r"|(?:^|\n)\s*P[aá]g(?:ina)?\.?\s*\d+(?:\s*de\s*\d+)?\s*(?:\n|$)"
    r"|(?:^|\n)\s*\d{1,4}\s*/\s*\d{1,4}\s*(?:\n|$)",
    re.IGNORECASE | re.MULTILINE,
)
RE_GACETA_RUNNING_HDR = re.compile(
    r"^\s*(?:GACETA\s+OFICIAL(?:\s+DE\s+LA\s+REP[UÚ]BLICA\s+(?:BOLIVARIANA\s+DE\s+)?VENEZUELA)?(?:\s+N[°º\.]\s*[\d.,]+)?)\s*$",
    re.IGNORECASE,
)

RE_OCR_NOISE = re.compile(r"[□■▪▫]{3,}")
RE_GACETA = re.compile(r"Gaceta\s+Oficial\s+(?:de\s+la\s+Rep[uú]blica\s+(?:Bolivariana\s+de\s+)?Venezuela\s+)?N[°º\.]\s*([\d.,]+\s*(?:Extraordinario)?)", re.IGNORECASE)
RE_FECHA = re.compile(
    r"(\d{1,2})\s+de\s+(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\s+(?:de\s+)?(\d{4})",
    re.IGNORECASE,
)

MESES_ES = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12",
}


def strip_repeated_running_headers(text: str) -> str:
    """
    Elimina encabezados/pies de página repetidos (ej. cabeceras de Gaceta Oficial
    insertadas en cada salto de página) cuando una línea corta idéntica se repite >= 3 veces
    y no constituye un artículo ni encabezado jerárquico válido.
    """
    lines = text.splitlines()
    normalized_counts = Counter(
        line.strip()
        for line in lines
        if 4 <= len(line.strip()) <= 110
        and not line.strip().startswith("#")
        and not re.match(r"^(?:Art[ií]culo|Art\.?|LIBRO|T[IÍ]TULO|CAP[IÍ]TULO|SECCI[OÓ]N|PAR[AÁ]GRAFO|DISPOSICI)", line.strip(), re.IGNORECASE)
    )
    repeated = {txt for txt, count in normalized_counts.items() if count >= 3}

    cleaned_lines: List[str] = []
    seen_gaceta_header = False
    for line in lines:
        stripped = line.strip()
        if RE_GACETA_RUNNING_HDR.match(stripped):
            if seen_gaceta_header:
                continue
            seen_gaceta_header = True
        if stripped in repeated and (
            "gaceta" in stripped.lower()
            or "república" in stripped.lower()
            or "republica" in stripped.lower()
            or stripped.isdigit()
            or len(stripped) <= 45
        ):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def clean_noise(text: str) -> str:
    """Limpia ruido OCR, paginación y palabras cortadas por salto de línea sin alterar texto legal."""
    text = RE_PAGE_NUM.sub("\n", text)
    text = RE_OCR_NOISE.sub("", text)
    text = strip_repeated_running_headers(text)
    text = re.sub(r"(\b[a-zA-ZáéíóúÁÉÍÓÚñÑ]+)-\s*\n\s*([a-zA-ZáéíóúÁÉÍÓÚñÑ]+\b)", r"\1\2", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _parse_article_number(raw_num: str) -> int:
    """Convierte numeración legal venezolana con o sin separador de millar ('1.955' / '1,209' -> 1955 / 1209)."""
    cleaned = re.sub(r"[.,:\s]", "", raw_num.strip())
    if cleaned and cleaned[0] in "lIiL!|":
        cleaned = "1" + cleaned[1:]
    return int(cleaned)


def normalize_article_marker(text: str) -> str:
    """
    Normaliza marcadores de artículo al inicio de línea a `ARTICULO_N_SEP`
    para segmentación determinista sin capturar citas internas.
    Soporta numeración venezolana >= 1.000 con punto/coma/espacio de millar
    (`Art. 1.955`, `Art. 1,209`, `Artículo 1.090,`, `Art. 1.169\\_`, `Art. L033.`)
    y formatos OCR compactos (`Art.32.`).
    """
    num_re = r"([1-9lIL]\s*[.,]\s*\d{3}|[lIL]\d{3}|\d{1,4})"
    trail_lookahead = r"(?=\s|[°º\.,;:\-—\*\\_\)\]]|$)"

    range_pattern = re.compile(
        rf"(^|\n)(\s*(?:#{{1,6}}\s+)?(?:\*\*|__)?)\b(?:Art[\xed\xcc\u00ed\u0131]?culos|Artic[uú]los|Art[i\xed]culos|Arts\.?)\s+{num_re}\s+(?:al?|a)\s+{num_re}\s*(?:[°\xba]|[-\u2013\.,;:\s]*)?(?:\*\*|__)?",
        re.IGNORECASE,
    )

    def expand_range(m: re.Match[str]) -> str:
        start_art = _parse_article_number(m.group(3))
        end_art = _parse_article_number(m.group(4))
        prefix = f"{m.group(1)}{m.group(2)}"
        if start_art < end_art and (end_art - start_art) <= 50:
            return "\n".join(f"{prefix}ARTICULO_{n}_SEP (Derogado)" for n in range(start_art, end_art + 1))
        return m.group(0)

    text = range_pattern.sub(expand_range, text)

    # También reconoce encabezados previos `###### Articulo N` al re-procesar Markdown existente
    existing_hdr_pattern = re.compile(
        rf"(^|\n)(\s*)#{{4,6}}\s+Art[ií]culo\s+{num_re}(?:\s*[-—]\s*[^\n]+)?\s*(?=\n|$)",
        re.IGNORECASE,
    )
    text = existing_hdr_pattern.sub(
        lambda m: f"{m.group(1)}{m.group(2)}ARTICULO_{_parse_article_number(m.group(3))}_SEP ",
        text,
    )

    pattern = re.compile(
        rf"(^|\n)(\s*(?:#{{1,6}}\s+)?(?:\*\*|__)?)\b(?:Art[\xed\xcc\u00ed\u0131]?culo|Artic[uú]lo|Art[i\xed]culo|Art\.?)\s*(?:N[°º\.]\s*)?{num_re}{trail_lookahead}\s*(?:\\?_)?\s*(?:[°\xba]|[-\u2013\.,;:\s]*)?(?:\*\*|__)?",
        re.IGNORECASE,
    )
    return pattern.sub(
        lambda m: f"{m.group(1)}{m.group(2)}ARTICULO_{_parse_article_number(m.group(3))}_SEP ",
        text,
    )


def detect_instrument_type(text: str) -> str:
    """Detecta el tipo de instrumento normativo venezolano."""
    u = text[:2500].upper()
    if "CONSTITUCI" in u:
        return "Constitucion"
    if "CODIGO" in u or "CÓDIGO" in u:
        return "Codigo"
    if "LEY ORGANICA" in u or "LEY ORGÁNICA" in u:
        return "Ley Organica"
    if "LEY ESPECIAL" in u:
        return "Ley Especial"
    if "DECRETO CON RANGO" in u:
        return "Decreto con Rango de Ley"
    if "DECRETO" in u:
        return "Decreto"
    if "RESOLUCION" in u or "RESOLUCIÓN" in u:
        return "Resolucion"
    if "MANUAL" in u:
        return "Manual"
    if "REGLAMENTO" in u:
        return "Reglamento"
    if "LEY" in u:
        return "Ley"
    return "Instrumento Legal"


def extract_preamble_metadata(text: str) -> Dict[str, str]:
    """Extrae Gaceta Oficial y fecha de publicación del preámbulo."""
    meta: Dict[str, str] = {}
    gaceta_match = RE_GACETA.search(text[:3500])
    if gaceta_match:
        meta["gaceta_oficial"] = gaceta_match.group(1).strip()
    fecha_match = RE_FECHA.search(text[:3500])
    if fecha_match:
        dia = fecha_match.group(1).zfill(2)
        mes = MESES_ES.get(fecha_match.group(2).lower(), "??")
        anio = fecha_match.group(3)
        meta["fecha_publicacion"] = f"{anio}-{mes}-{dia}"
    return meta


_OCR_DIGIT_CANDIDATES: Dict[str, List[str]] = {
    "0": ["0"], "1": ["1"], "2": ["2"], "3": ["3"], "4": ["4"],
    "5": ["5"], "6": ["6"], "7": ["7"], "8": ["8"], "9": ["9"],
    "o": ["0"], "O": ["0"], "u": ["0"], "U": ["0"], "Q": ["0"], "D": ["0"],
    "l": ["1"], "I": ["1"], "i": ["1"], "L": ["1"], "!": ["1"], "|": ["1"],
    "z": ["2"], "Z": ["2"],
    "s": ["8", "5"], "S": ["8", "5"], "§": ["8", "5"], "$": ["8", "5"],
    "(": ["6"],
    "b": ["8"], "B": ["8"],
}


def _generate_thousand_candidates(prefix_digit: int, tok: str, prev_num: int, next_num: int) -> List[int]:
    """Expande combinaciones OCR de 2 o 3 dígitos tras separador de millar y prioriza por contexto secuencial."""
    pools: List[List[str]] = []
    for ch in tok:
        opts = _OCR_DIGIT_CANDIDATES.get(ch)
        if not opts:
            return []
        pools.append(opts)

    tails: List[str] = [""]
    for opts in pools:
        tails = [p + c for p in tails for c in opts]

    raw_cands: List[int] = []
    if len(tok) == 3:
        raw_cands = [prefix_digit * 1000 + int(t) for t in tails]
    elif len(tok) == 2 and prev_num >= prefix_digit * 1000:
        # Recupera 1 dígito omitido por mancha de escaneo (ej. '05.' tras 1400 -> 1405; '47.' tras 1445 -> 1447)
        for t in tails:
            for pos in range(3):
                for d in "0123456789":
                    s3 = t[:pos] + d + t[pos:]
                    raw_cands.append(prefix_digit * 1000 + int(s3))

    if not raw_cands:
        return []

    unique_cands = sorted(set(raw_cands))
    if prev_num >= 900 and next_num > prev_num and (next_num - prev_num) <= 40:
        in_window = [c for c in unique_cands if prev_num < c < next_num]
        if in_window:
            return sorted(in_window, key=lambda c: abs(c - (prev_num + 1)))

    if prev_num >= 900:
        near_prev = [c for c in unique_cands if prev_num < c <= prev_num + 25]
        if near_prev:
            return sorted(near_prev, key=lambda c: c - prev_num)

    if next_num >= 1000:
        near_next = [c for c in unique_cands if next_num - 25 <= c < next_num]
        if near_next:
            return sorted(near_next, key=lambda c: next_num - c)

    return unique_cands if len(tok) == 3 else []


def split_into_articles(text: str) -> List[Tuple[int, str, str, int]]:
    """
    Divide el texto normalizado en bloques de artículos.
    Incluye recuperación contextual anti-colapso para artículos >= 1.000 en escaneos históricos OCR.
    Retorna lista de tuplas: `(numero_articulo, hint_titulo, cuerpo_texto, start_pos)`.
    """
    positions = [
        (int(m.group(1)), m.start(), m.end())
        for m in re.finditer(r"ARTICULO_(\d+)_SEP\s*", text)
    ]
    if not positions:
        return []

    raw_blocks: List[List[Any]] = []
    for i, (num, start, end) in enumerate(positions):
        next_start = positions[i + 1][1] if i + 1 < len(positions) else len(text)
        body = text[end:next_start].strip()
        body = re.sub(r"^ARTICULO_\d+_SEP\s*", "", body).strip()
        raw_blocks.append([num, body, start])

    # Pasada contextual para recomponer artículos >= 1.000 partidos por ruido OCR tras 'Art. 1.' / 'Art. 2.'
    re_exact_3digits = re.compile(
        r"^[,:.\\\s_]*(\d{3})(?:\s*\\?_|\s*[.,:;—\-°º]+|\s+|(?=[a-zA-ZáéíóúÁÉÍÓÚñÑ]{2,}))\s*"
    )
    re_ocr_digits = re.compile(
        r"^[,:.\\\s_]*([0-9oOuUQDlIiL!|Ss§$(BbZz]{2,3})\s*(?:\\?_|[.,:;°º]+)\s*"
    )

    for idx in range(len(raw_blocks)):
        num_cur, body_cur, _ = raw_blocks[idx]
        if num_cur not in (1, 2) or not body_cur:
            continue

        prev_high = 0
        for j in range(idx - 1, max(-1, idx - 8), -1):
            if raw_blocks[j][0] >= 900:
                prev_high = raw_blocks[j][0]
                break

        next_high = 0
        for j in range(idx + 1, min(len(raw_blocks), idx + 8)):
            if raw_blocks[j][0] >= 999:
                next_high = raw_blocks[j][0]
                break

        if prev_high < 900 and next_high < 1000:
            continue

        m_tail = re_exact_3digits.match(body_cur)
        if not m_tail:
            m_cand = re_ocr_digits.match(body_cur)
            if m_cand and any(ch.isdigit() for ch in m_cand.group(1)):
                m_tail = m_cand

        if m_tail:
            tok = m_tail.group(1)
            cands = _generate_thousand_candidates(num_cur, tok, prev_high, next_high)
            if cands:
                raw_blocks[idx][0] = cands[0]
                raw_blocks[idx][1] = body_cur[m_tail.end() :].strip()

    articles: List[Tuple[int, str, str, int]] = []
    for num, body, start in raw_blocks:
        hint = ""
        first_line = body.splitlines()[0].strip() if body else ""
        hint_match = re.match(r"^([A-Za-záéíóúÁÉÍÓÚñÑ][^.]{3,65})\.\s+", first_line)
        if hint_match and len(hint_match.group(1).split()) <= 9:
            hint = re.sub(r"\s+", " ", hint_match.group(1)).strip()

        articles.append((num, hint, body, start))

    return articles


def validate_article_sequence(articles: List[Tuple[Any, ...]]) -> List[Dict[str, str]]:
    """Valida secuencia continua de artículos reportando saltos o duplicados."""
    issues: List[Dict[str, str]] = []
    if not articles:
        return issues
    nums = [a[0] for a in articles]
    for i in range(1, len(nums)):
        expected = nums[i - 1] + 1
        actual = nums[i]
        if actual > expected:
            missing_list = list(range(expected, actual))
            preview = str(missing_list) if len(missing_list) <= 10 else f"{missing_list[:5]} ... {missing_list[-2:]}"
            issues.append({
                "tipo": "salto",
                "descripcion": f"Salto Art. {nums[i - 1]} -> Art. {actual} (faltan {len(missing_list)}: {preview})",
            })
        elif actual == nums[i - 1]:
            issues.append({"tipo": "duplicado", "descripcion": f"Art. {actual} duplicado"})
    return issues


def track_hierarchy(text_before: str) -> Dict[str, str]:
    """Determina la jerarquía activa exacta antes de la posición `start_pos`."""
    ctx = {"libro": "", "titulo": "", "capitulo": "", "seccion": "", "disposicion": "", "anexo": ""}
    for m in RE_LIBRO.finditer(text_before):
        desc = (m.group(2) or "").strip().strip("-").strip()
        ctx["libro"] = f"LIBRO {m.group(1)}" + (f" - {desc}" if desc else "")
        ctx["titulo"] = ctx["capitulo"] = ctx["seccion"] = ""
    for m in RE_TITULO.finditer(text_before):
        desc = (m.group(2) or "").strip().strip("-").strip()
        ctx["titulo"] = f"TITULO {m.group(1)}" + (f" - {desc}" if desc else "")
        ctx["capitulo"] = ctx["seccion"] = ""
    for m in RE_CAPITULO.finditer(text_before):
        desc = (m.group(2) or "").strip().strip("-").strip()
        ctx["capitulo"] = f"CAPITULO {m.group(1)}" + (f" - {desc}" if desc else "")
        ctx["seccion"] = ""
    for m in RE_SECCION.finditer(text_before):
        desc = (m.group(2) or "").strip().strip("-").strip()
        ctx["seccion"] = f"SECCION {m.group(1)}" + (f" - {desc}" if desc else "")
    for m in RE_SUBSECCION.finditer(text_before):
        desc = (m.group(2) or "").strip().strip("-").strip()
        base = ctx["seccion"]
        sub = f"SUBSECCION {m.group(1)}" + (f" - {desc}" if desc else "")
        ctx["seccion"] = f"{base} / {sub}" if base else sub
    for m in RE_DISPOSICION.finditer(text_before):
        ctx["disposicion"] = m.group(1).strip()
    for m in RE_ANEXO.finditer(text_before):
        ctx["anexo"] = m.group(1).strip()
    return ctx


def _format_paragrafos(body: str) -> str:
    """Resalta marcadores de Parágrafo sin modificar el texto legal."""
    return RE_PARAGRAFO.sub(lambda m: f"\n**{m.group(1).strip()}:** {m.group(2).strip()}".rstrip(), body)


def generate_toc(articles_with_ctx: List[Dict[str, Any]]) -> str:
    """Genera tabla Markdown de índice de artículos."""
    lines = [
        "## INDICE DE ARTICULOS\n",
        "| Art. | Descripcion | Ubicacion |",
        "|------|-------------|-----------|",
    ]
    for item in articles_with_ctx:
        num = item["number"]
        raw_hint = item.get("hint", "") or (item["body"][:60].strip() + "...")
        hint = re.sub(r"\s+", " ", raw_hint).replace("|", "/").strip()
        ubicacion_parts = [item.get("titulo", ""), item.get("capitulo", ""), item.get("disposicion", ""), item.get("anexo", "")]
        ubicacion = re.sub(r"\s+", " ", " / ".join(p for p in ubicacion_parts if p)).replace("|", "/").strip() or "---"
        lines.append(f"| {num} | {hint} | {ubicacion} |")
    return "\n".join(lines)


def _strip_existing_generated_toc(markdown_text: str) -> str:
    """Si el Markdown proviene de un post-procesado previo, remueve la tabla `## INDICE DE ARTICULOS` para idempotencia."""
    cleaned = re.sub(
        r"(?ms)^##\s+INDICE\s+DE\s+ARTICULOS\s*\n+\|\s*Art\.\s*\|.*?(?:\n+---\s*\n+|\Z)",
        "\n",
        markdown_text,
    )
    cleaned = re.sub(r"(?m)^##\s+PREAMBULO\s*$", "", cleaned)
    return cleaned


def legalize(raw_markdown: str, document_name: str = "") -> str:
    """
    Transforma Markdown crudo de IBM Docling en Markdown legal estructurado jerárquicamente.
    Preserva integridad del texto jurídico (principio de espejo documental) y es idempotente.
    """
    text = clean_noise(_strip_existing_generated_toc(raw_markdown))
    _ = extract_preamble_metadata(text)
    _ = detect_instrument_type(text)
    text = normalize_article_marker(text)
    articles_raw = split_into_articles(text)

    if not articles_raw:
        logger.warning("[%s] No se detectaron artículos. Retornando texto limpio.", document_name)
        return text

    logger.info("[%s] Detectados %d artículos.", document_name, len(articles_raw))
    issues = validate_article_sequence(articles_raw)
    for issue in issues:
        logger.warning("[%s] %s: %s", document_name, issue["tipo"].upper(), issue["descripcion"])

    first_art_pos = articles_raw[0][3]
    preambulo_text = text[:first_art_pos].strip() if first_art_pos > 0 else ""

    articles_with_ctx: List[Dict[str, Any]] = []
    for num, hint, body, start_pos in articles_raw:
        ctx = track_hierarchy(text[:start_pos]) if start_pos > 0 else {}
        clean_body_lines = []
        for line in body.splitlines():
            if (
                RE_LIBRO.match(line)
                or RE_TITULO.match(line)
                or RE_CAPITULO.match(line)
                or RE_SECCION.match(line)
                or RE_SUBSECCION.match(line)
                or RE_DISPOSICION.match(line)
                or RE_ANEXO.match(line)
            ):
                continue
            clean_body_lines.append(line)
        clean_body = _format_paragrafos("\n".join(clean_body_lines).strip())

        articles_with_ctx.append({
            "number": num,
            "hint": hint,
            "body": clean_body,
            "libro": ctx.get("libro", ""),
            "titulo": ctx.get("titulo", ""),
            "capitulo": ctx.get("capitulo", ""),
            "seccion": ctx.get("seccion", ""),
            "disposicion": ctx.get("disposicion", ""),
            "anexo": ctx.get("anexo", ""),
        })

    output_parts: List[str] = []

    if preambulo_text:
        preambulo_lines = [l for l in preambulo_text.splitlines() if l.strip() and not l.strip().startswith("#")]
        if preambulo_lines:
            output_parts.append("## PREAMBULO\n")
            output_parts.append("\n".join(preambulo_lines))
            output_parts.append("\n\n---\n")

    output_parts.append(generate_toc(articles_with_ctx))
    output_parts.append("\n\n---\n")

    prev_libro = prev_titulo = prev_capitulo = prev_seccion = prev_disp = prev_anexo = None

    for item in articles_with_ctx:
        if item["libro"] and item["libro"] != prev_libro:
            output_parts.append(f"\n## {item['libro']}\n")
            prev_libro = item["libro"]
            prev_titulo = prev_capitulo = prev_seccion = None

        if item["titulo"] and item["titulo"] != prev_titulo:
            output_parts.append(f"\n### {item['titulo']}\n")
            prev_titulo = item["titulo"]
            prev_capitulo = prev_seccion = None

        if item["capitulo"] and item["capitulo"] != prev_capitulo:
            output_parts.append(f"\n#### {item['capitulo']}\n")
            prev_capitulo = item["capitulo"]
            prev_seccion = None

        if item["seccion"] and item["seccion"] != prev_seccion:
            output_parts.append(f"\n##### {item['seccion']}\n")
            prev_seccion = item["seccion"]

        if item["disposicion"] and item["disposicion"] != prev_disp:
            output_parts.append(f"\n### {item['disposicion']}\n")
            prev_disp = item["disposicion"]

        if item["anexo"] and item["anexo"] != prev_anexo:
            output_parts.append(f"\n## {item['anexo']}\n")
            prev_anexo = item["anexo"]

        num = item["number"]
        hint = item["hint"]
        if hint:
            output_parts.append(f"\n###### Articulo {num} - {hint}\n")
        else:
            output_parts.append(f"\n###### Articulo {num}\n")
        output_parts.append(f"{item['body'].strip()}\n")

    return "\n".join(output_parts)


def legalize_file(input_path: str, output_path: str | None = None) -> str:
    """Procesa un archivo Markdown y escribe el resultado legalizado."""
    from pathlib import Path

    in_path = Path(input_path)
    out_path = Path(output_path) if output_path else in_path
    if not in_path.exists():
        raise FileNotFoundError(f"No existe el archivo: {in_path}")

    raw = in_path.read_text(encoding="utf-8")
    if raw.startswith("---\n"):
        end_fm = raw.find("\n---\n", 4)
        mit_header, rest = (raw[: end_fm + 5], raw[end_fm + 5 :]) if end_fm > 0 else ("", raw)
    else:
        first_sep = raw.find("\n---\n")
        mit_header, rest = (raw[: first_sep + 5], raw[first_sep + 5 :]) if first_sep >= 0 else ("", raw)

    structured = legalize(rest.strip(), document_name=in_path.stem)
    out_path.write_text(mit_header + "\n" + structured, encoding="utf-8")
    logger.info("[OK] Archivo legalizado guardado en: %s", out_path)
    return str(out_path)
