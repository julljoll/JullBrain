---
name: JullBrain-controlador-iniciador-bat
description: Skill experto para administrar, blindar y evolucionar orquestador_JullBrain.bat, Idea-Principal/header_canonico.bat y la autoconfiguración adaptativa de hardware (GPU compatible / CPU) en configuracion_hardware.py. Úsalo para modificar el .bat, resolver errores de consola Windows, auditar perfiles GPU/CPU/RAM/Python 3.12-3.14, gestionar modos --analizar-expediente/--solo-texto/--solo-ocr/--marcar-corruptos o validar el encabezado canónico.
---

# 🚀 JullBrain — Controlador Experto del Iniciador Maestro y Hardware Adaptativo

Gobierna [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat), [`Idea-Principal/header_canonico.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/Idea-Principal/header_canonico.bat), [`Idea-Principal/parser_header_canonico.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/Idea-Principal/parser_header_canonico.py) y [`jullbrain/runtime/configuracion_hardware.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/configuracion_hardware.py) en **JullBrain & UMIF v1.0.0**.

---

## 1. Arquitectura de Arranque Universal y Cadena de Custodia Inicial
Antes de abrir la consola de operaciones o procesar cualquier expediente judicial, el iniciador maestro debe garantizar **portabilidad universal** y **trazabilidad forense**:

1. **Fase `[1/4]` (25%) — Prueba Real de Hardware (`configuracion_hardware.py --emit-env`):**
   - Ejecuta prueba real de tensor en PyTorch (`CUDA`/`ROCm` y `Apple MPS`):
     - Si existe **GPU compatible**, asigna `JULLBRAIN_DEVICE=cuda` (o `mps`), `JULLBRAIN_USE_GPU=1` y perfil `gpu_acelerado` (`batch_pages=15–20`).
     - Si no existe GPU compatible (o si `JULLBRAIN_FORCE_CPU=1` / `JULLBRAIN_ENV=oracle_free_tier`), realiza fallback automático a **CPU** clasificando el equipo en `ligero` (`<8.5 GB`, lote `5`), `estandar` (`8.5–16.5 GB`, lote `10`), `alto_rendimiento` (`>16.5 GB`, lote `15`) u `oracle_arm64_free`.
   - Exporta hilos óptimos (`OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `TORCH_NUM_THREADS`, `DOCLING_NUM_THREADS`) y variables **Zero-Telemetry** (`HF_HUB_DISABLE_TELEMETRY=1`, `DO_NOT_TRACK=1`, `ANONYMIZED_TELEMETRY=False`).
2. **Fase `[2/4]` (50%) — Entorno Virtual Soberano (`docling_env`):**
   - Localiza Python `3.12–3.14` (priorizando `pythoncore-3.12-64` y filtrando el stub `WindowsApps\python.exe`).
3. **Fase `[3/4]` (75%) — Dependencias IBM y Bóveda Local (`RAG/modelos_ia/`):**
   - Configura `HF_HOME`, `SENTENCE_TRANSFORMERS_HOME`, `EASYOCR_MODULE_PATH`, `TORCH_HOME`, `OLLAMA_MODELS` y solo activa `DOCLING_ARTIFACTS_PATH` si existen `*.safetensors` locales.
4. **Fase `[4/4]` (100%) — Despacho de Modos Optimizados:**
   - Interactivo completo (`orquestador.py`, opciones `[0–14]`, con Opción `[14] ⚖️ Analizar Expediente Judicial Escaneado` forzando `modo="ocr"`, verificando en tiempo constante que el PDF en bruto no cambió tras Docling y sellando `sello_forense_*.json` + dictámenes en `RAG/dictamenes_preliminares/`) o modos directos: `--analizar-expediente [carpeta|archivo] [--ocr]`, `--solo-texto`, `--solo-ocr`, `--marcar-corruptos`, `--web`, `--qa`, `--audit`.

---

## 2. Reglas Críticas No Negociables para Scripts `.bat` en Windows
1. **Tecnologías prohibidas en el encabezado canónico:** `Claude`, `OpenAI`, `ChatGPT`, `Qwen`, `Streamlit`, `Chocolatey`, `BGE-M3`, `OpenWebUI`.
2. **Escapado estricto en `cmd.exe`:**
   - Escapar siempre `|` como `^|`, `&` como `^&` y `>` como `^>` dentro de `echo`.
   - Prohibido usar paréntesis literales `()` sin escapar dentro de bloques `if (...) else (...)`.
   - Dentro de bloques `if (...)`, usar `if not errorlevel 1` (nunca `%errorlevel%` sin expansión retardada).
   - Para rutas con espacios (`c:\VS CODE\...`) en auto-elevación UAC: `Start-Process cmd.exe -ArgumentList '/k \"\"%~f0\" ELEVATED\"' -Verb RunAs`.
3. **Codificación obligatoria UTF-8 sin BOM + CRLF (`\r\n`):**
```powershell
$Path = "c:\VS CODE\CODIGO\JullBrain\orquestador_JullBrain.bat"
$Text = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8) -replace "`r?`n", "`r`n"
[System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding $False))
```
4. **Validación Canónica y Prueba de Humo Post-Edición (obligatorias):**
```powershell
.\docling_env\Scripts\python.exe Idea-Principal\parser_header_canonico.py orquestador_JullBrain.bat
cmd /c "echo 0 | ""c:\VS CODE\CODIGO\JullBrain\orquestador_JullBrain.bat"" ELEVATED"
```
