---
name: JullBrain-validador-calidad-ocr
description: Skill para validator.py, audit_logger.py y guardian_guardrail.py de JullBrain. Úsalo para ejecutar doble validación cruzada contra el PDF original, auditar la cadena HMAC-SHA256 en logs/audit_forensic.jsonl o configurar guardrails 6D de IBM Granite Guardian.
---

# 🛡️ JullBrain — Validador Forense y Ciberseguridad IBM (`jullbrain/transforms/validator.py` · `jullbrain/security/`)

Integra validación documental (Principio 10: Error Cero) con ciberseguridad forense IBM en **JullBrain v0.4.0**.

1. **Doble Validación Cruzada ([`validator.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/validator.py))**: `validate_md_file()` + `cross_validate_against_pdf()` (PyMuPDF).
2. **Cadena Inmutable `HMAC-SHA256` ([`audit_logger.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/audit_logger.py))**: registros en `logs/audit_forensic.jsonl`, verificación `verify_log_integrity()`, sellado `seal_and_verify_model_vault()` y magic bytes `%PDF-`.
3. **Guardrails 6D + Semáforo ([`guardian_guardrail.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/security/guardian_guardrail.py))**: Prompt Injection, HAP, PII VE, Groundedness, Context/Answer Relevance (`audit_rag_response()`).
