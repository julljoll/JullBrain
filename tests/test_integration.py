"""
tests/test_integration.py — Pruebas de Integración Docling CPU-Only & OpenRAG Adapter (v1.0.0)
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from jullbrain.granite.openrag_adapter import OpenRAGAdapter
from jullbrain.retrieval.hybrid_indexer import LocalHybridIndexer
from jullbrain.transforms.docling_converter import build_cpu_converter, detect_pdf_needs_ocr


class TestOpenRAGAndDoclingIntegration(unittest.TestCase):
    def test_openrag_adapter_embedded_query_cycle(self):
        from unittest.mock import patch
        import jullbrain.granite.openrag_adapter as orag_mod
        import jullbrain.security.audit_logger as audit_mod
        from jullbrain.security.audit_logger import AuditLogger

        with tempfile.TemporaryDirectory() as tmp:
            tmp_audit = AuditLogger(log_dir=Path(tmp) / "logs")
            with (
                patch.object(orag_mod, "default_audit_logger", tmp_audit),
                patch.object(audit_mod, "default_audit_logger", tmp_audit),
            ):
                indexer = LocalHybridIndexer(storage_dir=Path(tmp))
                adapter = OpenRAGAdapter(indexer=indexer)

                chunks = [
                    {
                        "id": "art_15",
                        "document_id": "Ley_Auditoria",
                        "article": "Artículo 15",
                        "article_number": 15,
                        "page_number": 2,
                        "content": "La auditoría interna verificará la cadena de custodia digital conforme a la ley.",
                    }
                ]
                count = adapter.index_notebook_documents("nb_int", "Ley_Auditoria", chunks, compute_embeddings=False)
                self.assertEqual(count, 1)

                res = adapter.query_notebook("nb_int", "¿Qué especifica el artículo 15 sobre auditoría interna?")
                self.assertTrue(res["guardian_safe"])
                self.assertTrue(res["evidence_found"])
                self.assertEqual(res["semaforo"]["status"], "GROUNDED_OK")

    def test_detect_pdf_needs_ocr_and_cpu_converter_config(self):
        import fitz

        with tempfile.TemporaryDirectory() as tmp:
            digital_pdf = Path(tmp) / "digital.pdf"
            doc = fitz.open()
            page = doc.new_page()
            page.insert_text(
                (72, 72),
                "GACETA OFICIAL. Artículo 1. Disposiciones generales de la ley orgánica de procedimiento administrativo y control fiscal." * 3,
            )
            doc.save(str(digital_pdf))
            doc.close()

            self.assertFalse(detect_pdf_needs_ocr(digital_pdf))
            conv = build_cpu_converter(do_ocr=False, table_mode="fast")
            self.assertIsNotNone(conv)


if __name__ == "__main__":
    unittest.main()
