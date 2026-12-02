---
name: JullBrain-openrag-workspace
description: Skill para el JullBrain OpenRAG Workspace (/ui estilo AnythingLLM), el motor GraniteLegalRAGEngine, OpenRAGAdapter, LocalHybridIndexer, NotebookManager y los endpoints REST Zero-Trust en jullbrain/interfaces/api.py. Úsalo al modificar la interfaz web de cuadernos, el panel de Control IA Local IBM, el semáforo anti-alucinación o la indexación híbrida BM25 + k-NN RRF.
---

# 🧠 JullBrain — OpenRAG Workspace (Cuadernos estilo AnythingLLM — `v0.4.0`)

Este skill gobierna la interfaz web y capa de orquestación RAG de **JullBrain v0.4.0** sobre el puerto `:8080`.

---

## 1. Arquitectura de Componentes

| Componente | Archivo | Responsabilidad |
| :--- | :--- | :--- |
| **Frontend SPA (3 Paneles)** | [`jullbrain/interfaces/static/index.html`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/static/index.html), `styles.css`, `app.js` | Cuadernos SHA-256 + Control IA IBM (izq.), Chat con Semáforo + Citas (centro), Fuentes/PDF/Notas/Auditoría (der.). |
| **API REST Zero-Trust** | [`jullbrain/interfaces/api.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/interfaces/api.py) | Sirve `/ui`, `/static`, `/api/v1/ibm/*`, `/api/v1/notebooks/*`, `/api/v1/query`, `/api/v1/audit` y `/api/v1/openrag/sync/*`. |
| **Adaptador IBM OpenRAG** | [`jullbrain/granite/openrag_adapter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/openrag_adapter.py) | Modo `embedded` (local CPU por defecto) y modo `external` (servidor IBM OpenRAG con Langflow + OpenSearch). |
| **Motor RAG Determinista** | [`jullbrain/granite/rag_engine.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/granite/rag_engine.py) | Inferencia `granite3.3:8b` (`T=0.0`, `seed=42`), fallback extractivo offline y verificación post-generación `verify_groundedness()`. |
| **Indexador y Cuadernos** | [`jullbrain/retrieval/hybrid_indexer.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/hybrid_indexer.py) · [`notebook_manager.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/retrieval/notebook_manager.py) | BM25 español + Coseno `768d` + RRF + Reranker, sellado SHA-256, `Pin to Notes`, historial `chat_history.json` y borrado con rollback. |

---

## 2. Reglas de Seguridad, Gobernanza y UI (No Negociables)

1. **Gobernanza Estricta IBM (`POST /api/v1/ibm/config`):**
   - Solo se aceptan modelos validados por `is_ibm_model_allowed()` (`ibm-granite/*`, `ibm/granite*`, `granite3*`, etc.); cualquier modelo externo retorna HTTP `400`.
   - `granite_temperature` debe permanecer en `[0.0, 0.1]` (`validate_temperature()`); valores mayores retornan HTTP `400`.
2. **CSP Estricta y Prevención XSS en `jullbrain/interfaces/static/`:**
   - La API aplica `Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'`.
   - Prohibido usar `<script>` o `<style>` inline, atributos `onclick="..."` o `innerHTML` con contenido de usuario/LLM; usar exclusivamente `addEventListener` y `textContent`.
3. **Semáforo Obligatorio en cada Respuesta:**
   - 🟢 `#00FF41` (`GROUNDED_OK`): citas verificadas contra los chunks recuperados.
   - 🟡 `#FECF06` (`ABSTENTION_VERIFIED`): sin evidencia suficiente; abstención explícita.
   - 🔴 `#FF3B30` (`GUARDIAN_BLOCKED` / `MISGROUNDING_DETECTED`): bloqueo por Prompt Injection/HAP o reemplazo de cita no respaldada.
4. **Pruebas QA 100% Aisladas:**
   - Toda prueba en `tests/` debe usar `tempfile.TemporaryDirectory()` y parchear en memoria `default_notebook_manager`, `default_hybrid_indexer`, `default_audit_logger`, `default_openrag_adapter` y `app.state.config_path` para no contaminar `RAG/notebooks_db/` ni `logs/audit_forensic.jsonl`.
