---
name: JullBrain-openrag-workspace
description: Skill experto para el JullBrain OpenRAG Workspace (/ui estilo AnythingLLM), dictámenes preliminares jurídicos con cadena de custodia inmutable (rag_engine.py), OpenRAGAdapter, LocalHybridIndexer, NotebookManager y API REST Zero-Trust (api.py). Úsalo al modificar la interfaz web, los dictámenes preliminares basados en la ley, el semáforo anti-alucinación o los endpoints REST.
---

# 🧠 JullBrain — OpenRAG Workspace y Dictámenes Preliminares Jurídicos Verificados

Gobierna [`jullbrain/granite/rag_engine.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/rag_engine.py), [`jullbrain/interfaces/api.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/api.py), [`jullbrain/interfaces/static/`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/static/index.html), [`jullbrain/granite/openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py) y [`jullbrain/retrieval/notebook_manager.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/notebook_manager.py).

---

## 1. Estándar de Dictamen Preliminar Jurídico Basado en la Ley (`rag_engine.py`)
El sistema asiste en el análisis de **casos judiciales (penales, civiles, mercantiles, tributarios, administrativos, laborales, agrarios, constitucionales e informáticos)** emitiendo **Dictámenes Preliminares Jurídicos** con cero alucinación y trazabilidad probatoria completa:

1. **Parámetros Deterministas Obligatorios:**
   - Modelo exclusivamente IBM (`granite3.3:8b`, validado por `is_ibm_model_allowed()`).
   - Temperatura estricta en `[0.0, 0.1]`, `seed=42`, `top_p=0.05`, `repeat_penalty=1.15`.
   - Sondeo rápido Ollama (`GET /api/tags`, `1.5s`) + timeout configurable para generación (`JULLBRAIN_OLLAMA_TIMEOUT=120s`); si Ollama no está encendido, responde con **Dictamen Preliminar Extractivo 100% Anclado**.
2. **Estructura Obligatoria del Dictamen Preliminar:**
   - **I. Síntesis Preliminar Basada en Evidencia** (exclusivamente hechos/normas del cuaderno; abstención explícita si falta respaldo).
   - **II. Fundamento Normativo y Control de Vigencia** (cita literal indicando **documento**, **rama del derecho**, **vigencia `VIGENTE` vs `HISTORICO`** y **año**, prohibiendo confundir leyes derogadas/históricas con leyes vigentes).
   - **III. Trazabilidad de Citas** (documento, Gaceta Oficial, página, artículo/sección, `chunk_sha256` y nivel de confianza).
   - **IV. Sello de Cadena de Custodia Inmutable (`chain_of_custody`):** objeto JSON y pie forense con `query_sha256`, `response_sha256`, `sources_sha256`, `audit_event_id`, `audit_hmac_sha256`, `audit_prev_hash`, `timestamp_utc`, estándar `ISO/IEC 27037:2012 + ISO/IEC 27042:2015 + ISO/IEC 42001` y nota legal (Resolución CNJ n.° 332/2020: *"Dictamen preliminar asistido por IA; acelera el análisis y no sustituye la decisión judicial ni el criterio jurídico profesional"*).

---

## 2. Arquitectura Zero-Trust del Workspace (`/ui` :8080)
| Componente | Archivo | Reglas No Negociables |
| :--- | :--- | :--- |
| **API REST Zero-Trust** | [`api.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/api.py) | Rechaza modelos no-IBM y `temperature > 0.1` con HTTP `400`; exige `%PDF-` y `client_sha256` en `/api/v1/upload`; inyecta cabeceras CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`. |
| **Frontend SPA (3 Paneles)** | `jullbrain/interfaces/static/` | Prohibido `<script>`/`<style>` inline, `onclick` o `innerHTML` con salida de usuario/LLM; usar exclusivamente `addEventListener` y `textContent`. |
| **Cuadernos Forenses** | [`notebook_manager.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/notebook_manager.py) | Sellado `SHA-256` por documento, detección de manipulación (`NotebookIntegrityError`), `Pin to Notes`, historial `chat_history.json` y borrado con rollback. |
| **Pruebas QA Aisladas** | `tests/test_qa_offline.py` | Toda prueba usa `tempfile.TemporaryDirectory()` y parchea los singletons para jamás contaminar `RAG/notebooks_db/` ni `logs/audit_forensic.jsonl`. |
