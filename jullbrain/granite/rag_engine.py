"""
jullbrain/granite/rag_engine.py — Motor de Inferencia Jurídica IBM Granite 3.3 + Guardian 6D
============================================================================================
Ejecuta inferencia RAG estrictamente determinista (`temperature` en `[0.0, 0.1]`, `seed=42`)
con `IBM Granite 3.3` vía Ollama local y verificación obligatoria post-generación
(`Groundedness Check`) de IBM Granite Guardian para erradicar alucinaciones.
Si Ollama local no está disponible, aplica síntesis extractiva 100% anclada a los fragmentos.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from jullbrain.config import is_ibm_model_allowed, load_pipeline_config, validate_temperature
from jullbrain.security.guardian_guardrail import default_guardian_guardrail

ABSTENTION_TEXT = "No encontré evidencia suficiente en los documentos cargados para responder esta pregunta."
FORENSIC_DISCLAIMER = (
    "Dictamen preliminar asistido por IA (JullBrain & UMIF); acelera el análisis normativo "
    "y probatorio bajo estándares ISO/IEC 27037, 27042 y 42001, pero no sustituye la decisión "
    "judicial ni el criterio jurídico profesional (Resolución CNJ n.° 332/2020)."
)


class GraniteLegalRAGEngine:
    """Motor de síntesis jurídica determinista 100% IBM con verificación anti-alucinación."""

    def __init__(self, ollama_host: Optional[str] = None) -> None:
        self.ollama_host = (ollama_host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")

    def _build_citations(self, chunks: List[Dict[str, Any]], max_items: int = 5) -> List[Dict[str, Any]]:
        citations: List[Dict[str, Any]] = []
        for chunk in chunks[:max_items]:
            score = float(chunk.get("reranker_score", chunk.get("score", 0.90)))
            conf = min(100.0, round(score * 100, 1)) if score <= 1.0 else min(99.9, round(70.0 + min(score, 3.0) * 9.5, 1))
            content = str(chunk.get("content", "")).strip()
            chunk_sha = str(chunk.get("chunk_sha256", "") or hashlib.sha256(content.encode("utf-8")).hexdigest())
            citations.append({
                "documento": chunk.get("document_id", "N/A"),
                "rama_derecho": chunk.get("rama_derecho", "general"),
                "estado_vigencia": chunk.get("estado_vigencia", "VIGENTE"),
                "anio_norma": chunk.get("anio_norma", ""),
                "gaceta_oficial": chunk.get("gaceta_oficial", ""),
                "pagina": chunk.get("page_number", 1),
                "capitulo": chunk.get("chapter", "N/A"),
                "articulo": chunk.get("article", "N/A"),
                "article_number": chunk.get("article_number"),
                "clausula": chunk.get("clause", "Completo"),
                "hash_pdf_sha256": chunk.get("hash_pdf_sha256", ""),
                "chunk_sha256": chunk_sha,
                "fragmento_literal": content[:240] + ("..." if len(content) > 240 else ""),
                "nivel_confianza_pct": conf,
                "reranker_score": round(score, 4),
            })
        return citations

    def _build_chain_of_custody(
        self,
        user_query: str,
        response_text: str,
        citations: List[Dict[str, Any]],
        model_name: str,
        inference_mode: str,
    ) -> Dict[str, Any]:
        """Construye el bloque verificable de Cadena de Custodia Inmutable para efectos jurídicos."""
        return {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "standard": "ISO/IEC-27037:2012 + ISO/IEC-27042:2015 + ISO/IEC-42001 + NIST-AI-RMF",
            "query_sha256": hashlib.sha256(user_query.encode("utf-8")).hexdigest(),
            "response_sha256": hashlib.sha256(response_text.encode("utf-8")).hexdigest(),
            "model_used": model_name,
            "inference_mode": inference_mode,
            "sources_sha256": [
                {
                    "documento": c.get("documento", "N/A"),
                    "articulo": c.get("articulo", "N/A"),
                    "rama_derecho": c.get("rama_derecho", "general"),
                    "estado_vigencia": c.get("estado_vigencia", "VIGENTE"),
                    "anio_norma": c.get("anio_norma", ""),
                    "hash_pdf_sha256": c.get("hash_pdf_sha256", ""),
                    "chunk_sha256": c.get("chunk_sha256", ""),
                }
                for c in citations
            ],
            "audit_event_id": "",
            "audit_hmac_sha256": "",
            "audit_prev_hash": "",
            "disclaimer": FORENSIC_DISCLAIMER,
        }

    def _build_extractive_response(self, chunks: List[Dict[str, Any]], citations: List[Dict[str, Any]]) -> str:
        top = chunks[0]
        art = top.get("article", "artículo normativo")
        doc = top.get("document_id", "expediente")
        page = top.get("page_number", 1)
        rama = str(top.get("rama_derecho", "general")).upper()
        vigencia = str(top.get("estado_vigencia", "VIGENTE"))
        anio = str(top.get("anio_norma", "")).strip()
        vig_label = f"{vigencia} ({anio})" if anio else vigencia
        body = str(top.get("content", "")).strip()

        lines = [
            "### Dictamen Preliminar Basado en Evidencia Documental (Anclaje Determinista)",
            "",
            f"**I. Fundamento Principal:** De acuerdo con lo dispuesto en **{art}** del documento **{doc}** "
            f"(Rama: `{rama}` | Vigencia: `{vig_label}` | Página {page}):",
            "",
            f'> "{body}"',
            "",
        ]

        # Incluir hasta 2 piezas/artículos complementarios cuando aporten contexto probatorio o normativo adicional
        extras = chunks[1:3]
        if extras:
            lines.append("#### II. Evidencia y Normativa Complementaria Corroborada:")
            for ex in extras:
                ex_art = ex.get("article", "Sección")
                ex_doc = ex.get("document_id", "documento")
                ex_vig = f"{ex.get('estado_vigencia', 'VIGENTE')} {ex.get('anio_norma', '')}".strip()
                ex_body = str(ex.get("content", "")).strip()
                snippet = ex_body[:340] + ("..." if len(ex_body) > 340 else "")
                lines.append(f"- **{ex_doc}** ({ex_art} · `{ex_vig}` · Pág. {ex.get('page_number', 1)}): *\"{snippet}\"*")
            lines.append("")

        has_historico = any(str(c.get("estado_vigencia", "")).upper() == "HISTORICO" for c in citations)
        if has_historico:
            lines.extend([
                "> ⚠️ **Advertencia de Control de Vigencia:** Entre las fuentes citadas figura normativa clasificada como "
                "`HISTORICO` (derogada o pre-1950). Verifique su aplicabilidad temporal (*ratione temporis*) frente a la ley vigente.",
                "",
            ])

        sec_num = "III" if extras else "II"
        lines.append(f"#### {sec_num}. Citas Verificadas y Trazabilidad Forense:")
        for c in citations:
            c_vig = f"{c.get('estado_vigencia', 'VIGENTE')} {c.get('anio_norma', '')}".strip()
            sha_short = (c.get("chunk_sha256", "") or "")[:12]
            lines.append(
                f"- **{c['documento']}** | Rama: `{c.get('rama_derecho', 'general')}` | Vigencia: `{c_vig}` "
                f"| Pág. {c['pagina']} | {c['articulo']} | Chunk SHA-256: `{sha_short}...` | Confianza: `{c['nivel_confianza_pct']}%`"
            )
        lines.extend(["", f"> *{FORENSIC_DISCLAIMER}*"])
        return "\n".join(lines)

    def _call_ollama_granite(
        self,
        user_query: str,
        chunks: List[Dict[str, Any]],
        model_name: str,
        temperature: float,
        seed: int,
    ) -> Optional[str]:
        if not is_ibm_model_allowed(model_name):
            raise ValueError(f"Modelo LLM no autorizado (solo IBM Granite): {model_name}")
        safe_temp = validate_temperature(temperature)

        context_blocks = []
        for idx, c in enumerate(chunks[:5], start=1):
            c_vig = f"{c.get('estado_vigencia', 'VIGENTE')} {c.get('anio_norma', '')}".strip()
            context_blocks.append(
                f"[FRAGMENTO {idx}] Documento: {c.get('document_id', 'N/A')} | "
                f"Rama: {c.get('rama_derecho', 'general')} | Vigencia: {c_vig} | "
                f"Pág: {c.get('page_number', 1)} | {c.get('article', 'N/A')}\n"
                f"{str(c.get('content', '')).strip()}"
            )
        context_text = "\n\n".join(context_blocks)
        prompt = (
            "Eres el Asistente Jurídico-Forense JullBrain (UMIF Venezuela), impulsado por IBM Granite.\n"
            "Emite un DICTAMEN PRELIMINAR JURÍDICO riguroso para casos penales, civiles, mercantiles, tributarios y demás ramas.\n"
            "REGLAS INQUEBRANTABLES:\n"
            "1. Responde EXCLUSIVAMENTE con base en la evidencia documental proporcionada abajo.\n"
            "2. Cita únicamente números de Artículo que aparezcan literalmente en los fragmentos, indicando documento y vigencia (VIGENTE vs HISTORICO).\n"
            "3. Nunca mezcles una ley histórica/derogada con una vigente sin advertirlo explícitamente.\n"
            "4. No inventes normas, jurisprudencia ni hechos. Si falta evidencia, responde exactamente:\n"
            f"   '{ABSTENTION_TEXT}'\n\n"
            f"EVIDENCIA DOCUMENTAL:\n{context_text}\n\n"
            f"CONSULTA:\n{user_query}\n\nDICTAMEN PRELIMINAR JURÍDICO ANCLADO:"
        )

        payload = {
            "model": model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": safe_temp,
                "top_p": 0.05,
                "top_k": 20,
                "repeat_penalty": 1.15,
                "seed": seed,
            },
        }
        try:
            # Sondeo rápido (<1.5s) para confirmar si Ollama local está activo sin bloquear modo offline
            ping_req = urllib.request.Request(f"{self.ollama_host}/api/tags", method="GET")
            with urllib.request.urlopen(ping_req, timeout=1.5) as ping_resp:
                if ping_resp.status != 200:
                    return None

            gen_timeout = float(os.environ.get("JULLBRAIN_OLLAMA_TIMEOUT", "120"))
            req = urllib.request.Request(
                f"{self.ollama_host}/api/generate",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=gen_timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                answer = str(body.get("response", "")).strip()
                return answer or None
        except Exception:
            return None

    def generate_grounded_answer(
        self,
        user_query: str,
        retrieved_chunks: List[Dict[str, Any]],
        use_ollama: bool = True,
    ) -> Dict[str, Any]:
        """
        Genera respuesta jurídica verificada con Semáforo IBM Granite Guardian 6D.
        Nunca devuelve citas no respaldadas en `retrieved_chunks`.
        """
        cfg = load_pipeline_config()
        model_name = str(cfg.get("granite_model", "granite3.3:8b"))
        temperature = float(cfg.get("granite_temperature", 0.0))
        seed = int(cfg.get("granite_fixed_seed", 42))

        if not retrieved_chunks:
            audit = default_guardian_guardrail.audit_rag_response(user_query, [], ABSTENTION_TEXT)
            custody = self._build_chain_of_custody(user_query, ABSTENTION_TEXT, [], model_name, "abstention_mandatory")
            return {
                "evidence_found": False,
                "response": ABSTENTION_TEXT,
                "citations": [],
                "model_used": model_name,
                "inference_mode": "abstention_mandatory",
                "guardian_audit": audit,
                "chain_of_custody": custody,
            }

        citations = self._build_citations(retrieved_chunks)
        generated: Optional[str] = None
        inference_mode = "extractive_offline"

        if use_ollama:
            llm_out = self._call_ollama_granite(
                user_query=user_query,
                chunks=retrieved_chunks,
                model_name=model_name,
                temperature=temperature,
                seed=seed,
            )
            if llm_out:
                generated = llm_out
                inference_mode = "ollama_granite_local"

        if not generated:
            generated = self._build_extractive_response(retrieved_chunks, citations)

        audit = default_guardian_guardrail.audit_rag_response(user_query, retrieved_chunks, generated)

        # Principio 3: si el LLM alucina un artículo inexistente, degradar a síntesis extractiva verificada
        if audit.get("status") == "MISGROUNDING_DETECTED":
            fallback_text = self._build_extractive_response(retrieved_chunks, citations)
            fallback_audit = default_guardian_guardrail.audit_rag_response(user_query, retrieved_chunks, fallback_text)
            final_resp = (
                "⚠️ **[IBM Granite Guardian] Se bloqueó una cita no verificada del LLM y se sustituyó por "
                "evidencia literal anclada:**\n\n" + fallback_text
            )
            custody = self._build_chain_of_custody(
                user_query, final_resp, citations, model_name, "guardian_regrounded_fallback"
            )
            return {
                "evidence_found": True,
                "response": final_resp,
                "citations": citations,
                "model_used": model_name,
                "inference_mode": "guardian_regrounded_fallback",
                "guardian_audit": {
                    **fallback_audit,
                    "llm_misgrounding_blocked": audit.get("unverified_articles", []),
                },
                "chain_of_custody": custody,
            }

        custody = self._build_chain_of_custody(user_query, generated, citations, model_name, inference_mode)
        return {
            "evidence_found": True,
            "response": generated,
            "citations": citations,
            "model_used": model_name,
            "inference_mode": inference_mode,
            "guardian_audit": audit,
            "chain_of_custody": custody,
        }


default_granite_rag_engine = GraniteLegalRAGEngine()
