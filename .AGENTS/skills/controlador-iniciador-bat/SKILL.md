---
name: JullBrain-controlador-iniciador-bat
description: Skill para administrar, proteger y modificar la lógica visual, estructural y de autodiagnóstico CPU-Only de orquestador_JullBrain.bat en Google Antigravity. Úsalo siempre que el usuario pida modificar el .bat, arreglar problemas de consola en Windows, actualizar la detección de CPU/RAM/Python 3.12-3.14, verificar la bóveda local RAG/modelos_ia, o validar el encabezado canónico.
---

# 🚀 JullBrain — Controlador del Iniciador Maestro (`orquestador_JullBrain.bat`)

Este skill define las reglas para mantener [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat) y [`header_canonico.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/Idea-Principal/header_canonico.bat) en **JullBrain v1.0.0**.

## 1. Arquitectura Adaptativa Auto GPU / CPU (`v1.0.0`)
- Invoca `jullbrain.runtime.configuracion_hardware --emit-env` como paso `[1/4]` para probar compatibilidad real de GPU (`CUDA`/`MPS`) y seleccionar automáticamente GPU compatible o CPU como fallback.
- Configura hilos CPU (`OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `TORCH_NUM_THREADS`, `DOCLING_NUM_THREADS`), `JULLBRAIN_DEVICE`, `JULLBRAIN_BATCH_PAGES` y variables de bóveda (`HF_HOME`, `SENTENCE_TRANSFORMERS_HOME`, `DOCLING_ARTIFACTS_PATH`, `TORCH_HOME`, `OLLAMA_MODELS`, `EASYOCR_MODULE_PATH`).
- Verifica `docling_env` sobre Python 3.12–3.14 e instala `requirements.txt` si falta alguna dependencia.
- Lanza [`orquestador.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador.py) (`jullbrain.interfaces.cli`).

## 2. Reglas Críticas No Negociables para Archivos `.bat`
1. **Prohibido usar `Chocolatey`, `Streamlit` o `OpenWebUI`.**
2. **Prohibido usar paréntesis literales sin escapar dentro de bloques `if (...) else (...)`.**
3. **Codificación Obligatoria UTF-8 sin BOM + CRLF (`\r\n`)**:
```powershell
$Path = "c:\VS CODE\CODIGO\JullBrain\orquestador_JullBrain.bat"; $Text = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8); $Text = $Text -replace "`r?`n", "`r`n"; [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding $False))
```
4. **Validación Canónica Post-Edición**:
`.\docling_env\Scripts\python.exe Idea-Principal\parser_header_canonico.py orquestador_JullBrain.bat`
