---
name: JullBrain-conversor-pdf-a-rag
description: Pipeline maestro para convertir PDFs de leyes y normativas venezolanas en Markdown estructurado y chunks atómicos usando exclusivamente tecnología IBM (IBM Docling CPU-Only + IBM DPK + IBM Granite Embedding R2 + IBM Granite Guardian). Úsalo al procesar normativas en RAG/, optimizar Docling en CPU o depurar docling_converter.py, cpu_profiler.py y cli.py.
---

# 📄 JullBrain — Conversor PDF a RAG 100% IBM CPU-Only (`jullbrain/transforms/docling_converter.py`)

Este skill gobierna el pipeline de conversión documental de **JullBrain v1.0.0** operado desde **Google Antigravity**.

## 1. Arquitectura `RAG/` y Ejecución CPU-Only
- `CUDA_VISIBLE_DEVICES=""` y `AcceleratorOptions(device=AcceleratorDevice.CPU)` obligatorio en [`cpu_profiler.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/cpu_profiler.py) y [`docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py).
- **Auto-detección OCR (`detect_pdf_needs_ocr`)**: inspecciona páginas con PyMuPDF para desactivar OCR en PDFs digitales nativos y aplicar `EasyOcrOptions(lang=["es"], use_gpu=False)` solo en escaneados.
- **Pipeline IBM DPK (`IBMDataPrepPipeline`)**: `LegalHierarchyTransform` → `MetadataFrontmatterTransform` → `LegalArticleChunkerTransform` → `ForensicValidatorTransform` (`cross_validate_against_pdf`) → `GraniteGuardianTransform`.
- Bóveda local: `RAG/modelos_ia/docling/`.

## 2. Comandos Clave
```powershell
.\docling_env\Scripts\python.exe convert_normativas.py --bootstrap-models
.\docling_env\Scripts\python.exe convert_normativas.py
.\docling_env\Scripts\python.exe convert_normativas.py --single-file RAG\datos_brutos\Penal\ley.pdf
```
