---
name: JullBrain-validador-calidad-ocr
description: Skill experto en ciberseguridad forense, validación documental Error Cero (validator.py), cadena de custodia criptográfica inmutable HMAC-SHA256 (audit_logger.py) y guardrails cognitivos 6D IBM Granite Guardian (guardian_guardrail.py). Úsalo para ejecutar doble validación cruzada PDF vs MD, auditar la cadena de custodia probatoria, sellar la bóveda RAG/modelos_ia o blindar respuestas contra alucinaciones.
---

# 🛡️ JullBrain — Ciberseguridad Forense, Cadena de Custodia Inmutable y Anti-Alucinación 6D

Gobierna [`jullbrain/transforms/validator.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/validator.py), [`jullbrain/security/audit_logger.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/audit_logger.py), [`jullbrain/security/forensic_sync.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/forensic_sync.py) y [`jullbrain/security/guardian_guardrail.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/guardian_guardrail.py).

---

## 1. Estándares Forenses y Valor Probatorio de la Cadena de Custodia
A efectos jurídicos (ISO/IEC 27037:2012, ISO/IEC 27042:2015, ISO/IEC 42001, NIST AI RMF, RFC 3227 y Manual Único de Cadena de Custodia MP/CICPC 2017), la evidencia digital y todo dictamen preliminar deben demostrar **integridad, trazabilidad y no repudio**:

1. **Cadena de Custodia Inmutable (`audit_logger.py` → `logs/audit_forensic.jsonl`):**
   - Cada operación crítica (`DOCLING_CONVERSION`, `IBM_DPK_PIPELINE_EXECUTION`, `CORRUPT_MD_RESET`, `PRELIMINARY_LEGAL_OPINION`, `VAULT_SEAL`) registra `event_id`, `timestamp_utc`, `actor`, `document_sha256`, `prev_hash` y firma `hmac_sha256` verificada en tiempo constante (`hmac.compare_digest`).
   - Toda alteración de una línea histórica rompe el encadenamiento `prev_hash` y es detectada por `verify_log_integrity()`.
2. **Sellado Criptográfico de Artefactos (`SHA-256` en 4 niveles):**
   - **Nivel 1 (Fuente):** `hash_pdf_sha256` verificado antes y después de la ingesta (`validate_pdf_magic_bytes`).
   - **Nivel 2 (Documento MD):** `hash_md_sha256` del Markdown generado.
   - **Nivel 3 (Chunks JSON):** `chunk_sha256` por cada artículo/sección en `.json` y `normativas_chunks/`.
   - **Nivel 4 (Modelos IA):** `seal_and_verify_model_vault()` sella `.safetensors`, `.pth`, `.bin`, `.gguf`, `.onnx` y `.json` en `RAG/modelos_ia/vault_manifest_sha256.json`.

---

## 2. Doble Validación Cruzada Error Cero (`validator.py`)
- `validate_md_file(md_path, pdf_path)` + `cross_validate_against_pdf()` contrastan con `pymupdf` los artículos del PDF original contra el Markdown generado (incluyendo artículos `1.000–9.999` con punto de millar).
- Reporta saltos de secuencia, duplicados, artículos cortos (`< min_article_chars`), ausencia de YAML frontmatter y discrepancias PDF vs MD.

---

## 3. Ciberseguridad Cognitiva IBM Granite Guardian 6D (`guardian_guardrail.py`)
Cada consulta y dictamen preliminar atraviesa obligatoriamente 6 controles:
1. **Prompt Injection & Jailbreak:** bloquea intentos de ignorar leyes, fabricar sentencias o alterar expedientes.
2. **HAP / Integridad Forense:** bloquea solicitudes para destruir evidencia o manipular la cadena de custodia.
3. **PII Venezuela:** detecta y opcionalmente redacta Cédula (`V-/E-`), RIF, teléfonos y correos.
4. **Groundedness (`verify_groundedness`):** extrae todas las citas de artículos de la respuesta (incluyendo `Art. 1.955` → `1955`) y exige que **100% existan en los chunks recuperados**. Si hay cualquier cita no respaldada (`MISGROUNDING_DETECTED`), el sistema **degrada automáticamente** a evidencia literal verificada.
5. **Context Relevance & Answer Relevance:** exige abstención explícita cuando falta respaldo documental.
6. **Semáforo Obligatorio:** 🟢 `GROUNDED_OK` (`#00FF41`) · 🟡 `ABSTENTION_VERIFIED` (`#FECF06`) · 🔴 `GUARDIAN_BLOCKED` / `MISGROUNDING_DETECTED` (`#FF3B30`).

---

## 4. Comandos de Auditoría Forense
```powershell
# Doble validación cruzada del corpus RAG
.\docling_env\Scripts\python.exe -m jullbrain.transforms.validator RAG\Informacion_docling_rag

# Verificar integridad criptográfica de la cadena HMAC-SHA256 y la bóveda SHA-256
.\docling_env\Scripts\python.exe -c "from jullbrain.security.audit_logger import default_audit_logger; print(default_audit_logger.verify_log_integrity()); print(default_audit_logger.seal_and_verify_model_vault())"
```
