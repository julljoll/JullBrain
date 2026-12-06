---
name: JullBrain-conversor-pdf-a-rag
description: Pipeline maestro para convertir PDFs de leyes y normativas venezolanas en Markdown estructurado y chunks atómicos usando exclusivamente tecnología IBM (IBM Docling CPU-Only + IBM DPK + IBM Granite Embedding R2 + IBM Granite Guardian). Úsalo al procesar normativas en RAG/, optimizar Docling en CPU o depurar docling_converter.py, cpu_profiler.py y cli.py.
---

# 📄 JullBrain — Conversor PDF a RAG 100% IBM Adaptativo GPU/CPU (`jullbrain/transforms/docling_converter.py`)

Este skill gobierna el pipeline de conversión documental de **JullBrain v1.0.0** operado desde **Google Antigravity**.

## 1. Arquitectura `RAG/` y Aceleración Adaptativa (GPU compatible / CPU)
- [`configuracion_hardware.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/configuracion_hardware.py) prueba primero si existe una GPU compatible (`CUDA`/`MPS`) y configura `AcceleratorOptions` + `EasyOcrOptions(lang=["es"], use_gpu=auto)` en [`docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py), con fallback automático a CPU.
- **Auto-detección OCR (`detect_pdf_needs_ocr`)**: inspecciona hasta 20 páginas con PyMuPDF para desactivar OCR en PDFs digitales limpios y aplicar `EasyOcrOptions(lang=["es"])` (o fallback `RapidOcrOptions(backend="torch")`) en escaneados, imágenes o PDFs con capa OCR heredada corrupta.
- **Pipeline IBM DPK (`IBMDataPrepPipeline`)**: `LegalHierarchyTransform` → `MetadataFrontmatterTransform` → `LegalArticleChunkerTransform` → `ForensicValidatorTransform` (`cross_validate_against_pdf`) → `GraniteGuardianTransform`.
- Bóveda local: `RAG/modelos_ia/docling/` y `RAG/modelos_ia/easyocr/`.

## 2. Comandos Clave
```powershell
.\docling_env\Scripts\python.exe convert_normativas.py --bootstrap-models
.\docling_env\Scripts\python.exe convert_normativas.py
.\docling_env\Scripts\python.exe convert_normativas.py --single-file RAG\datos_brutos\Penal\ley.pdf
```
