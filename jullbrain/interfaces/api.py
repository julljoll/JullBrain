"""
jullbrain/interfaces/api.py — API REST Zero-Trust & Servidor JullBrain OpenRAG Workspace (:8080)
=================================================================================================
Modo Local Adaptativo (Auto GPU compatible / CPU) & Oracle Cloud Always Free Tier (ARM64).
Impulsado exclusivamente por IBM Docling, IBM DPK, IBM Granite 3.3, Granite Embedding R2,
IBM Granite Guardian (6D) e IBM OpenRAG con cuadernos estilo AnythingLLM (`/ui`).
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
import sys
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from jullbrain.config import (
    BASE_DIR,
    CHUNKS_DIR,
    CONFIG_PATH,
    DATOS_BRUTOS_DIR,
    DICTAMENES_DIR,
    INFORMACION_RAG_DIR,
    MODELS_VAULT_DIR,
    detect_runtime_env,
    ensure_rag_directories,
    get_server_port,
    is_ibm_model_allowed,
    load_pipeline_config,
    save_pipeline_config,
    validate_temperature,
)
from jullbrain.granite.openrag_adapter import default_openrag_adapter
from jullbrain.retrieval.hybrid_indexer import default_hybrid_indexer
from jullbrain.retrieval.notebook_manager import NotebookIntegrityError, default_notebook_manager
from jullbrain.runtime.cpu_profiler import analizar_computadora_host
from jullbrain.security.audit_logger import (
    compute_file_sha256,
    default_audit_logger,
    validate_document_magic_bytes,
    validate_pdf_magic_bytes,
)
from jullbrain.security.guardian_guardrail import default_guardian_guardrail
from jullbrain.transforms.docling_converter import check_md_completeness, inspect_partial_conversion_progress
from jullbrain.transforms.legal_chunker import LegalArticleChunker
from jullbrain.transforms.legalizer import legalize
from jullbrain.transforms.metadata_extractor import extract_metadata
from jullbrain.version import SEMVER_SPEC_VERSION, __version__, get_version_metadata

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("JullBrain.API")

ensure_rag_directories()

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)

pipeline_logs: deque[str] = deque(maxlen=500)
pipeline_logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] [INIT] Servidor JullBrain v{__version__} iniciado (Auto GPU/CPU).")
pipeline_logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] [OK] OpenRAG Workspace activo en /ui.")

app = FastAPI(
    title="JullBrain Enterprise Legal Platform API (IBM OpenRAG Workspace)",
    description="Backend API REST Zero-Trust 100% IBM (Docling Auto GPU/CPU + Granite 3.3 + Embedding R2 + Guardian 6D + OpenRAG)",
    version=__version__,
)
app.state.config_path = CONFIG_PATH
app.state.dictamenes_dir = DICTAMENES_DIR

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.middleware("http")
async def ibm_cybersecurity_headers_middleware(request: Request, call_next):
    """Inyecta cabeceras de endurecimiento de seguridad HTTP (Zero-Trust)."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'"
    )
    return response


# ─── MODELOS PYDANTIC ───


class NotebookCreateRequest(BaseModel):
    name: str = Field(..., description="Nombre del cuaderno / expediente legal")
    description: str = Field("", description="Descripción detallada del expediente")
    user_id: str = Field("local_user", description="ID del usuario creador")


class QueryRequest(BaseModel):
    notebook_id: str = Field("default_notebook", description="ID del cuaderno / expediente")
    user_message: str = Field(..., description="Consulta normativa del usuario")
    user_id: str = Field("local_user", description="ID del usuario consultante")
    top_k: int = Field(10, ge=1, le=50, description="Número de chunks candidatos a recuperar")
    redact_pii: Optional[bool] = Field(None, description="Sobrescribe redacción automática de PII venezolano")
    vigencia_filter: Optional[str] = Field(None, description="Filtro opcional: VIGENTE_O_CASO | VIGENTE | HISTORICO | EXPEDIENTE_CASO")
    rama_filter: Optional[str] = Field(None, description="Filtro opcional por rama jurídica")


