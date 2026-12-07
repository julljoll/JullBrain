# IBM Docling (Auto GPU / CPU) — Guía de Troubleshooting para JullBrain `v1.0.0`

> **Entorno Local (Auto GPU compatible / CPU) y Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 CPU)**: JullBrain ejecuta `IBM Docling` detectando automáticamente si existe **GPU compatible** (`CUDA` / `MPS`) mediante prueba real de tensor en [`configuracion_hardware.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/configuracion_hardware.py) y aplicando fallback transparente a **CPU** cuando no existe GPU o en OCI Always Free ARM64.

## 1. Configuración Adaptativa y OCR en Español (`docling_converter.py`)

En [`jullbrain/transforms/docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py), `build_cpu_converter()` resuelve dinámicamente el acelerador (`AcceleratorDevice.CUDA` / `MPS` / `CPU`), activa `EasyOcrOptions(lang=["es"], use_gpu=auto, model_storage_directory="RAG/modelos_ia/easyocr")` (con fallback automático a `RapidOcrOptions(backend="torch")`) y solo fija `artifacts_path` cuando existen pesos `*.safetensors` en `RAG/modelos_ia/docling/`:

```python
accel_device = _resolve_docling_accelerator(AcceleratorDevice)
accel = AcceleratorOptions(num_threads=threads, device=accel_device)

pdf_opts = PdfPipelineOptions(
    accelerator_options=accel,
    do_ocr=do_ocr,
    do_table_structure=True,
    table_structure_options=TableStructureOptions(mode=tf_mode, do_cell_matching=True),
    generate_page_images=False,
    generate_picture_images=False,
)
if do_ocr:
    pdf_opts.ocr_options = _build_easyocr_cpu_options(["es"], force_full_page_ocr=force_full_page_ocr)
```

## 2. Problemas Frecuentes y Soluciones Forenses

### 1. Error `Missing safe tensors file: ...\RAG\modelos_ia\docling\model.safetensors`
Si `RAG/modelos_ia/docling/` solo contiene `.gitkeep` y se fuerza `DOCLING_ARTIFACTS_PATH`, Docling intenta carga offline sin pesos. `configuracion_hardware.py` y `docling_converter.py` limpian `DOCLING_ARTIFACTS_PATH` automáticamente si no hay `*.safetensors`, descargando en `HF_HOME` (`RAG/modelos_ia/huggingface/`). Para precargar la bóveda offline:
```powershell
.\docling_env\Scripts\python.exe convert_normativas.py --bootstrap-models
```

### 2. `DLL load failed while importing onnxruntime_pybind11_state` en Windows
`docling_converter.py` prioriza `EasyOCR` (`lang=["es"]`) y, si usa `RapidOCR`, verifica `import onnxruntime` antes; si falla la DLL en Windows, conmuta automáticamente a `RapidOcrOptions(backend="torch")`.

### 3. PDFs escaneados o con capa OCR heredada corrupta (Puerta Error Cero)
- **Prohibido el fallback silencioso sin OCR (`do_ocr=False`):** si falla el OCR o la densidad extraída es `< 100 chars/pág` (en PDFs `>= 5` págs), el sistema **aborta** y marca el documento como `🔴 No convertido [Corrupto]` (`check_md_completeness()`) para impedir `.md` truncados.
- En la **Opción `[14]` (`--analizar-expediente`)**, los expedientes judiciales escaneados de hojas impresas fuerzan siempre `modo="ocr"` (`--force-ocr`) y verifican en tiempo constante (`hmac.compare_digest`) que el `SHA-256` del PDF en bruto no cambie tras Docling.

### 4. Uso elevado de RAM en PDFs extensos o en OCI Always Free (24 GB RAM)
- `configuracion_hardware.py` ajusta `JULLBRAIN_BATCH_PAGES` según perfil (`5` en `ligero` y lotes OCR, `10–15` en texto digital).
- Los controles en vivo `[P]` Pausar, `[R]` Reanudar y `[C]` Cancelar guardan checkpoints aislados por modo (`chunk_ocr_*.json` vs `chunk_txt_*.json`) en `.conversion_cache/`.

### 5. Error ABI en Windows (`_multiarray_umath.cp312-win_amd64.pyd` / Python 3.14 vs 3.12)
```powershell
pymanager install 3.12
& "$env:LOCALAPPDATA\Python\pythoncore-3.12-64\python.exe" -m venv --upgrade docling_env
```
