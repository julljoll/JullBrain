"""
jullbrain/transforms/legal_chunker.py — Chunker Jurídico Atómico por Artículo
=============================================================================
Principio No Negociable 2: "Chunking atómico a nivel de artículo — nunca fragmentos
que mezclen normas distintas ni corten un artículo a la mitad".

Genera chunks estandarizados compatibles con `LocalHybridIndexer`, `OpenRAGAdapter`
y `JullBrainLightRAG`, preservando jerarquía completa y hash SHA-256 del PDF.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

RE_HEADING_HIERARCHY = re.compile(r"^(#{2,6})\s+(.+)$", re.MULTILINE)
RE_ART_BLOCK = re.compile(
    r"^######\s+Articulo\s+(\d+)(?:\s*[-—]\s*([^\n]+))?\n(.*?)(?=^#{2,6}\s+|\Z)",
    re.IGNORECASE | re.MULTILINE | re.DOTALL,
)


class LegalArticleChunker:
    """
    Fragmenta documentos jurídicos legalizados en unidades atómicas 1:1 por artículo.
    Solo subdivide artículos extensos (> `max_chars`) respetando límites de parágrafo/párrafo
    y repitiendo el encabezado jurídico completo en cada sub-fragmento.
    """

    def __init__(self, max_chars: int = 4000) -> None:
        self.max_chars = max_chars

    def _split_oversized_body(self, body: str) -> List[str]:
        if len(body) <= self.max_chars:
            return [body]

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", body) if p.strip()]
        parts: List[str] = []
        current = ""
        for para in paragraphs:
            candidate = f"{current}\n\n{para}".strip() if current else para
            if len(candidate) <= self.max_chars:
                current = candidate
            else:
                if current:
                    parts.append(current)
                if len(para) <= self.max_chars:
                    current = para
                else:
                    for i in range(0, len(para), self.max_chars):
                        parts.append(para[i : i + self.max_chars].strip())
                    current = ""
        if current:
            parts.append(current)
        return parts or [body]

    def chunk_legal_markdown(
        self,
        markdown_text: str,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
        docling_page_map: Optional[Dict[int, int]] = None,
    ) -> List[Dict[str, Any]]:
        """Genera una lista de chunks atómicos por artículo con trazabilidad completa."""
        meta = dict(metadata or {})
        doc_stem = Path(document_id).stem or document_id
        instrument_type = str(meta.get("tipo_instrumento", "Instrumento Legal"))
        rama_derecho = str(meta.get("rama_derecho", "general"))
        estado_vigencia = str(meta.get("estado_vigencia", "VIGENTE"))
        anio_norma = str(meta.get("anio_norma", ""))
        gaceta = str(meta.get("gaceta_oficial", ""))
        fecha = str(meta.get("fecha_publicacion", ""))
        pdf_sha256 = str(meta.get("hash_pdf_sha256", ""))
        md_sha256 = str(meta.get("hash_md_sha256", ""))
        estandar_forense = str(meta.get("estandar_forense", "ISO/IEC-27037:2012+ISO/IEC-27042:2015+ISO/IEC-42001"))
        ingested_utc = datetime.now(timezone.utc).isoformat()
        page_map = docling_page_map or {}

        # Mapear contexto jerárquico por posición en el Markdown
        headings: List[tuple[int, int, str]] = []
        for hm in RE_HEADING_HIERARCHY.finditer(markdown_text):
            level = len(hm.group(1))
            title = hm.group(2).strip()
            if level <= 5 and not title.upper().startswith(("INDICE DE ARTICULOS", "PREAMBULO")):
                headings.append((hm.start(), level, title))

        def context_at(pos: int) -> Dict[str, str]:
            ctx = {"libro": "", "titulo": "", "chapter": "", "seccion": ""}
            for h_pos, lvl, title in headings:
                if h_pos > pos:
                    break
                if lvl == 2:
                    ctx["libro"] = title
                    ctx["titulo"] = ctx["chapter"] = ctx["seccion"] = ""
                elif lvl == 3:
                    ctx["titulo"] = title
                    ctx["chapter"] = ctx["seccion"] = ""
                elif lvl == 4:
                    ctx["chapter"] = title
                    ctx["seccion"] = ""
                elif lvl == 5:
                    ctx["seccion"] = title
            return ctx

        chunks: List[Dict[str, Any]] = []
        for match in RE_ART_BLOCK.finditer(markdown_text):
            art_num = int(match.group(1))
            hint = (match.group(2) or "").strip()
            body = match.group(3).strip()
            if not body:
                continue

            ctx = context_at(match.start())
            hierarchy_parts = [p for p in (ctx["libro"], ctx["titulo"], ctx["chapter"], ctx["seccion"]) if p]
            hierarchy_str = " > ".join(hierarchy_parts) if hierarchy_parts else instrument_type
            art_label = f"Artículo {art_num}" + (f" - {hint}" if hint else "")
            page_num = page_map.get(art_num, 1)

            sub_bodies = self._split_oversized_body(body)
            total_parts = len(sub_bodies)
            for idx, part_body in enumerate(sub_bodies, start=1):
                clause_label = "Completo" if total_parts == 1 else f"Parte {idx}/{total_parts}"
                vig_tag = f"{estado_vigencia} {anio_norma}".strip()
                contextual_text = f"[{doc_stem} | {rama_derecho} | {vig_tag} | {hierarchy_str} | {art_label}]\n{part_body}"
                chunk_sha256 = hashlib.sha256(part_body.encode("utf-8")).hexdigest()
                chunks.append({
                    "id": f"{doc_stem}_art_{art_num}_{idx}",
                    "document_id": doc_stem,
                    "instrument_type": instrument_type,
                    "rama_derecho": rama_derecho,
                    "estado_vigencia": estado_vigencia,
                    "anio_norma": anio_norma,
                    "gaceta_oficial": gaceta,
                    "fecha_publicacion": fecha,
                    "hash_pdf_sha256": pdf_sha256,
                    "hash_md_sha256": md_sha256,
                    "chunk_sha256": chunk_sha256,
                    "libro": ctx["libro"],
                    "titulo": ctx["titulo"],
                    "chapter": ctx["chapter"] or ctx["titulo"] or "General",
                    "seccion": ctx["seccion"],
                    "article": art_label,
                    "article_number": art_num,
                    "clause": clause_label,
                    "page_number": page_num,
                    "content": part_body,
                    "text": contextual_text,
                    "legal_metadata": {
                        "instrumento": instrument_type,
                        "rama_derecho": rama_derecho,
                        "estado_vigencia": estado_vigencia,
                        "anio_norma": anio_norma,
                        "gaceta_oficial": gaceta,
                        "fecha_publicacion": fecha,
                        "hash_pdf_sha256": pdf_sha256,
                    },
                    "chain_of_custody": {
                        "source_sha256": pdf_sha256,
                        "md_sha256": md_sha256,
                        "chunk_sha256": chunk_sha256,
                        "audit_hmac_sha256": str(meta.get("audit_hmac_sha256", "")),
                        "rama_derecho": rama_derecho,
                        "estado_vigencia": estado_vigencia,
                        "anio_norma": anio_norma,
                        "ingested_utc": ingested_utc,
                        "standard": estandar_forense,
                    },
                })

        if chunks:
            return chunks

        return self._chunk_non_article_document(
            markdown_text=markdown_text,
            doc_stem=doc_stem,
            instrument_type=instrument_type,
            rama_derecho=rama_derecho,
            estado_vigencia=estado_vigencia,
            anio_norma=anio_norma,
            gaceta=gaceta,
            fecha=fecha,
            pdf_sha256=pdf_sha256,
            md_sha256=md_sha256,
            estandar_forense=estandar_forense,
            ingested_utc=ingested_utc,
        )

    def _chunk_non_article_document(
        self,
        markdown_text: str,
        doc_stem: str,
        instrument_type: str,
        rama_derecho: str,
        estado_vigencia: str,
        anio_norma: str,
        gaceta: str,
        fecha: str,
        pdf_sha256: str,
        md_sha256: str,
        estandar_forense: str,
        ingested_utc: str,
    ) -> List[Dict[str, Any]]:
        """
        Chunking estructural por secciones/párrafos para expedientes penales, sentencias TSJ,
        escrituras, informes periciales y manuales forenses que no usan numeración por artículos.
        """
        body = markdown_text
        if body.startswith("---\n"):
            end_fm = body.find("\n---\n", 4)
            if end_fm > 0:
                body = body[end_fm + 5 :]
        sep = body.find("\n---\n")
        if sep >= 0 and "PROCESAMIENTO ESTRUCTURADO" in body[:sep]:
            body = body[sep + 5 :]
        body = body.strip()
        if len(body) < 40:
            return []

        section_limit = min(self.max_chars, 2400)
        sections: List[tuple[str, str]] = []
        current_title = "Documento"
        current_lines: List[str] = []

        for line in body.splitlines():
            m = re.match(r"^(#{2,5})\s+(.+)$", line.strip())
            if m:
                sec_body = "\n".join(current_lines).strip()
                if len(sec_body) >= 40:
                    sections.append((current_title, sec_body))
                current_title = m.group(2).strip()[:90]
                current_lines = []
            else:
                current_lines.append(line)
        tail_body = "\n".join(current_lines).strip()
        if len(tail_body) >= 40:
            sections.append((current_title, tail_body))

        if not sections:
            sections = [("Documento", body)]

        chunks: List[Dict[str, Any]] = []
        sec_idx = 0
        old_max = self.max_chars
        self.max_chars = section_limit
        try:
            for title, sec_body in sections:
                parts = self._split_oversized_body(sec_body)
                total_parts = len(parts)
                for p_idx, part_body in enumerate(parts, start=1):
                    if len(part_body.strip()) < 30:
                        continue
                    sec_idx += 1
                    clause_label = "Completo" if total_parts == 1 else f"Parte {p_idx}/{total_parts}"
                    sec_label = f"Sección {sec_idx} - {title}"
                    vig_tag = f"{estado_vigencia} {anio_norma}".strip()
                    contextual_text = f"[{doc_stem} | {rama_derecho} | {vig_tag} | {instrument_type} | {sec_label}]\n{part_body}"
                    chunk_sha256 = hashlib.sha256(part_body.encode("utf-8")).hexdigest()
                    chunks.append({
                        "id": f"{doc_stem}_sec_{sec_idx}",
                        "document_id": doc_stem,
                        "instrument_type": instrument_type,
                        "rama_derecho": rama_derecho,
                        "estado_vigencia": estado_vigencia,
                        "anio_norma": anio_norma,
                        "gaceta_oficial": gaceta,
                        "fecha_publicacion": fecha,
                        "hash_pdf_sha256": pdf_sha256,
                        "hash_md_sha256": md_sha256,
                        "chunk_sha256": chunk_sha256,
                        "libro": "",
                        "titulo": title,
                        "chapter": title,
                        "seccion": sec_label,
                        "article": sec_label,
                        "article_number": None,
                        "clause": clause_label,
                        "page_number": 1,
                        "content": part_body,
                        "text": contextual_text,
                        "legal_metadata": {
                            "instrumento": instrument_type,
                            "rama_derecho": rama_derecho,
                            "estado_vigencia": estado_vigencia,
                            "anio_norma": anio_norma,
                            "gaceta_oficial": gaceta,
                            "fecha_publicacion": fecha,
                            "hash_pdf_sha256": pdf_sha256,
                        },
                        "chain_of_custody": {
                            "source_sha256": pdf_sha256,
                            "md_sha256": md_sha256,
                            "chunk_sha256": chunk_sha256,
                            "audit_hmac_sha256": "",
                            "rama_derecho": rama_derecho,
                            "estado_vigencia": estado_vigencia,
                            "anio_norma": anio_norma,
                            "ingested_utc": ingested_utc,
                            "standard": estandar_forense,
                        },
                    })
        finally:
            self.max_chars = old_max

        return chunks