class ExportDictamenRequest(BaseModel):
    notebook_id: str = Field(..., description="ID del cuaderno forense")
    expediente_name: str = Field("Expediente_Judicial", description="Nombre del expediente o causa")
    query: str = Field("", description="Consulta realizada")
    response: str = Field(..., description="Texto del dictamen preliminar verificado")
    semaforo: Dict[str, Any] = Field(default_factory=dict)
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    chain_of_custody: Dict[str, Any] = Field(default_factory=dict)
    user_id: str = Field("local_user")


class ActionRequest(BaseModel):
    action: str = Field(
        ...,
        description="Acción: convert, convert_text, convert_ocr, resume, single_file, qa_validate, postprocess, embed, qa_test, clean_cache",
    )
    single_file: Optional[str] = Field(None, description="Ruta relativa o dentro de RAG/datos_brutos para parseo individual")


class IBMConfigUpdateRequest(BaseModel):
    openrag_mode: Optional[str] = Field(None, description="Modo OpenRAG: embedded | external")
    openrag_api_url: Optional[str] = Field(None, description="URL de servidor IBM OpenRAG externo")
    granite_model: Optional[str] = Field(None, description="Modelo LLM IBM Granite en Ollama")
    granite_temperature: Optional[float] = Field(None, description="Temperatura jurídica estricta [0.0, 0.1]")
    redact_pii: Optional[bool] = Field(None, description="Activar redacción PII venezolano por defecto")


class AttachDocumentRequest(BaseModel):
    document_id: str = Field(..., description="Identificador del documento")
    source_md_path: Optional[str] = Field(None, description="Ruta relativa en RAG/Informacion_docling_rag/")
    raw_text: Optional[str] = Field(None, description="Texto legal directo para indexar por artículo")
    chunks: Optional[List[Dict[str, Any]]] = Field(None, description="Chunks pre-estructurados")
    user_id: str = Field("local_user")


class PinNoteRequest(BaseModel):
    title: str = Field("Nota Forense", description="Título de la nota fijada")
    content: str = Field(..., description="Contenido de la nota")
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    user_id: str = Field("local_user")


# ─── SUBPROCESOS DE PIPELINE ───


