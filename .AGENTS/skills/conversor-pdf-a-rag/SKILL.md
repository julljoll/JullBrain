---
name: JullBrain-conversor-pdf-a-rag
description: Skill experto en ingeniería de ingesta forense PDF/Imagen/Word a Markdown y JSON Legal-RAG usando IBM Docling (Auto GPU/CPU), EasyOCR español / RapidOCR PyTorch, IBM Data Prep Kit (DPK) y puerta forense de completitud Error Cero. Úsalo al procesar leyes, expedientes judiciales, escrituras o imágenes en RAG/, depurar OCR corrupto, optimizar lotes o auditar docling_converter.py y cli.py.
---

# 📄 JullBrain — Ingeniería Experta de Ingesta Forense PDF/Imagen → `.md` & `.json` RAG

Gobierna [`jullbrain/transforms/docling_converter.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/docling_converter.py), [`jullbrain/dpk_framework.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/dpk_framework.py) y [`convert_normativas.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/convert_normativas.py).

---

## 1. Estándar Forense de Ingesta (Cero Alucinaciones desde la Fuente)
Un sistema RAG jurídico solo es tan confiable como el `.md` y `.json` que lo alimentan. Todo documento en `RAG/datos_brutos/` (leyes vigentes, códigos históricos, sentencias, expedientes penales/civiles/mercantiles/tributarios, escrituras e imágenes periciales) debe atravesar **6 controles obligatorios**:

1. **Integridad Binaria y Custodia Pre-Ingesta (`ISO/IEC 27037:2012`):**
   - Verificación `validate_pdf_magic_bytes()` (`%PDF-`) antes de invocar Docling.
   - Cálculo de `SHA-256` del documento fuente **antes y después** de la conversión (garantiza que la evidencia original nunca fue alterada).
2. **Diagnóstico Inteligente de OCR (`detect_pdf_needs_ocr` + `assess_text_ocr_quality`):**
   - Muestrea hasta **20 páginas distribuidas** de principio a fin (evita falsos negativos en PDFs con portada digital + cuerpo escaneado).
   - Mide cobertura raster `_page_image_coverage(page) >= 75%` y evalúa ruido léxico de capas OCR antiguas corruptas (`garbage_ratio >= 0.012` o `corrupt_token_ratio >= 0.10`).
   - Solo omite OCR si **`>= 80%`** de las páginas muestreadas tienen texto digital limpio; de lo contrario activa `force_full_page_ocr=True`.
3. **Motor OCR Adaptativo en Español (Auto GPU / CPU):**
   - Prioritario: `EasyOcrOptions(lang=["es"], use_gpu=auto, model_storage_directory="RAG/modelos_ia/easyocr")` (preserva tildes `á, é, í, ó, ú` y `ñ`, pesos sellados con SHA-256).
   - Fallback automático: `RapidOcrOptions(backend="torch", force_full_page_ocr=...)` si `easyocr` no está disponible o `onnxruntime` falla en Windows.
   - Soporte completo de imágenes (`InputFormat.IMAGE`: `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.bmp`, `.webp`) con OCR obligatorio.
4. **Prohibición de Fallback Silencioso y Puerta Forense de Completitud (`check_md_completeness`):**
   - **Prohibido** capturar fallos de OCR y degradar silenciosamente a `do_ocr=False`.
   - Bloquea guardar `.md` vacíos (`<50 chars`), con densidad anómala (`<100 chars/pág` en PDFs `>=5` págs), truncados (`<50%` del texto PDF), con OCR corrupto o con colapso de artículos `>=1.000` (`>=10` veces `###### Articulo 1`).
   - Todo archivo fallido o corrupto retorna código de salida `1` y queda marcado en el orquestador como **`🔴 No convertido [Corrupto]`**.
5. **Optimización de Recursos y Controles en Vivo:**
   - Modos dedicados: `--only-text` / `--no-ocr` (PDFs digitales y Word a máxima velocidad) vs `--only-ocr` / `--force-ocr` (imágenes y escaneados en lotes de máx. `5` págs).
   - Barra de progreso con **ETA**, controles interactivos `[P]` Pausar, `[R]` Reanudar y `[C]` Cancelar (código `130`), con checkpoints aislados por modo (`chunk_ocr_*.json` vs `chunk_txt_*.json`) en `.conversion_cache/`.
6. **Emisión Dual Trazable (`.md` + `.json` + `normativas_chunks/`):**
   - Cada documento produce:
     - `.md` con YAML frontmatter OKF + encabezado canónico + jerarquía legal + texto íntegro (footer vacío).
     - `.json` de chunks atómicos/estructurales **sellados individualmente con `chunk_sha256`, `hash_pdf_sha256`, `hash_md_sha256` y `audit_hmac_sha256`**.

---

## 2. Comandos Operativos de Referencia
```powershell
# Conversión rápida solo de PDFs digitales y Word (sin OCR)
.\orquestador_JullBrain.bat --solo-texto

# Conversión dedicada de imágenes y PDFs escaneados / OCR corrupto
.\orquestador_JullBrain.bat --solo-ocr

# Purgar y marcar archivos corruptos como No Convertidos
.\orquestador_JullBrain.bat --marcar-corruptos

# Conversión puntual con control de modo
.\docling_env\Scripts\python.exe convert_normativas.py --single-file "RAG\datos_brutos\Civil\codigo-civil.pdf" --no-ocr
.\docling_env\Scripts\python.exe convert_normativas.py --single-file "RAG\datos_brutos\Caso Seniat Codigo 1904\18-23. Código Civil..pdf" --force-ocr
```
