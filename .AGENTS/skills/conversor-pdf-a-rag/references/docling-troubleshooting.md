# IBM Docling (CPU-Only) — Guía de Troubleshooting para JullBrain `v0.4.0`

> **Entorno Local (Windows CPU) y Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex`)**: JullBrain ejecuta `IBM Docling` exclusivamente en procesador (**CPU-Only**, `CUDA_VISIBLE_DEVICES=""`) con afinidad dinámica de hilos y pesos locales en `RAG/modelos_ia/docling`.

## 1. Optimización de Rendimiento en CPU (`docling_converter.py`)

En [`jullbrain/transforms/docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py), `build_cpu_converter()` configura `AcceleratorDevice.CPU`, `TableStructureOptions`, `EasyOcrOptions(lang=["es"], use_gpu=False)` y desactiva la generación de imágenes de página para ahorrar RAM:

```python
from docling.datamodel.pipeline_options import (
    AcceleratorDevice,
    AcceleratorOptions,
    EasyOcrOptions,
    PdfPipelineOptions,
    TableFormerMode,
    TableStructureOptions,
)

pipeline_options = PdfPipelineOptions(
    do_ocr=do_ocr,
    do_table_structure=True,
    table_structure_options=TableStructureOptions(mode=TableFormerMode.ACCURATE, do_cell_matching=True),
    generate_page_images=False,
    generate_picture_images=False,
    artifacts_path=Path("RAG/modelos_ia/docling"),
    accelerator_options=AcceleratorOptions(num_threads=cpu_threads, device=AcceleratorDevice.CPU),
)
if do_ocr:
    pipeline_options.ocr_options = EasyOcrOptions(lang=["es"], use_gpu=False)
```

## 2. Problemas Frecuentes y Soluciones

### 1. Descarga bloqueada en modo Air-Gapped (`HF_HUB_OFFLINE=1`)
Aprovisiona y sella previamente la bóveda local ejecutando:
```powershell
.\docling_env\Scripts\python.exe convert_normativas.py --bootstrap-models
```

### 2. Uso elevado de RAM en PDFs extensos o en OCI Always Free (24 GB RAM)
- Ajusta `"batch_pages"` (por defecto `15`) y `"table_mode": "fast"` dentro de `oracle_free_tier_profile` en [`pipeline_config.json`](file:///c:/VS%20CODE/CODIGO/JullBrain/pipeline_config.json).
- `detect_pdf_needs_ocr()` detecta automáticamente si el PDF tiene texto digital nativo para desactivar OCR y acelerar hasta 10x en CPU sin ruido OCR.

### 3. Error ABI en Windows (`_multiarray_umath.cp312-win_amd64.pyd` / Python 3.14 vs 3.12)
Si `docling_env` tiene extensiones compiladas `cp312` (`numpy`, `docling_parse`) pero apunta a Python 3.14, alinea el entorno a Python `3.12`:
```powershell
pymanager install 3.12
& "$env:LOCALAPPDATA\Python\pythoncore-3.12-64\python.exe" -m venv --upgrade docling_env
```
Y si algún paquete puntual conserva binario `cp314` (por ejemplo `pydantic-core`), reinstálalo para `cp312` con `--force-reinstall --no-deps`.

### 4. Fallo de OCR en páginas escaneadas deterioradas
El pipeline aplica fallback automático por lote: si `converter.convert()` falla con OCR activo, reintenta ese lote con `do_ocr=False` sin abortar el documento completo.
