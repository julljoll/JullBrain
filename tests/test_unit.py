"""
tests/test_unit.py — Suite de Pruebas Unitarias e Integridad IBM CPU-Only (JullBrain v1.0.0)
100% aislada en directorios temporales para no contaminar RAG/ ni logs/.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from jullbrain.config import BASE_DIR, is_ibm_model_allowed, validate_temperature
from jullbrain.dpk_framework import IBMDataPrepPipeline
from jullbrain.granite.lightrag_graph import JullBrainLightRAG
from jullbrain.retrieval.hybrid_indexer import LocalHybridIndexer
from jullbrain.retrieval.notebook_manager import NotebookIntegrityError, NotebookManager
from jullbrain.runtime.cpu_profiler import analizar_computadora_host, configurar_entorno_cpu_docling
from jullbrain.security.audit_logger import AuditLogger, seal_and_verify_model_vault, validate_pdf_magic_bytes
from jullbrain.security.guardian_guardrail import default_guardian_guardrail
from jullbrain.transforms.legal_chunker import LegalArticleChunker
from jullbrain.transforms.legalizer import legalize
from jullbrain.transforms.validator import audit_rag_response_guardian, cross_validate_against_pdf
from jullbrain.version import (
    CURRENT_SEMVER,
    PUBLIC_API_DECLARATION,
    SEMVER_SPEC_VERSION,
    SemanticVersion,
    __git_tag__,
    __version__,
    __version_info__,
    get_version_metadata,
)


class TestCPUOnlyAndPurge(unittest.TestCase):
    """Verifica eliminación total de GPU/código basura y restricción a Local + OCI Free Tier."""

    def test_obsolete_files_removed(self):
        obsolete = [
            "gpu_detector.py",
            "gpu_config.json",
            "Dockerfile",
            "openwebui_pipeline.py",
            "opensearch_indexer.py",
            "requirements.lock.txt",
            "sincronizar_resultados.py",
            "version.py",
            "validator.py",
            "legalizer.py",
            "audit_logger.py",
        ]
        for rel in obsolete:
            self.assertFalse((BASE_DIR / rel).exists(), f"El archivo obsoleto {rel} debe haber sido eliminado.")

    def test_cpu_profiler_forces_cpu_only(self):
        info = configurar_entorno_cpu_docling()
        self.assertIn(info["docling_device"], ("cpu", "cuda", "mps"))
        self.assertEqual(info["embedding_device"], info["docling_device"])
        self.assertEqual(info["gpu_disabled"], not info["gpu_compatible"])
        self.assertGreaterEqual(info["cpu_hilos_docling"], 1)

        # Con JULLBRAIN_FORCE_CPU=1 debe forzar fallback determinista a CPU
        prev_force = os.environ.get("JULLBRAIN_FORCE_CPU")
        try:
            os.environ["JULLBRAIN_FORCE_CPU"] = "1"
            cpu_info = configurar_entorno_cpu_docling()
            self.assertEqual(cpu_info["docling_device"], "cpu")
            self.assertTrue(cpu_info["gpu_disabled"])
        finally:
            if prev_force is None:
                os.environ.pop("JULLBRAIN_FORCE_CPU", None)
            else:
                os.environ["JULLBRAIN_FORCE_CPU"] = prev_force

        host_info = analizar_computadora_host()
        self.assertIn(host_info["entorno"], ("local", "oracle_free_tier"))

    def test_oracle_and_pipeline_configs_strictly_two_modes(self):
        oracle_cfg = json.loads((BASE_DIR / "oracle_config.json").read_text(encoding="utf-8"))
        self.assertEqual(oracle_cfg["version"], __version__)
        self.assertEqual(oracle_cfg["tier"], "always_free_tier")
        self.assertIn("always_free_arm64", oracle_cfg["perfiles_computo"])
        self.assertNotIn("enterprise_gpu", oracle_cfg["perfiles_computo"])
        self.assertTrue(oracle_cfg["perfiles_computo"]["always_free_arm64"]["gpu_disabled"])

        pipe_cfg = json.loads((BASE_DIR / "pipeline_config.json").read_text(encoding="utf-8"))
        self.assertEqual(pipe_cfg["version"], __version__)
        self.assertIn("local_profile", pipe_cfg)
        self.assertIn("oracle_free_tier_profile", pipe_cfg)
        self.assertNotIn("postgres_enabled", pipe_cfg)
        self.assertNotIn("ragflow_api_url", pipe_cfg)
        self.assertNotIn("podman_profile", pipe_cfg)
        self.assertEqual(pipe_cfg["embedding_model"], "ibm-granite/granite-embedding-311m-multilingual-r2")


class TestIBMGovernanceAndSecurity(unittest.TestCase):
    def test_ibm_model_allowlist_and_temperature(self):
        self.assertTrue(is_ibm_model_allowed("granite3.3:8b"))
        self.assertTrue(is_ibm_model_allowed("ibm/granite3.2-guardian:5b"))
        self.assertTrue(is_ibm_model_allowed("ibm-granite/granite-embedding-311m-multilingual-r2"))
        self.assertFalse(is_ibm_model_allowed("bge-m3"))
        self.assertFalse(is_ibm_model_allowed("gpt-4o"))
        self.assertEqual(validate_temperature(0.05), 0.05)
        with self.assertRaises(ValueError):
            validate_temperature(0.5)

    def test_lightrag_uses_only_ibm_granite(self):
        with tempfile.TemporaryDirectory() as tmp:
            rag = JullBrainLightRAG(working_dir=Path(tmp))
            stats = rag.get_graph_stats()
            self.assertEqual(stats["embedding_dim"], 768)
            self.assertEqual(stats["embedding_model"], "ibm-granite/granite-embedding-311m-multilingual-r2")
            self.assertEqual(stats["temperature"], 0.0)
            with self.assertRaises(ValueError):
                JullBrainLightRAG(working_dir=Path(tmp), embedding_model="bge-m3")

    def test_audit_logger_chain_and_vault(self):
        with tempfile.TemporaryDirectory() as tmp:
            audit = AuditLogger(log_dir=tmp)
            e1 = audit.log_event("TEST_EVENT_1", user_id="qa_user", action_details={"step": 1})
            e2 = audit.log_event("TEST_EVENT_2", user_id="qa_user", action_details={"step": 2})
            self.assertTrue(audit.verify_audit_integrity(e1))
            self.assertTrue(audit.verify_audit_integrity(e2))
            self.assertEqual(e2["prev_hash"], e1["hmac_sha256"])
            chain = audit.verify_log_integrity()
            self.assertTrue(chain["valid"])
            self.assertEqual(chain["total_events"], 2)

            vault_dir = Path(tmp) / "vault"
            vault_dir.mkdir()
            (vault_dir / "weights.safetensors").write_bytes(b"IBM_SAFE_WEIGHTS")
            seal_res = seal_and_verify_model_vault(vault_dir=vault_dir, update_seal=True)
            self.assertTrue(seal_res["valid"])
            self.assertEqual(seal_res["status"], "VAULT_SEALED")
            verify_res = seal_and_verify_model_vault(vault_dir=vault_dir, update_seal=False)
            self.assertTrue(verify_res["valid"])
            self.assertEqual(verify_res["status"], "VAULT_VERIFIED")

    def test_magic_bytes_bytes_and_disk_file_regression(self):
        self.assertTrue(validate_pdf_magic_bytes(b"%PDF-1.7\n" + b"0" * 100)["valid"])
        self.assertFalse(validate_pdf_magic_bytes(b"MZ_MALICIOUS_EXE" + b"0" * 100)["valid"])
        with tempfile.TemporaryDirectory() as tmp:
            fake_pdf = Path(tmp) / "fake.pdf"
            fake_pdf.write_bytes(b"NOT_A_REAL_PDF_" * 10)
            res = validate_pdf_magic_bytes(fake_pdf)
            self.assertFalse(res["valid"])
            self.assertEqual(res["reason"], "INVALID_PDF_MAGIC_BYTES")


class TestNotebookManagerAndHybridIndexer(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.nb_mgr = NotebookManager(storage_dir=self.tmp_dir)
        self.indexer = LocalHybridIndexer(storage_dir=self.tmp_dir)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_notebook_sha256_tamper_notes_and_delete(self):
        nb = self.nb_mgr.create_notebook("Expediente Penal A", "Audiencia preliminar", "juez_qa")
        nb_id = nb["id"]
        loaded = self.nb_mgr.verify_and_load_notebook(nb_id, "juez_qa")
        self.assertEqual(loaded["name"], "Expediente Penal A")

        note = self.nb_mgr.add_note(nb_id, "Hallazgo Art. 1", "Juicio previo obligatorio", user_id="juez_qa")
        self.assertEqual(note["title"], "Hallazgo Art. 1")
        self.assertEqual(len(self.nb_mgr.list_notes(nb_id, "juez_qa")), 1)

        meta_file = Path(self.tmp_dir) / nb_id / "metadata.json"
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        data["name"] = "Nombre Alterado"
        meta_file.write_text(json.dumps(data), encoding="utf-8")

        with self.assertRaises(NotebookIntegrityError):
            self.nb_mgr.verify_and_load_notebook(nb_id, "juez_qa")

        self.assertTrue(self.nb_mgr.delete_notebook_transactional(nb_id, "juez_qa"))
        self.assertFalse((Path(self.tmp_dir) / nb_id).exists())

    def test_rrf_and_reranker(self):
        bm25_hits = [{"chunk_id": "c1", "content": "art 1"}, {"chunk_id": "c2", "content": "art 2"}]
        vec_hits = [{"chunk_id": "c2", "content": "art 2"}, {"chunk_id": "c3", "content": "art 3"}]
        fused = self.indexer.reciprocal_rank_fusion(bm25_hits, vec_hits)
        self.assertEqual(fused[0]["chunk_id"], "c2")

        candidates = [
            {"chunk_id": "1", "content": "artículo 25 de la ley de infogobierno", "article": "Artículo 25", "rrf_score": 0.03},
            {"chunk_id": "2", "content": "disposiciones generales", "article": "Artículo 1", "rrf_score": 0.02},
        ]
        reranked = self.indexer.rerank_results("artículo 25 infogobierno", candidates)
        self.assertEqual(reranked[0]["chunk_id"], "1")


class TestLegalParsingDPKAndSemVer(unittest.TestCase):
    def test_legalizer_gaceta_headers_paragrafos_and_chunker(self):
        raw = (
            "GACETA OFICIAL DE LA REPUBLICA BOLIVARIANA DE VENEZUELA\n"
            "Gaceta Oficial N° 6.644 Extraordinario de 17 de septiembre de 2021\n"
            "## TITULO I\n"
            "### CAPITULO I\n"
            "Artículo 1. Juicio previo y debido proceso. Nadie podrá ser condenado sin un juicio previo.\n"
            "GACETA OFICIAL DE LA REPUBLICA BOLIVARIANA DE VENEZUELA\n"
            "Parágrafo Único: Las garantías son irrenunciables.\n"
            "GACETA OFICIAL DE LA REPUBLICA BOLIVARIANA DE VENEZUELA\n"
            "Artículo 2. Ejercicio de la jurisdicción. La potestad de administrar justicia emana de los ciudadanos.\n"
            "GACETA OFICIAL DE LA REPUBLICA BOLIVARIANA DE VENEZUELA\n"
            "DISPOSICIONES TRANSITORIAS\n"
            "Artículo 3. Vigencia inmediata.\n"
        )
        structured = legalize(raw, document_name="copp.md")
        self.assertIn("Articulo 1 -", structured)
        self.assertIn("**Parágrafo Único:**", structured)
        self.assertIn("DISPOSICIONES TRANSITORIAS", structured)

        chunker = LegalArticleChunker()
        chunks = chunker.chunk_legal_markdown(structured, document_id="copp")
        self.assertEqual(len(chunks), 3)
        self.assertEqual([c["article_number"] for c in chunks], [1, 2, 3])

    def test_dpk_pipeline_and_cross_validation_against_pdf(self):
        import fitz

        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "ley_demo.pdf"
            md_path = Path(tmp) / "ley_demo.md"

            doc = fitz.open()
            page = doc.new_page()
            page.insert_text((72, 72), "TITULO I\nArticulo 1. Objeto de la ley de prueba forense digital.\nArticulo 2. Principios rectores de integridad documental.")
            doc.save(str(pdf_path))
            doc.close()

            sample_raw = (
                "# LEY DEMO\n\n"
                "## TITULO I\n\n"
                "Articulo 1. Objeto de la ley de prueba forense digital.\n\n"
                "Articulo 2. Principios rectores de integridad documental."
            )
            dpk = IBMDataPrepPipeline()
            result = dpk.run(sample_raw, document_id="ley_demo.md", initial_metadata={"pdf_path": str(pdf_path)})
            self.assertEqual(result.status, "GUARDIAN_VERIFIED")
            self.assertEqual(len(result.stage_history), 5)
            self.assertEqual(len(result.chunks), 2)

            md_path.write_text(result.content, encoding="utf-8")
            cross = cross_validate_against_pdf(str(pdf_path), str(md_path))
            self.assertTrue(cross["match"])
            self.assertEqual(cross["pdf_articles"], [1, 2])

    def test_guardian_audit_active_not_standby(self):
        chunks = [{"text": "Artículo 15. El juicio será público.", "heading": "Artículo 15", "article_number": 15}]
        ok_res = audit_rag_response_guardian("¿Cómo es el juicio?", chunks, "Según el Artículo 15, el juicio es público.")
        self.assertEqual(ok_res["status"], "GROUNDED_OK")
        self.assertEqual(ok_res["semaforo_color"], "#00FF41")

        bad_res = audit_rag_response_guardian("¿Cómo es el juicio?", chunks, "Según el Artículo 999, todo se anula.")
        self.assertEqual(bad_res["status"], "MISGROUNDING_DETECTED")
        self.assertEqual(bad_res["semaforo_color"], "#FF3B30")

    def test_canonical_bat_headers_and_semver_1_0_0(self):
        sys.path.insert(0, str(BASE_DIR / "Idea-Principal"))
        from parser_header_canonico import validate_bat_header

        self.assertEqual(validate_bat_header(BASE_DIR / "orquestador_JullBrain.bat"), [])
        self.assertEqual(validate_bat_header(BASE_DIR / "Idea-Principal" / "header_canonico.bat"), [])

        self.assertEqual(SEMVER_SPEC_VERSION, "2.0.0")
        self.assertEqual(__version__, "1.0.0")
        self.assertEqual(__version_info__, (1, 0, 0))
        self.assertEqual(__git_tag__, "v1.0.0")
        self.assertGreaterEqual(len(PUBLIC_API_DECLARATION["package_domains"]), 9)
        self.assertEqual(str(CURRENT_SEMVER.bump_patch()), "1.0.1")
        self.assertEqual(str(CURRENT_SEMVER.bump_minor()), "1.1.0")
        self.assertEqual(str(CURRENT_SEMVER.bump_major()), "2.0.0")
        self.assertFalse(SemanticVersion.is_valid("01.2.0"))
        meta = get_version_metadata()
        self.assertEqual(meta["version"], "1.0.0")
        self.assertFalse(meta["is_initial_development"])


if __name__ == "__main__":
    unittest.main()