def run_pipeline_action_task(action: str, single_file: Optional[str] = None) -> None:
    """Ejecuta una acción del pipeline en segundo plano registrando la salida."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    python_exe = sys.executable

    pipeline_logs.append(f"[{timestamp}] [START] Ejecutando acción: '{action}'...")
    cmd_map = {
        "convert": [python_exe, "convert_normativas.py"],
        "convert_text": [python_exe, "convert_normativas.py", "--only-text"],
        "convert_ocr": [python_exe, "convert_normativas.py", "--only-ocr"],
        "resume": [python_exe, "convert_normativas.py", "--resume"],
        "qa_validate": [python_exe, "-m", "jullbrain.transforms.validator", str(INFORMACION_RAG_DIR)],
        "postprocess": [python_exe, "convert_normativas.py", "--post-process-only"],
        "embed": [python_exe, "convert_normativas.py", "--bootstrap-models"],
        "qa_test": [python_exe, "-m", "unittest", "discover", "tests"],
        "clean_cache": [python_exe, "-c", "from jullbrain.runtime.cleanup import purge_conversion_cache, purge_pycache; print(purge_pycache(), purge_conversion_cache(preserve_in_progress=True))"],
    }

    if action == "single_file" and single_file:
        cand = Path(single_file)
        if not cand.is_absolute():
            cand = DATOS_BRUTOS_DIR / cand
        cand_resolved = cand.resolve()
        if DATOS_BRUTOS_DIR.resolve() not in cand_resolved.parents or not cand_resolved.exists():
            pipeline_logs.append(f"[{timestamp}] [ERROR] Ruta fuera de RAG/datos_brutos o inexistente: {single_file}")
            return
        cmd = [python_exe, "convert_normativas.py", "--single-file", str(cand_resolved)]
    else:
        cmd = cmd_map.get(action)
    if not cmd:
        pipeline_logs.append(f"[{timestamp}] [ERROR] Acción no reconocida: '{action}'")
        return

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(BASE_DIR),
        )
        if proc.stdout:
            for line in proc.stdout:
                cleaned = line.strip()
                if cleaned:
                    pipeline_logs.append(cleaned)
        proc.wait()
        end_time = datetime.now().strftime("%H:%M:%S")
        if proc.returncode == 0:
            pipeline_logs.append(f"[{end_time}] [OK] Acción '{action}' finalizada (código 0).")
        else:
            pipeline_logs.append(f"[{end_time}] [ERROR] Acción '{action}' terminó con código {proc.returncode}.")
    except Exception as exc:
        pipeline_logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] [FATAL] Error en '{action}': {exc}")


# ─── ENDPOINTS PRINCIPALES Y WORKSPACE UI ───


@app.get("/")
def read_root():
    """Retorna el descriptor JSON del servidor JullBrain y la ruta del OpenRAG Workspace."""
    cfg = load_pipeline_config(app.state.config_path)
    return {
        "status": "online",
        "system": "JullBrain Enterprise Legal Platform API",
        "version": __version__,
        "semver_spec": SEMVER_SPEC_VERSION,
        "workspace_ui": "/ui",
        "openrag_mode": cfg.get("openrag", {}).get("mode", "embedded"),
        "stack": "100% IBM (Docling Auto GPU/CPU + IBM DPK + Granite 3.3 + Granite Embedding Multilingual R2 + Granite Guardian 6D + OpenRAG)",
        "runtime_env": detect_runtime_env(),
    }


@app.get("/ui")
def openrag_workspace_ui():
    """Sirve la interfaz web JullBrain OpenRAG Workspace (estilo AnythingLLM)."""
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Interfaz /ui no encontrada.")
    return FileResponse(str(index_file), media_type="text/html; charset=utf-8")


@app.get("/health")
def health_check():
    """Verifica salud de los componentes IBM, bóveda local, OpenRAG y cadena forense."""
    openrag_status = default_openrag_adapter.get_status()
    guardian_status = "available" if default_guardian_guardrail.is_model_available() else "standby"
    host_info = analizar_computadora_host()
    return {
        "status": "healthy",
        "version": __version__,
        "semver": get_version_metadata(),
        "runtime_env": detect_runtime_env(),
        "docling_device": host_info["docling_device"],
        "gpu_compatible": host_info["gpu_compatible"],
        "gpu_disabled": host_info["gpu_disabled"],
        "openrag": openrag_status,
        "granite_guardian": guardian_status,
        "notebook_storage": Path(default_notebook_manager.storage_dir).exists(),
        "models_vault": MODELS_VAULT_DIR.exists(),
        "audit_logger": True,
    }


@app.get("/api/v1/security/vault")
def inspect_model_vault():
    """Audita el manifiesto SHA-256 de la bóveda local `RAG/modelos_ia/`."""
    return default_audit_logger.seal_and_verify_model_vault()


@app.get("/api/v1/ibm/models")
def get_ibm_models_status():
    """Expone configuración activa IBM, perfil CPU, bóveda y modelos disponibles en Ollama."""
    cfg = load_pipeline_config(app.state.config_path)
    host_info = analizar_computadora_host()
    openrag_status = default_openrag_adapter.get_status()
    vault = default_audit_logger.seal_and_verify_model_vault()
    return {
        "version": __version__,
        "runtime_env": detect_runtime_env(),
        "cpu": {
            "procesador": host_info["procesador"],
            "nucleos_fisicos": host_info["nucleos_fisicos"],
            "nucleos_logicos": host_info["nucleos_logicos"],
            "hilos_docling": host_info["hilos_optimos_docling"],
            "docling_device": host_info["docling_device"],
            "gpu_compatible": host_info["gpu_compatible"],
            "gpu_disabled": host_info["gpu_disabled"],
            "gpu_resumen": host_info["gpu_resumen"],
            "perfil_hardware": host_info["perfil_hardware"],
            "ram_disponible_gb": host_info["ram_disponible_gb"],
            "ram_total_gb": host_info["ram_total_gb"],
        },
        "ibm_stack": {
            "granite_model": cfg.get("granite_model"),
            "granite_temperature": cfg.get("granite_temperature", 0.0),
            "embedding_model": cfg.get("embedding_model"),
            "embedding_dim": cfg.get("embedding_dim", 768),
            "guardian_model": cfg.get("guardian_model"),
            "redact_pii": default_guardian_guardrail.redact_pii,
        },
        "openrag": openrag_status,
        "vault": vault,
    }


@app.post("/api/v1/ibm/config")
def update_ibm_config(req: IBMConfigUpdateRequest):
    """Actualiza configuración operativa manteniendo gobernanza 100% IBM y temperatura jurídica [0.0, 0.1]."""
    cfg = load_pipeline_config(app.state.config_path)

    if req.openrag_mode is not None:
        mode = req.openrag_mode.strip().lower()
        if mode not in ("embedded", "external"):
            raise HTTPException(status_code=400, detail="openrag_mode debe ser 'embedded' o 'external'.")
        cfg.setdefault("openrag", {})["mode"] = mode

    if req.openrag_api_url is not None:
        cfg.setdefault("openrag", {})["api_url"] = req.openrag_api_url.strip()

    if req.granite_model is not None:
        candidate = req.granite_model.strip()
        if not is_ibm_model_allowed(candidate):
            raise HTTPException(
                status_code=400,
                detail=f"Modelo '{candidate}' rechazado: solo se permiten modelos IBM Granite.",
            )
        cfg["granite_model"] = candidate

    if req.granite_temperature is not None:
        try:
            cfg["granite_temperature"] = validate_temperature(req.granite_temperature)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if req.redact_pii is not None:
        default_guardian_guardrail.redact_pii = bool(req.redact_pii)

    try:
        save_pipeline_config(cfg, config_path=app.state.config_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    default_audit_logger.log_event(
        event_type="IBM_CONFIG_UPDATED",
        user_id="workspace_operator",
        action_details={
            "openrag_mode": cfg.get("openrag", {}).get("mode"),
            "granite_model": cfg.get("granite_model"),
            "granite_temperature": cfg.get("granite_temperature"),
            "redact_pii": default_guardian_guardrail.redact_pii,
        },
    )
    return {"status": "updated", "config": get_ibm_models_status()}


# ─── PIPELINE Y CARGA DOCUMENTAL ───


@app.post("/api/v1/pipeline/action")
def trigger_action(req: ActionRequest, background_tasks: BackgroundTasks):
    """Dispara acciones del pipeline de forma asíncrona."""
    valid_actions = [
        "convert",
        "convert_text",
        "convert_ocr",
        "resume",
        "single_file",
        "qa_validate",
        "postprocess",
        "embed",
        "qa_test",
        "clean_cache",
    ]
    if req.action not in valid_actions:
        raise HTTPException(status_code=400, detail=f"Acción inválida. Debe ser una de: {valid_actions}")
    if req.action == "single_file" and not req.single_file:
        raise HTTPException(status_code=400, detail="single_file es requerido cuando action='single_file'.")

    background_tasks.add_task(run_pipeline_action_task, req.action, req.single_file)
    return {"status": "dispatched", "action": req.action, "message": f"Acción '{req.action}' iniciada."}


@app.get("/api/v1/pipeline/logs")
def get_pipeline_logs():
    """Retorna las últimas líneas del log en tiempo real."""
    return {"logs": list(pipeline_logs)}


@app.post("/api/v1/upload")
async def upload_document(
    file: UploadFile = File(...),
    category: str = Form("Otras"),
    client_sha256: Optional[str] = Form(None),
    notebook_id: Optional[str] = Form(None),
):
    """Recibe un documento (PDF, DOCX o Imagen), valida firma binaria forense, calcula SHA-256 y lo almacena en `RAG/datos_brutos/`."""
    allowed_exts = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
    safe_filename = Path(file.filename or "").name
    ext = Path(safe_filename).suffix.lower()
    if ext not in allowed_exts or ".." in safe_filename:
        raise HTTPException(
            status_code=400,
            detail="Formato no permitido. Use PDF, DOCX o Imagen forense (.png, .jpg, .tiff, .bmp, .webp).",
        )

    content = await file.read()
    magic_check = validate_pdf_magic_bytes(content) if ext == ".pdf" else validate_document_magic_bytes(content, safe_filename)
    if not magic_check.get("valid", False):
        raise HTTPException(
            status_code=400,
            detail=f"El archivo no posee una firma binaria válida ({magic_check.get('reason', 'INVALID_SIGNATURE')}).",
        )

    clean_cat = "".join(c for c in category if c.isalnum() or c in ("-", "_", " ")).strip() or "Otras"
    target_dir = DATOS_BRUTOS_DIR / clean_cat
    target_dir.mkdir(parents=True, exist_ok=True)
    target_file = target_dir / safe_filename

    size_bytes = len(content)
    server_sha256 = hashlib.sha256(content).hexdigest()
    target_file.write_bytes(content)

    integrity_match = True
    if client_sha256 and client_sha256.lower() != server_sha256.lower():
        integrity_match = False

    default_audit_logger.log_event(
        event_type="UPLOAD_DOCUMENT",
        user_id="local_user",
        notebook_id=notebook_id,
        document_sha256=server_sha256,
        action_details={
            "filename": safe_filename,
            "category": clean_cat,
            "size_bytes": size_bytes,
            "sha256": server_sha256,
            "integrity_verified": integrity_match,
        },
    )

    return {
        "status": "success",
        "filename": safe_filename,
        "category": clean_cat,
        "size_bytes": size_bytes,
        "sha256": server_sha256,
        "integrity_verified": integrity_match,
        "path": str(target_file),
    }


@app.get("/api/v1/documents")
def list_documents():
    """Lista documentos brutos y normativas íntegras disponibles (filtrando corruptos por Puerta Error Cero)."""
    allowed_raw = {".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
    raw_docs: List[Dict[str, Any]] = []
    raw_by_rel_stem: Dict[str, Path] = {}
    if DATOS_BRUTOS_DIR.exists():
        for src_file in sorted(DATOS_BRUTOS_DIR.rglob("*")):
            if not src_file.is_file() or src_file.suffix.lower() not in allowed_raw or src_file.name.startswith(("_", "~")):
                continue
            rel = src_file.relative_to(DATOS_BRUTOS_DIR)
            raw_by_rel_stem[str(rel.with_suffix("")).replace("\\", "/")] = src_file
            cat = rel.parent.name if rel.parent.name else "Raíz"
            md_target = INFORMACION_RAG_DIR / rel.with_suffix(".md")
            comp = check_md_completeness(src_file, md_target)
            is_conv = bool(comp.get("complete", False))
            parcial = (
                inspect_partial_conversion_progress(src_file, input_root=DATOS_BRUTOS_DIR)
                if not is_conv
                else {"has_progress": False, "completed_pages": 0, "total_pages": 1, "next_page": 1, "percent": 0.0}
            )
            raw_docs.append({
                "category": cat,
                "filename": src_file.name,
                "rel_path": str(rel).replace("\\", "/"),
                "size_bytes": src_file.stat().st_size,
                "is_converted": is_conv,
                "is_corrupt": bool(comp.get("exists", False) and not comp.get("complete", False)),
                "is_paused": bool(parcial.get("has_progress", False)),
                "completed_pages": parcial.get("completed_pages", 0),
                "total_pages": parcial.get("total_pages", 1),
                "next_page": parcial.get("next_page", 1),
                "percent": parcial.get("percent", 0.0),
            })

    corpus_docs: List[Dict[str, Any]] = []
    corrupt_count = 0
    if INFORMACION_RAG_DIR.exists():
        for md_file in sorted(INFORMACION_RAG_DIR.rglob("*.md")):
            rel_md = md_file.relative_to(INFORMACION_RAG_DIR)
            rel_stem = str(rel_md.with_suffix("")).replace("\\", "/")
            src_match = raw_by_rel_stem.get(rel_stem)
            if src_match is not None:
                comp_md = check_md_completeness(src_match, md_file)
                if not comp_md.get("complete", False):
                    corrupt_count += 1
                    continue
            elif md_file.stat().st_size < 120:
                corrupt_count += 1
                continue

            rama = ""
            vigencia = "VIGENTE"
            try:
                with open(md_file, "r", encoding="utf-8", errors="ignore") as fh:
                    head = fh.read(900)
                m_r = re.search(r"^rama_derecho:\s*['\"]?([^'\"\r\n]+)", head, re.MULTILINE)
                m_v = re.search(r"^estado_vigencia:\s*['\"]?([^'\"\r\n]+)", head, re.MULTILINE)
                if m_r:
                    rama = m_r.group(1).strip()
                if m_v:
                    vigencia = m_v.group(1).strip()
            except Exception:
                pass

            chunks_file = CHUNKS_DIR / rel_md.with_suffix("") / "hierarchical_chunks.json"
            corpus_docs.append({
                "document_id": md_file.stem,
                "title": md_file.stem.replace("_", " "),
                "category": rel_md.parent.name if rel_md.parent.name else "Raíz",
                "rama_derecho": rama or (rel_md.parent.name.lower() if rel_md.parent.name else "general"),
                "estado_vigencia": vigencia,
                "source_md_path": str(rel_md).replace("\\", "/"),
                "has_chunks": chunks_file.exists() or md_file.with_suffix(".json").exists(),
            })

    return {
        "documents": raw_docs,
        "total": len(raw_docs),
        "corpus_ready": corpus_docs,
        "total_corpus_ready": len(corpus_docs),
        "corrupt_excluded": corrupt_count,
    }


# ─── CUADERNOS ESTILO ANYTHINGLLM ───


@app.post("/api/v1/notebooks", status_code=status.HTTP_201_CREATED)
def create_notebook(req: NotebookCreateRequest):
    """Crea un cuaderno / expediente legal firmado con SHA-256."""
    try:
        notebook = default_notebook_manager.create_notebook(
            name=req.name,
            description=req.description,
            user_id=req.user_id,
        )
        return {"status": "success", "notebook": notebook}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/v1/notebooks")
def list_notebooks(user_id: Optional[str] = None):
    """Lista los cuadernos registrados en `RAG/notebooks_db/`."""
    return {"notebooks": default_notebook_manager.list_notebooks(user_id=user_id)}


@app.get("/api/v1/notebooks/{notebook_id}")
def load_notebook(notebook_id: str, user_id: str = "local_user"):
    """Carga un cuaderno verificando obligatoriamente su firma SHA-256."""
    try:
        notebook = default_notebook_manager.verify_and_load_notebook(notebook_id, user_id)
        indexed = default_hybrid_indexer.list_indexed_documents(notebook_id)
        return {"status": "verified", "notebook": notebook, "indexed_documents": indexed}
    except NotebookIntegrityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/api/v1/notebooks/{notebook_id}")
def delete_notebook(notebook_id: str, user_id: str = "local_user"):
    """Elimina un cuaderno transaccionalmente con respaldo de rollback."""
    try:
        success = default_notebook_manager.delete_notebook_transactional(notebook_id, user_id)
        return {"status": "deleted", "notebook_id": notebook_id, "success": success}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/v1/notebooks/{notebook_id}/documents/attach")
def attach_document_to_notebook(notebook_id: str, req: AttachDocumentRequest):
    """
    Vincula una normativa del corpus `RAG/`, texto legal directo o chunks estructurados
    dentro del cuaderno activo e indexa atómicamente por artículo.
    """
    try:
        default_notebook_manager.verify_and_load_notebook(notebook_id, req.user_id)
    except NotebookIntegrityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    doc_id = Path(req.document_id).stem or req.document_id
    chunks_to_index: List[Dict[str, Any]] = []
    source_label = ""
    doc_sha256 = ""

    if req.chunks:
        chunks_to_index = req.chunks
        source_label = "inline_chunks"
    elif req.raw_text and req.raw_text.strip():
        legal_md = legalize(req.raw_text, document_name=doc_id)
        meta = extract_metadata(legal_md, filename=doc_id)
        chunker = LegalArticleChunker()
        chunks_to_index = chunker.chunk_legal_markdown(legal_md, document_id=doc_id, metadata=meta)
        if not chunks_to_index:
            chunks_to_index = [{
                "id": f"{doc_id}_full_1",
                "document_id": doc_id,
                "article": "Texto Íntegro",
                "page_number": 1,
                "content": req.raw_text.strip(),
            }]
        doc_sha256 = hashlib.sha256(req.raw_text.encode("utf-8")).hexdigest()
        source_label = "direct_text"
    elif req.source_md_path:
        rel = Path(req.source_md_path)
        md_file = (INFORMACION_RAG_DIR / rel).resolve()
        if INFORMACION_RAG_DIR.resolve() not in md_file.parents or not md_file.exists():
            raise HTTPException(status_code=404, detail=f"Archivo Markdown no encontrado en corpus: {req.source_md_path}")

        chunks_json = CHUNKS_DIR / rel.with_suffix("") / "hierarchical_chunks.json"
        alt_json = md_file.with_suffix(".json")
        if chunks_json.exists():
            chunks_to_index = json.loads(chunks_json.read_text(encoding="utf-8"))
        elif alt_json.exists():
            chunks_to_index = json.loads(alt_json.read_text(encoding="utf-8"))
        else:
            md_text = md_file.read_text(encoding="utf-8", errors="replace")
            meta = extract_metadata(md_text, filename=md_file.stem)
            chunks_to_index = LegalArticleChunker().chunk_legal_markdown(md_text, document_id=doc_id, metadata=meta)
        doc_sha256 = hashlib.sha256(md_file.read_bytes()).hexdigest()
        source_label = str(rel).replace("\\", "/")
    else:
        raise HTTPException(status_code=400, detail="Debe proporcionar `source_md_path`, `raw_text` o `chunks`.")

    indexed_count = default_openrag_adapter.index_notebook_documents(
        notebook_id=notebook_id,
        doc_id=doc_id,
        chunks=chunks_to_index,
        compute_embeddings=True,
    )
    updated_nb = default_notebook_manager.attach_document(
        notebook_id=notebook_id,
        doc_record={
            "document_id": doc_id,
            "title": doc_id.replace("_", " "),
            "source_path": source_label,
            "chunks_count": indexed_count,
            "sha256": doc_sha256,
        },
        user_id=req.user_id,
    )
    return {
        "status": "attached",
        "notebook_id": notebook_id,
        "document_id": doc_id,
        "chunks_indexed": indexed_count,
        "notebook": updated_nb,
    }


@app.delete("/api/v1/notebooks/{notebook_id}/documents/{doc_id}")
def detach_document_from_notebook(notebook_id: str, doc_id: str, user_id: str = "local_user"):
    """Desvincula un documento del cuaderno y elimina sus chunks del índice del cuaderno."""
    try:
        removed_chunks = default_hybrid_indexer.remove_document_chunks(notebook_id, doc_id)
        updated_nb = default_notebook_manager.detach_document(notebook_id, doc_id, user_id=user_id)
        return {
            "status": "detached",
            "notebook_id": notebook_id,
            "document_id": doc_id,
            "removed_chunks": removed_chunks,
            "notebook": updated_nb,
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except NotebookIntegrityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.get("/api/v1/notebooks/{notebook_id}/history")
def get_notebook_history(notebook_id: str, user_id: str = "local_user"):
    """Retorna el historial de consultas verificadas del cuaderno."""
    try:
        default_notebook_manager.verify_and_load_notebook(notebook_id, user_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except NotebookIntegrityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {"notebook_id": notebook_id, "history": default_notebook_manager.get_chat_history(notebook_id)}


@app.post("/api/v1/notebooks/{notebook_id}/notes")
def pin_notebook_note(notebook_id: str, req: PinNoteRequest):
    """Fija una nota forense con citas verificadas dentro del cuaderno."""
    try:
        note = default_notebook_manager.add_note(
            notebook_id=notebook_id,
            title=req.title,
            content=req.content,
            citations=req.citations,
            user_id=req.user_id,
        )
        return {"status": "pinned", "notebook_id": notebook_id, "note": note}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except NotebookIntegrityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/api/v1/openrag/sync/{notebook_id}")
def sync_notebook_openrag(notebook_id: str):
    """Sincroniza el cuaderno hacia servidor externo IBM OpenRAG si está habilitado."""
    return default_openrag_adapter.sync_notebook_to_external(notebook_id)


# ─── CONSULTA RAG IBM GRANITE + GUARDIAN ───


@app.post("/api/v1/query")
def execute_rag_query(req: QueryRequest):
    """Ejecuta el pipeline RAG completo sobre el cuaderno con IBM OpenRAG + Granite 3.3 + Guardian 6D."""
    result = default_openrag_adapter.query_notebook(
        notebook_id=req.notebook_id,
        user_message=req.user_message,
        user_id=req.user_id,
        top_k=req.top_k,
        redact_pii=req.redact_pii,
        vigencia_filter=req.vigencia_filter,
        rama_filter=req.rama_filter,
    )

    if (Path(default_notebook_manager.storage_dir) / req.notebook_id / "metadata.json").exists():
        default_notebook_manager.append_chat_turn(
            req.notebook_id,
            {
                "query": req.user_message,
                "response": result.get("response", ""),
                "semaforo": result.get("semaforo", {}),
                "citations": result.get("citations", []),
                "chain_of_custody": result.get("chain_of_custody", {}),
                "evidence_found": result.get("evidence_found", False),
            },
        )

    return result


@app.post("/api/v1/dictamenes/export")
def export_preliminary_opinion(req: ExportDictamenRequest):
    """Exporta un Dictamen Preliminar Jurídico con Cadena de Custodia Inmutable en `RAG/dictamenes_preliminares/`."""
    out_dir = Path(getattr(app.state, "dictamenes_dir", DICTAMENES_DIR))
    out_dir.mkdir(parents=True, exist_ok=True)

    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", req.expediente_name).strip("_")[:40] or "expediente"
    ts_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_md = out_dir / f"dictamen_{slug}_{ts_tag}.md"
    out_json = out_dir / f"dictamen_{slug}_{ts_tag}.json"

    coc = dict(req.chain_of_custody or {})
    sem_status = str(req.semaforo.get("status", "GROUNDED_OK"))
    sem_label = str(req.semaforo.get("label", sem_status))

    md_doc = (
        f"# DICTAMEN PRELIMINAR JURÍDICO — {req.expediente_name}\n\n"
        f"- **Fecha UTC:** `{coc.get('timestamp_utc', datetime.now().isoformat())}`\n"
        f"- **Cuaderno Forense:** `{req.notebook_id}`\n"
        f"- **Consulta:** {req.query}\n"
        f"- **Semáforo IBM Granite Guardian 6D:** `{sem_status}` ({sem_label})\n"
        f"- **Evento Forense:** `{coc.get('audit_event_id', '')}`\n"
        f"- **Firma Cadena Inmutable (`HMAC-SHA256`):** `{coc.get('audit_hmac_sha256', '')}`\n\n"
        f"---\n\n{req.response}\n"
    )
    out_md.write_text(md_doc, encoding="utf-8")
    exported_sha = compute_file_sha256(out_md)
    coc["exported_md_path"] = str(out_md)
    coc["exported_md_sha256"] = exported_sha

    out_json.write_text(
        json.dumps(
            {
                "expediente": req.expediente_name,
                "notebook_id": req.notebook_id,
                "consulta": req.query,
                "semaforo": req.semaforo,
                "citations": req.citations,
                "chain_of_custody": coc,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    audit_ev = default_audit_logger.log_event(
        event_type="PRELIMINARY_OPINION_EXPORTED",
        user_id=req.user_id,
        notebook_id=req.notebook_id,
        document_sha256=exported_sha,
        action_details={
            "expediente": req.expediente_name,
            "dictamen_md": out_md.name,
            "dictamen_json": out_json.name,
            "semaforo": sem_status,
        },
    )

    return {
        "status": "exported",
        "filename": out_md.name,
        "sha256": exported_sha,
        "audit_event_id": audit_ev.get("event_id", ""),
        "markdown_content": md_doc,
        "chain_of_custody": coc,
    }


# ─── AUDITORÍA FORENSE HMAC-SHA256 ───


@app.get("/api/v1/audit")
def get_audit_trail(limit: int = 50):
    """Retorna registros reales desde `logs/audit_forensic.jsonl` y el estado de cadena HMAC-SHA256."""
    return {
        "audit_logs": default_audit_logger.read_recent_events(limit=limit),
        "chain_integrity": default_audit_logger.verify_log_integrity(),
    }


def run_server() -> None:
    """Inicia el servidor FastAPI en el puerto configurado (default 8080)."""
    import uvicorn

    port = get_server_port()
    uvicorn.run("jullbrain.interfaces.api:app", host="127.0.0.1", port=port, reload=False)
