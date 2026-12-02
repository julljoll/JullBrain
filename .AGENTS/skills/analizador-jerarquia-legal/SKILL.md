---
name: JullBrain-analizador-jerarquia-legal
description: Skill especializado en jullbrain/transforms/legalizer.py y legal_chunker.py de JullBrain. Úsalo cuando artículos venezolanos no se detecten correctamente, la jerarquía LIBRO/TÍTULO/CAPÍTULO/SECCIÓN/Artículo/Parágrafo/Disposición esté mal anidada, o necesites ajustar el chunking atómico por artículo.
---

# ⚖️ JullBrain — Analizador de Jerarquía Legal Venezolana (`legalizer.py` & `legal_chunker.py`)

Gobierna [`jullbrain/transforms/legalizer.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legalizer.py) y [`jullbrain/transforms/legal_chunker.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/transforms/legal_chunker.py) en **JullBrain v1.0.0**.

## 1. Reglas de Espejo Documental y Anti-Alucinación
1. **Limpieza de Encabezados Repetidos de Gaceta Oficial (`strip_repeated_running_headers`)**: elimina cabeceras repetidas entre saltos de página sin suprimir contenido normativo.
2. **Jerarquía Completa**: `LIBRO > TÍTULO > CAPÍTULO > SECCIÓN > SUBSECCIÓN > Artículo > Parágrafo > Disposición > Anexo`, usando offsets exactos (`start_pos`) por artículo.
3. **Chunking Atómico 1:1 (`LegalArticleChunker`)**: cada artículo genera una unidad atómica íntegra sin mezclar normas distintas.
4. **Verificación**: `.\docling_env\Scripts\python.exe -m unittest discover tests -v`
