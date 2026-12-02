---
name: JullBrain-controlador-iniciador-bat
description: Skill para administrar, proteger y modificar la lógica visual, estructural y de autodiagnóstico CPU-Only de orquestador_JullBrain.bat en Google Antigravity. Úsalo siempre que el usuario pida modificar el .bat, arreglar problemas de consola en Windows, actualizar la detección de CPU/RAM/Python 3.12-3.14, verificar la bóveda local RAG/modelos_ia, o validar el encabezado canónico.
---

# 🚀 JullBrain — Controlador del Iniciador Maestro (`orquestador_JullBrain.bat`)

Este skill define las reglas para mantener [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat) y [`header_canonico.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/Idea-Principal/header_canonico.bat) en **JullBrain v0.4.0**.

## 1. Arquitectura CPU-Only (`v0.4.0`)
- Fuerza `CUDA_VISIBLE_DEVICES=` (vacío), `PYTORCH_ENABLE_MPS_FALLBACK=0`, `JULLBRAIN_ENV=local` y `JULLBRAIN_PORT=8080`.
- Configura hilos CPU (`OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `TORCH_NUM_THREADS`, `DOCLING_NUM_THREADS`) y variables de bóveda (`HF_HOME`, `SENTENCE_TRANSFORMERS_HOME`, `DOCLING_ARTIFACTS_PATH`, `TORCH_HOME`, `OLLAMA_MODELS`).
- Verifica `docling_env` sobre Python 3.12–3.14 e instala `requirements.txt` (PyTorch CPU-only) si falta alguna dependencia.
- Lanza [`orquestador.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador.py) (`jullbrain.interfaces.cli`).

## 2. Reglas Críticas No Negociables para Archivos `.bat`
1. **Prohibido usar GPU (`CUDA`/`DirectML`/`ROCm`), `Chocolatey`, `Streamlit` o `OpenWebUI`.**
2. **Prohibido usar paréntesis literales sin escapar dentro de bloques `if (...) else (...)`.**
3. **Codificación Obligatoria UTF-8 sin BOM + CRLF (`\r\n`)**:
```powershell
$Path = "c:\VS CODE\CODIGO\JullBrain\orquestador_JullBrain.bat"; $Text = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8); $Text = $Text -replace "`r?`n", "`r`n"; [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding $False))
```
4. **Validación Canónica Post-Edición**:
`.\docling_env\Scripts\python.exe Idea-Principal\parser_header_canonico.py orquestador_JullBrain.bat`
