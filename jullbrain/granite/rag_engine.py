"""
jullbrain/granite/rag_engine.py — Motor de Inferencia Jurídica IBM Granite 3.3 + Guardian 6D
============================================================================================
Ejecuta inferencia RAG estrictamente determinista (`temperature` en `[0.0, 0.1]`, `seed=42`)
con `IBM Granite 3.3` vía Ollama local y verificación obligatoria post-generación
(`Groundedness Check`) de IBM Granite Guardian para erradicar alucinaciones.
Si Ollama local no está disponible, aplica síntesis extractiva 100% anclada a los fragmentos.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any, Dict, List, Optional

from jullbrain.config import is_ibm_model_allowed, load_pipeline_config, validate_temperature
from jullbrain.security.guardian_guardrail import default_guardian_guardrail

ABSTENTION_TEXT = "No encontré evidencia suficiente en los documentos cargados para responder esta pregunta."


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
            citations.append({
                "documento": chunk.get("document_id", "N/A"),
                "gaceta_oficial": chunk.get("gaceta_oficial", ""),
                "pagina": chunk.get("page_number", 1),
                "capitulo": chunk.get("chapter", "N/A"),
                "articulo": chunk.get("article", "N/A"),
                "article_number": chunk.get("article_number"),
                "clausula": chunk.get("clause", "Completo"),
                "fragmento_literal": content[:240] + ("..." if len(content) > 240 else ""),
                "nivel_confianza_pct": conf,
                "reranker_score": round(score, 4),
            })
        return citations

    def _build_extractive_response(self, chunks: List[Dict[str, Any]], citations: List[Dict[str, Any]]) -> str:
        top = chunks[0]
        art = top.get("article", "artículo normativo")
        doc = top.get("document_id", "expediente")
        page = top.get("page_number", 1)
        body = str(top.get("content", "")).strip()

        lines = [
            "### Respuesta Basada en Evidencia Documental (Anclaje Determinista)",
            "",
            f"De acuerdo con lo dispuesto en el **{art}** del documento **{doc}** (Página {page}):",
            "",
            f'> "{body}"',
            "",
            "#### Citas y Trazabilidad Legal:",
        ]
        for c in citations:
            lines.append(
                f"- **{c['documento']}** | Pág. {c['pagina']} | {c['articulo']} | Confianza: `{c['nivel_confianza_pct']}%`"
            )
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
            context_blocks.append(
                f"[FRAGMENTO {idx}] Documento: {c.get('document_id', 'N/A')} | "
                f"Pág: {c.get('page_number', 1)} | {c.get('article', 'N/A')}\n"
                f"{str(c.get('content', '')).strip()}"
            )
        context_text = "\n\n".join(context_blocks)
        prompt = (
            "Eres el Asistente Jurídico-Forense JullBrain (UMIF Venezuela), impulsado por IBM Granite.\n"
            "REGLAS INQUEBRANTABLES:\n"
            "1. Responde EXCLUSIVAMENTE con base en la evidencia documental proporcionada abajo.\n"
            "2. Cita únicamente números de Artículo que aparezcan literalmente en los fragmentos.\n"
            "3. No inventes normas, jurisprudencia ni hechos. Si falta evidencia, responde exactamente:\n"
            f"   '{ABSTENTION_TEXT}'\n\n"
            f"EVIDENCIA DOCUMENTAL:\n{context_text}\n\n"
            f"CONSULTA:\n{user_query}\n\nRESPUESTA JURÍDICA ANCLADA:"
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
            return {
                "evidence_found": False,
                "response": ABSTENTION_TEXT,
                "citations": [],
                "model_used": model_name,
                "inference_mode": "abstention_mandatory",
                "guardian_audit": audit,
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
            return {
                "evidence_found": True,
                "response": (
                    "⚠️ **[IBM Granite Guardian] Se bloqueó una cita no verificada del LLM y se sustituyó por "
                    "evidencia literal anclada:**\n\n" + fallback_text
                ),
                "citations": citations,
                "model_used": model_name,
                "inference_mode": "guardian_regrounded_fallback",
                "guardian_audit": {
                    **fallback_audit,
                    "llm_misgrounding_blocked": audit.get("unverified_articles", []),
                },
            }

        return {
            "evidence_found": True,
            "response": generated,
            "citations": citations,
            "model_used": model_name,
            "inference_mode": inference_mode,
            "guardian_audit": audit,
        }


default_granite_rag_engine = GraniteLegalRAGEngine()
