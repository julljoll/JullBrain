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
from jullbrain.security.audit_logger import (
    AuditLogger,
    seal_and_verify_model_vault,
    validate_document_magic_bytes,
    validate_pdf_magic_bytes,
)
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
        import threading

        with tempfile.TemporaryDirectory() as tmp:
            audit = AuditLogger(log_dir=tmp)
            e1 = audit.log_event("TEST_EVENT_1", user_id="qa_user", action_details={"step": 1})
            e2 = audit.log_event("TEST_EVENT_2", user_id="qa_user", action_details={"step": 2})
            self.assertTrue(audit.verify_audit_integrity(e1))
            self.assertTrue(audit.verify_audit_integrity(e2))
            self.assertEqual(e2["prev_hash"], e1["hmac_sha256"])

            # Prueba de concurrencia multi-hilo sobre múltiples instancias de AuditLogger
            def worker(idx: int) -> None:
                local_audit = AuditLogger(log_dir=tmp)
                local_audit.log_event("CONCURRENT_EVENT", user_id=f"u_{idx}", action_details={"idx": idx})

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            chain_check = audit.verify_log_integrity()
            self.assertTrue(chain_check["valid"], f"Cadena rota bajo concurrencia: {chain_check}")
            self.assertEqual(chain_check["total_events"], 14)

            # Validación forense de magic bytes para imágenes y documentos
            self.assertTrue(validate_document_magic_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32, "evidencia.png")["valid"])
            self.assertFalse(validate_document_magic_bytes(b"MZ_MALWARE_PAYLOAD_" * 4, "evidencia.png")["valid"])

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

        # Prioridad normativa VIGENTE sobre HISTORICO salvo consulta histórica explícita
        self.indexer.add_document_chunks(
            "nb_vig",
            "CC_1896",
            [{"id": "h1", "article": "Artículo 1", "article_number": 1, "estado_vigencia": "HISTORICO", "anio_norma": "1896", "content": "La ley civil rige las personas."}],
        )
        self.indexer.add_document_chunks(
            "nb_vig",
            "CC_1982",
            [{"id": "v1", "article": "Artículo 1", "article_number": 1, "estado_vigencia": "VIGENTE", "anio_norma": "1982", "content": "La ley civil rige las personas."}],
        )
        default_hits = self.indexer.hybrid_search("nb_vig", "¿Qué establece el artículo 1 de la ley civil?")
        self.assertEqual(default_hits[0]["document_id"], "CC_1982")

        hist_hits = self.indexer.hybrid_search("nb_vig", "¿Qué decía el artículo 1 en 1896?")
        self.assertEqual(hist_hits[0]["document_id"], "CC_1896")

        only_vig = self.indexer.hybrid_search("nb_vig", "artículo 1 ley civil", vigencia_filter="VIGENTE_O_CASO")
        self.assertEqual([h["document_id"] for h in only_vig], ["CC_1982"])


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
        from unittest.mock import patch
        import jullbrain.dpk_framework as dpk_mod

        with tempfile.TemporaryDirectory() as tmp:
            tmp_audit = AuditLogger(log_dir=Path(tmp) / "logs")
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
            with patch.object(dpk_mod, "default_audit_logger", tmp_audit):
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

    def test_forensic_legal_rag_vigencia_1000plus_and_chain_of_custody(self):
        from jullbrain.granite.rag_engine import GraniteLegalRAGEngine
        from jullbrain.transforms.metadata_extractor import extract_metadata

        raw_hist = (
            "Código Civil de Venezuela 1896.\n\n"
            "Art. 1.955. La prescripción se consuma al fin del último día del término.\n"
            "Art. 1.956. Todas las acciones reales se prescriben por treinta años.\n"
        )
        structured = legalize(raw_hist, document_name="codigo_civil_1896.md")
        self.assertIn("###### Articulo 1955", structured)
        self.assertIn("###### Articulo 1956", structured)
        self.assertNotIn("###### Articulo 1\n", structured)

        meta = extract_metadata(structured, filename="codigo_civil_1896.md")
        self.assertEqual(meta["rama_derecho"], "civil")
        self.assertEqual(meta["estado_vigencia"], "HISTORICO")
        self.assertEqual(meta["anio_norma"], "1896")
        self.assertEqual(len(meta["hash_md_sha256"]), 64)

        chunks = LegalArticleChunker().chunk_legal_markdown(structured, "codigo_civil_1896.md", metadata=meta)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["article_number"], 1955)
        self.assertEqual(len(chunks[0]["chunk_sha256"]), 64)
        self.assertEqual(chunks[0]["chain_of_custody"]["estado_vigencia"], "HISTORICO")

        # Grounding sobre artículos >= 1.000 con punto de millar
        ok_1955 = audit_rag_response_guardian(
            "¿Cuándo se consuma la prescripción?",
            chunks,
            "Según el Artículo 1.955 del Código Civil de 1896, la prescripción se consuma al fin del último día.",
        )
        self.assertEqual(ok_1955["status"], "GROUNDED_OK")
        self.assertEqual(ok_1955["cited_articles"], ["1955"])

        bad_1999 = audit_rag_response_guardian(
            "¿Qué dice el 1999?",
            chunks,
            "Conforme al Artículo 1.999, todo prescribe en dos días.",
        )
        self.assertEqual(bad_1999["status"], "MISGROUNDING_DETECTED")

        # Dictamen preliminar con cadena de custodia inmutable
        opinion = GraniteLegalRAGEngine().generate_grounded_answer(
            "¿Cuándo se consuma la prescripción?", chunks, use_ollama=False
        )
        self.assertTrue(opinion["evidence_found"])
        self.assertIn("Dictamen Preliminar", opinion["response"])
        coc = opinion["chain_of_custody"]
        self.assertEqual(len(coc["query_sha256"]), 64)
        self.assertEqual(len(coc["response_sha256"]), 64)
        self.assertEqual(len(coc["sources_sha256"]), 2)
        self.assertIn("ISO/IEC-27037", coc["standard"])

        # Chunking estructural forense para expedientes judiciales sin artículos
        dossier_md = "## ESCRITURA DE COMPRAVENTA 1900\n\nRafael Antonio López adquiere el fundo La Manga conforme a registro público."
        d_chunks = LegalArticleChunker().chunk_legal_markdown(
            dossier_md, "Rafael_Antonio_1900.md", metadata={"tipo_instrumento": "Escritura", "rama_derecho": "civil", "estado_vigencia": "EXPEDIENTE_CASO"}
        )
        self.assertEqual(len(d_chunks), 1)
        self.assertEqual(len(d_chunks[0]["chunk_sha256"]), 64)
        self.assertEqual(d_chunks[0]["chain_of_custody"]["estado_vigencia"], "EXPEDIENTE_CASO")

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

    def test_analizar_expediente_judicial_e2e_isolated(self):
        """Verifica Opción [14] / --analizar-expediente de extremo a extremo sin contaminar RAG/ ni logs/."""
        from unittest.mock import patch

        import jullbrain.granite.openrag_adapter as orag_mod
        import jullbrain.interfaces.cli as cli_mod
        import jullbrain.retrieval.notebook_manager as nb_mod
        from jullbrain.granite.openrag_adapter import OpenRAGAdapter
        from jullbrain.retrieval.hybrid_indexer import LocalHybridIndexer
        from jullbrain.retrieval.notebook_manager import NotebookManager
        from jullbrain.security.audit_logger import AuditLogger

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            nb_dir = tmp_path / "notebooks_db"
            logs_dir = tmp_path / "logs"
            dict_dir = tmp_path / "dictamenes"
            exp_md = tmp_path / "Expediente_Penal_Prueba_2026.md"
            exp_md.write_text(
                "## ACTA POLICIAL Y EXPEDIENTE PENAL 2026\n\n"
                "###### Articulo 1\n"
                "Juicio previo y debido proceso conforme al COPP vigente. La evidencia digital fue embalada con SHA-256.\n\n"
                "###### Articulo 22\n"
                "Las pruebas se apreciarán según la sana crítica observando las reglas de la lógica y cadena de custodia.\n",
                encoding="utf-8",
            )

            tmp_audit = AuditLogger(log_dir=logs_dir)
            tmp_indexer = LocalHybridIndexer(storage_dir=nb_dir)
            tmp_nb_mgr = NotebookManager(storage_dir=nb_dir)
            tmp_adapter = OpenRAGAdapter(indexer=tmp_indexer)

            prompt_answers = iter([
                "0",  # Rama normativa de referencia: Ninguna (solo piezas del expediente)
                "¿Qué establece el artículo 1 sobre juicio previo y cadena de custodia?",
                "salir",
            ])

            with (
                patch.object(cli_mod, "DICTAMENES_DIR", dict_dir),
                patch.object(cli_mod, "default_notebook_manager", tmp_nb_mgr),
                patch.object(cli_mod, "default_openrag_adapter", tmp_adapter),
                patch.object(cli_mod, "default_audit_logger", tmp_audit),
                patch.object(nb_mod, "default_audit_logger", tmp_audit),
                patch.object(orag_mod, "default_audit_logger", tmp_audit),
                patch.object(cli_mod.Prompt, "ask", side_effect=lambda *a, **kw: next(prompt_answers)),
            ):
                orq = cli_mod.JullBrainOrquestador()
                orq._analizar_expediente_judicial(target_arg=str(exp_md))

            md_files = list(dict_dir.glob("dictamen_*.md"))
            json_files = list(dict_dir.glob("dictamen_*.json"))
            self.assertEqual(len(md_files), 1)
            self.assertEqual(len(json_files), 1)

            md_text = md_files[0].read_text(encoding="utf-8")
            self.assertIn("DICTAMEN PRELIMINAR JURÍDICO", md_text)
            self.assertIn("Sello de Cadena de Custodia Inmutable", md_text)

            payload = json.loads(json_files[0].read_text(encoding="utf-8"))
            self.assertEqual(payload["semaforo"]["status"], "GROUNDED_OK")
            self.assertEqual(len(payload["hash_seguridad_expediente_sha256"]), 64)
            self.assertTrue(payload["raw_pdf_immutability_verified"])
            self.assertTrue(payload["ocr_hojas_impresas_activo"])
            coc = payload["chain_of_custody"]
            self.assertEqual(len(coc["audit_hmac_sha256"]), 64)
            self.assertEqual(len(coc["exported_md_sha256"]), 64)
            self.assertEqual(coc["hash_seguridad_expediente_sha256"], payload["hash_seguridad_expediente_sha256"])
            self.assertTrue(coc["audit_event_id"])
            self.assertGreaterEqual(len(payload["citations"]), 1)

            seal_files = list(dict_dir.glob("sello_forense_*.json"))
            self.assertEqual(len(seal_files), 1)

            # Verificar integridad de la cadena HMAC-SHA256 y persistencia del cuaderno
            self.assertTrue(tmp_audit.verify_log_integrity()["valid"])
            events = [e["event_type"] for e in tmp_audit.read_recent_events(limit=20)]
            self.assertIn("EXPEDIENTE_PARSED_SECURITY_SEAL", events)
            self.assertIn("PRELIMINARY_OPINION_EXPORTED", events)
            nbs = tmp_nb_mgr.list_notebooks()
            self.assertEqual(len(nbs), 1)
            self.assertEqual(len(tmp_nb_mgr.get_chat_history(nbs[0]["id"])), 1)

    def test_expediente_ocr_forced_and_raw_pdf_tamper_detection(self):
        """
        Verifica en Opción [14]:
        1. Que un PDF escaneado se procesa forzando `modo='ocr'`.
        2. Que si el PDF en bruto cambia 1 solo byte después de Docling, se bloquea y registra alerta CRITICAL.
        """
        from unittest.mock import patch

        import jullbrain.granite.openrag_adapter as orag_mod
        import jullbrain.interfaces.cli as cli_mod
        import jullbrain.retrieval.notebook_manager as nb_mod
        from jullbrain.granite.openrag_adapter import OpenRAGAdapter
        from jullbrain.retrieval.hybrid_indexer import LocalHybridIndexer
        from jullbrain.retrieval.notebook_manager import NotebookManager
        from jullbrain.security.audit_logger import AuditLogger, compute_file_sha256
        from jullbrain.transforms.metadata_extractor import inject_frontmatter

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            datos_dir = tmp_path / "datos_brutos"
            info_dir = tmp_path / "info_rag"
            nb_dir = tmp_path / "notebooks_db"
            logs_dir = tmp_path / "logs"
            dict_dir = tmp_path / "dictamenes"
            for d in (datos_dir, info_dir, nb_dir, logs_dir, dict_dir):
                d.mkdir(parents=True)

            raw_pdf = datos_dir / "Expediente_Escaneado_14.pdf"
            raw_pdf.write_bytes(b"%PDF-1.7\n1 0 obj<</Type/Catalog>>endobj\n" + b"SCAN_PAGE_BYTES_" * 20 + b"\n%%EOF")
            original_pdf_sha = compute_file_sha256(raw_pdf)
            parsed_md = info_dir / "Expediente_Escaneado_14.md"

            captured_modes: list[str] = []

            def fake_convertir_archivo(archivo: Path, modo: str = "auto") -> bool:
                captured_modes.append(modo)
                body = (
                    "## EXPEDIENTE JUDICIAL ESCANEADO\n\n"
                    "###### Articulo 15\n"
                    "Consta en acta escaneada con sello húmedo del tribunal la recepción íntegra de los recaudos.\n"
                    + ("Texto pericial verificado mediante OCR en español. " * 20)
                )
                md_with_fm = inject_frontmatter(
                    body,
                    pdf_path=str(archivo),
                    filename=parsed_md.name,
                    extra_metadata={
                        "ocr_activado": True,
                        "hash_pdf_sha256": compute_file_sha256(archivo),
                        "hash_pdf_post_docling_sha256": compute_file_sha256(archivo),
                        "inmutabilidad_fuente_verificada": True,
                    },
                )
                parsed_md.write_text(md_with_fm, encoding="utf-8")
                return True

            tmp_audit = AuditLogger(log_dir=logs_dir)
            tmp_indexer = LocalHybridIndexer(storage_dir=nb_dir)
            tmp_nb_mgr = NotebookManager(storage_dir=nb_dir)
            tmp_adapter = OpenRAGAdapter(indexer=tmp_indexer)

            prompts_run1 = iter([
                "0",
                "¿Qué consta en el artículo 15 del acta escaneada?",
                "salir",
            ])

            with (
                patch.object(cli_mod, "DATOS_BRUTOS_DIR", datos_dir),
                patch.object(cli_mod, "INFORMACION_RAG_DIR", info_dir),
                patch.object(cli_mod, "DICTAMENES_DIR", dict_dir),
                patch.object(cli_mod, "default_notebook_manager", tmp_nb_mgr),
                patch.object(cli_mod, "default_openrag_adapter", tmp_adapter),
                patch.object(cli_mod, "default_audit_logger", tmp_audit),
                patch.object(nb_mod, "default_audit_logger", tmp_audit),
                patch.object(orag_mod, "default_audit_logger", tmp_audit),
                patch.object(
                    cli_mod,
                    "check_md_completeness",
                    side_effect=lambda src, md, **kw: {"exists": md.exists(), "complete": md.exists(), "reason": "ok"},
                ),
                patch.object(cli_mod.Prompt, "ask", side_effect=lambda *a, **kw: next(prompts_run1)),
            ):
                orq = cli_mod.JullBrainOrquestador()
                with patch.object(orq, "convertir_archivo", side_effect=fake_convertir_archivo):
                    orq._analizar_expediente_judicial(target_arg=str(raw_pdf), auto_convert_ocr=True)

            # 1. Confirmar que Opción [14] invocó modo='ocr' y verificó el hash del PDF bruto
            self.assertEqual(captured_modes, ["ocr"])
            seal_json = json.loads((dict_dir / "sello_forense_Expediente_Escaneado_14.json").read_text(encoding="utf-8"))
            self.assertTrue(seal_json["inmutabilidad_fuentes_brutas_verificada"])
            self.assertEqual(seal_json["piezas"][0]["sha256_fuente_despues"], original_pdf_sha)
            self.assertEqual(len(seal_json["hash_seguridad_expediente_sha256"]), 64)

            # 2. Alterar 1 byte del PDF en bruto DESPUÉS del análisis con Docling -> debe bloquearse con alerta CRITICAL
            raw_pdf.write_bytes(raw_pdf.read_bytes() + b"X")
            dict_before = len(list(dict_dir.glob("dictamen_*.md")))

            with (
                patch.object(cli_mod, "DATOS_BRUTOS_DIR", datos_dir),
                patch.object(cli_mod, "INFORMACION_RAG_DIR", info_dir),
                patch.object(cli_mod, "DICTAMENES_DIR", dict_dir),
                patch.object(cli_mod, "default_notebook_manager", tmp_nb_mgr),
                patch.object(cli_mod, "default_openrag_adapter", tmp_adapter),
                patch.object(cli_mod, "default_audit_logger", tmp_audit),
                patch.object(
                    cli_mod,
                    "check_md_completeness",
                    side_effect=lambda src, md, **kw: {"exists": md.exists(), "complete": md.exists(), "reason": "ok"},
                ),
            ):
                orq2 = cli_mod.JullBrainOrquestador()
                orq2._analizar_expediente_judicial(target_arg=str(raw_pdf), auto_convert_ocr=False)

            dict_after = len(list(dict_dir.glob("dictamen_*.md")))
            self.assertEqual(dict_after, dict_before, "No debe emitirse dictamen sobre un PDF en bruto alterado")
            ev_types = [e["event_type"] for e in tmp_audit.read_recent_events(limit=20)]
            self.assertIn("EXPEDIENTE_RAW_TAMPERING_DETECTED", ev_types)
            self.assertTrue(tmp_audit.verify_log_integrity()["valid"])

    def test_ocr_1000plus_disambiguation_and_idempotency(self):
        """Verifica reconstrucción contextual de artículos >= 1.000 con ruido OCR y re-legalización idempotente."""
        noisy_ocr = (
            "Código Civil Histórico 1904.\n\n"
            "Art. 1.007. Disposición previa de colación hereditaria.\n"
            "Art. 1.00S. Caso de haber enajenado el inmueble.\n"
            "Art. 1.009. El descendiente obligado a colacionar.\n"
            "Art. 1.032, Si en la partición no se han comprendido todos los bienes.\n"
            "Art. L033. Es nula la partición en que no se han comprendido todos los hijos.\n"
            "Art. 1.04L. Toda donación debe hacerse por escritura pública.\n"
            "Art. 1,209. El acreedor no puede ser obligado a recibir una cosa distinta.\n"
            "Art. 1.169\\_ El acreedor que recibe separadamente la parte de uno de los deudores.\n"
        )
        first_pass = legalize(noisy_ocr, document_name="cc_1904_test.md")
        for expected_art in (1007, 1008, 1009, 1032, 1033, 1041, 1209, 1169):
            self.assertIn(f"###### Articulo {expected_art}", first_pass)
        self.assertNotIn("###### Articulo 1\n", first_pass)

        # Segunda pasada sobre el Markdown ya legalizado: no debe duplicar INDICE DE ARTICULOS
        second_pass = legalize(first_pass, document_name="cc_1904_test.md")
        self.assertEqual(second_pass.count("## INDICE DE ARTICULOS"), 1)
        self.assertIn("###### Articulo 1008", second_pass)

    def test_resumable_page_checkpoints_batch_independent_and_cleanup(self):
        """
        Verifica que los archivos iniciados/pausados retomen exactamente en la página siguiente
        incluso si cambió el tamaño de lote (`batch_size`) o si proviene de cachés previas,
        y que `purge_conversion_cache(preserve_in_progress=True)` preserve los checkpoints activos.
        """
        from jullbrain.runtime.cleanup import purge_conversion_cache
        from jullbrain.transforms.docling_converter import (
            _build_page_execution_plan,
            inspect_partial_conversion_progress,
        )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            datos_dir = tmp_path / "datos_brutos"
            cache_dir = tmp_path / "cache"
            datos_dir.mkdir()
            cache_dir.mkdir()

            pdf_file = datos_dir / "Decreto_Prueba.pdf"
            pdf_file.write_bytes(b"%PDF-1.7\n" + b"0" * 256)

            doc_cache = cache_dir / "Decreto_Prueba"
            doc_cache.mkdir()
            # Simular 2 lotes previos de 15 páginas (págs 1..30 de 42 completadas antes de apagar la PC)
            (doc_cache / "chunk_1_15.json").write_text('{"schema_name": "DoclingDocument", "pages": "' + ("x" * 200) + '"}', encoding="utf-8")
            (doc_cache / "chunk_txt_16_30.json").write_text('{"schema_name": "DoclingDocument", "pages": "' + ("x" * 200) + '"}', encoding="utf-8")

            empty_orphan = cache_dir / "Carpeta_Huerfana_Vacia"
            empty_orphan.mkdir()

            info = inspect_partial_conversion_progress(
                pdf_file,
                total_pages=42,
                input_root=datos_dir,
                cache_root=cache_dir,
            )
            self.assertTrue(info["has_progress"])
            self.assertEqual(info["completed_pages"], 30)
            self.assertEqual(info["next_page"], 31)
            self.assertFalse(info["effective_ocr"])

            # Al reanudar con un batch distinto (ej. batch=5), debe reutilizar 1..15 y 16..30 y crear 31..35, 36..40, 41..42
            plan = _build_page_execution_plan(doc_cache, total_pages=42, effective_ocr=False, effective_batch=5)
            self.assertEqual([(s, e, p is not None) for s, e, p in plan], [
                (1, 15, True),
                (16, 30, True),
                (31, 35, False),
                (36, 40, False),
                (41, 42, False),
            ])

            # Purga segura: elimina huérfanas vacías pero preserva Decreto_Prueba en pausa
            removed = purge_conversion_cache(cache_dir=cache_dir, preserve_in_progress=True)
            self.assertEqual(removed, 1)
            self.assertFalse(empty_orphan.exists())
            self.assertTrue((doc_cache / "chunk_1_15.json").exists())

    def test_hybrid_pdf_first_with_auto_image_ocr_classification(self):
        """
        Verifica que Docling inicie siempre en transformación PDF ('pdf_text') y active
        automáticamente OCR de imagen ('pdf_image_ocr') o página completa ('ocr_full')
        cuando detecta imágenes incrustadas o páginas escaneadas dentro del mismo PDF.
        """
        import pymupdf as fitz
        from jullbrain.transforms.docling_converter import (
            _build_hybrid_page_execution_plan,
            classify_pdf_pages_ocr_modes,
        )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            hybrid_pdf = tmp_path / "expediente_mixto.pdf"
            cache_dir = tmp_path / "cache_mixto"
            cache_dir.mkdir()

            # Construir imagen PNG válida de prueba en memoria con PyMuPDF Pixmap
            pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 220, 120), False)
            pix.clear_with(240)
            png_bytes = pix.tobytes("png")

            doc = fitz.open()
            # Página 1: 100% texto digital limpio sin imágenes -> 'pdf_text'
            p1 = doc.new_page(width=595, height=842)
            p1.insert_text((72, 100), "GACETA OFICIAL. Articulo 1. Texto digital nativo limpio sin imagenes incrustadas." * 3)

            # Página 2: Texto digital nativo + imagen incrustada (anexo/sello/tabla) -> 'pdf_image_ocr'
            p2 = doc.new_page(width=595, height=842)
            p2.insert_text((72, 100), "Articulo 2. Pagina hibrida con texto digital y un sello o cuadro en imagen." * 3)
            p2.insert_image(fitz.Rect(100, 220, 380, 420), stream=png_bytes)

            # Página 3: Página escaneada de hoja completa sin texto digital -> 'ocr_full'
            p3 = doc.new_page(width=595, height=842)
            p3.insert_image(fitz.Rect(20, 20, 575, 820), stream=png_bytes)

            doc.save(str(hybrid_pdf))
            doc.close()

            modes = classify_pdf_pages_ocr_modes(hybrid_pdf)
            self.assertEqual(modes[1], "pdf_text")
            self.assertEqual(modes[2], "pdf_image_ocr")
            self.assertEqual(modes[3], "ocr_full")

            plan = _build_hybrid_page_execution_plan(
                file_cache_dir=cache_dir,
                total_pages=3,
                page_modes=modes,
                text_batch_size=10,
                ocr_batch_size=1,
            )
            self.assertEqual([(s, e, m, c is None) for s, e, m, c in plan], [
                (1, 1, "pdf_text", True),
                (2, 2, "pdf_image_ocr", True),
                (3, 3, "ocr_full", True),
            ])


if __name__ == "__main__":
    unittest.main()
