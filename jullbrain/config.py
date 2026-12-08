"""
jullbrain/config.py — Fuente Única de Configuración Soberana y Rutas RAG/
========================================================================
Centraliza la carga/validación de `pipeline_config.json`, `oracle_config.json`,
las rutas del núcleo `RAG/` y la gobernanza estricta 100% IBM con autoconfiguración
adaptativa de hardware (GPU compatible / CPU) para los 2 únicos entornos autorizados:
`local` (Auto GPU/CPU) y `oracle_free_tier` (ARM64 CPU).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Literal

from jullbrain.version import __version__

RuntimeEnv = Literal["local", "oracle_free_tier"]

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "pipeline_config.json"
ORACLE_CONFIG_PATH = BASE_DIR / "oracle_config.json"

RAG_DIR = BASE_DIR / "RAG"
DATOS_BRUTOS_DIR = RAG_DIR / "datos_brutos"
INFORMACION_RAG_DIR = RAG_DIR / "Informacion_docling_rag"
CHUNKS_DIR = RAG_DIR / "normativas_chunks"
MODELS_VAULT_DIR = RAG_DIR / "modelos_ia"
DOCLING_MODELS_DIR = MODELS_VAULT_DIR / "docling"
EASYOCR_MODELS_DIR = MODELS_VAULT_DIR / "easyocr"
GRANITE_EMB_DIR = MODELS_VAULT_DIR / "granite_embeddings"
GRANITE_LLM_DIR = MODELS_VAULT_DIR / "granite_llm"
GRANITE_GUARDIAN_DIR = MODELS_VAULT_DIR / "granite_guardian"
HF_CACHE_DIR = MODELS_VAULT_DIR / "huggingface"
TORCH_CACHE_DIR = MODELS_VAULT_DIR / "torch"
OLLAMA_MODELS_DIR = MODELS_VAULT_DIR / "ollama"
NOTEBOOKS_DB_DIR = RAG_DIR / "notebooks_db"
LIGHTRAG_DB_DIR = RAG_DIR / "lightrag_db"
DICTAMENES_DIR = RAG_DIR / "dictamenes_preliminares"

LOGS_DIR = BASE_DIR / "logs"
AUDIT_LOG_FILE = LOGS_DIR / "audit_forensic.jsonl"
CACHE_DIR = BASE_DIR / ".conversion_cache"
MANIFEST_PATH = CACHE_DIR / "manifest.json"

IBM_MODEL_PREFIXES = (
    "ibm-granite/",
    "ibm/granite",
    "granite3",
    "granite-embedding",
    "granite-guardian",
    "granite-docling",
)

DEFAULT_PIPELINE_CONFIG: Dict[str, Any] = {
    "version": __version__,
    "semver_spec": "2.0.0",
    "ocr_activo": True,
    "generar_chunks": True,
    "min_article_chars": 50,
    "quality_threshold_critical": 0.90,
    "quality_threshold_warning": 0.95,
    "rutas_rag": {
        "nucleo_rag": "./RAG",
        "datos_brutos": "./RAG/datos_brutos",
        "informacion_docling_rag": "./RAG/Informacion_docling_rag",
        "normativas_chunks": "./RAG/normativas_chunks",
        "modelos_ia": "./RAG/modelos_ia",
        "notebooks_db": "./RAG/notebooks_db",
        "lightrag_db": "./RAG/lightrag_db",
        "dictamenes_preliminares": "./RAG/dictamenes_preliminares",
    },
    "expediente_judicial": {
        "forzar_ocr_expedientes_escaneados": True,
        "verificar_inmutabilidad_fuente_pre_post_docling": True,
        "sello_por_documento": "*.seal.sha256.json",
        "sello_por_expediente": "RAG/dictamenes_preliminares/sello_forense_<expediente>.json",
        "bloquear_dictamen_si_fuente_alterada": True,
    },
    "docling_cpu": {
        "device": "auto",
        "auto_tune_threads": True,
        "modo_transformacion": "pdf_hibrido_auto_ocr",
        "iniciar_siempre_en_pdf": True,
        "ocr_auto_detect": True,
        "ocr_auto_en_imagenes": True,
        "bitmap_area_threshold": 0.012,
        "escalado_sin_perdida": True,
        "ocr_lang": ["es"],
        "table_mode": "accurate",
        "artifacts_path": "./RAG/modelos_ia/docling",
        "batch_pages": 15,
    },
    "granite_model": "granite3.3:8b",
    "granite_hf_model": "ibm-granite/granite-3.3-8b-instruct-GGUF",
    "granite_temperature": 0.0,
    "granite_max_temperature": 0.1,
    "granite_top_p": 0.05,
    "granite_top_k": 20,
    "granite_repeat_penalty": 1.15,
    "granite_fixed_seed": 42,
    "granite_context_window": 128000,
    "embedding_model": "ibm-granite/granite-embedding-311m-multilingual-r2",
    "embedding_dim": 768,
    "embedding_backend": "sentence-transformers",
    "embedding_batch_size": 32,
    "embedding_device": "auto",
    "embedding_cache_dir": "./RAG/modelos_ia/granite_embeddings",
    "guardian_enabled": True,
    "guardian_model": "ibm/granite3.2-guardian:5b",
    "guardian_confidence_threshold": 0.85,
    "openrag": {
        "mode": "embedded",
        "api_url": "http://localhost:3000",
        "langflow_url": "http://localhost:7860",
        "opensearch_url": "http://localhost:9200",
        "auto_sync_notebooks": False,
    },
    "lightrag_enabled": True,
    "lightrag_working_dir": "./RAG/lightrag_db",
    "lightrag_mode": "hybrid",
    "ciberseguridad_ibm": {
        "air_gapped_local_models": True,
        "zero_telemetry": True,
        "trust_remote_code": False,
        "verify_model_sha256": True,
        "hmac_sha256_audit_chain": True,
        "pii_detection_enabled": True,
        "hap_guard_enabled": True,
        "prompt_injection_guard": True,
        "strict_pdf_magic_bytes": True,
    },
    "entorno_activo": "local",
    "local_profile": {
        "device": "auto",
        "docling_device": "auto",
        "embedding_device": "auto",
        "embedding_batch_size": 32,
        "table_mode": "accurate",
        "max_workers": 2,
    },
    "oracle_free_tier_profile": {
        "shape": "VM.Standard.A1.Flex",
        "ocpus": 4,
        "memory_gb": 24,
        "device": "cpu",
        "docling_device": "cpu",
        "docling_threads": 4,
        "embedding_device": "cpu",
        "embedding_batch_size": 16,
        "table_mode": "fast",
        "max_workers": 1,
        "modelos_locales_dir": "/opt/jullbrain/RAG/modelos_ia",
    },
}


def ensure_rag_directories() -> None:
    """Garantiza la existencia de la estructura completa del núcleo RAG/ y logs/."""
    for folder in (
        RAG_DIR,
        DATOS_BRUTOS_DIR,
        INFORMACION_RAG_DIR,
        CHUNKS_DIR,
        MODELS_VAULT_DIR,
        DOCLING_MODELS_DIR,
        EASYOCR_MODELS_DIR,
        GRANITE_EMB_DIR,
        GRANITE_LLM_DIR,
        GRANITE_GUARDIAN_DIR,
        HF_CACHE_DIR,
        TORCH_CACHE_DIR,
        OLLAMA_MODELS_DIR,
        NOTEBOOKS_DB_DIR,
        LIGHTRAG_DB_DIR,
        DICTAMENES_DIR,
        LOGS_DIR,
        CACHE_DIR,
    ):
        folder.mkdir(parents=True, exist_ok=True)


def is_ibm_model_allowed(model_name: str) -> bool:
    """Valida que el identificador de modelo pertenezca exclusivamente al stack IBM Granite/Docling."""
    if not model_name or not isinstance(model_name, str):
        return False
    normalized = model_name.strip().lower()
    return any(normalized.startswith(prefix) for prefix in IBM_MODEL_PREFIXES)


def validate_temperature(temp: float) -> float:
    """Exige que la temperatura de inferencia jurídica permanezca en [0.0, 0.1]."""
    val = float(temp)
    if val < 0.0 or val > 0.1:
        raise ValueError(f"Temperatura jurídica inválida ({val}): debe estar estrictamente en [0.0, 0.1].")
    return val


def load_pipeline_config(config_path: Path = CONFIG_PATH) -> Dict[str, Any]:
    """Carga `pipeline_config.json` fusionado sobre los valores por defecto seguros."""
    merged = json.loads(json.dumps(DEFAULT_PIPELINE_CONFIG))
    if config_path.exists():
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for key, val in raw.items():
                    if isinstance(val, dict) and isinstance(merged.get(key), dict):
                        merged[key].update(val)
                    else:
                        merged[key] = val
        except Exception:
            pass
    return merged


def save_pipeline_config(cfg: Dict[str, Any], config_path: Path = CONFIG_PATH) -> None:
    """Valida gobernanza IBM y persiste `pipeline_config.json` de forma segura."""
    granite_model = str(cfg.get("granite_model", DEFAULT_PIPELINE_CONFIG["granite_model"]))
    embedding_model = str(cfg.get("embedding_model", DEFAULT_PIPELINE_CONFIG["embedding_model"]))
    guardian_model = str(cfg.get("guardian_model", DEFAULT_PIPELINE_CONFIG["guardian_model"]))

    for label, model in (
        ("granite_model", granite_model),
        ("embedding_model", embedding_model),
        ("guardian_model", guardian_model),
    ):
        if not is_ibm_model_allowed(model):
            raise ValueError(f"Modelo no autorizado en {label}: '{model}'. Solo se permite tecnología IBM.")

    cfg["granite_temperature"] = validate_temperature(cfg.get("granite_temperature", 0.0))
    # Autoconfiguración adaptativa: solo se admiten 'auto' (GPU compatible o CPU) o 'cpu' explícito.
    allowed_devices = ("auto", "cpu")
    docling_section = cfg.setdefault("docling_cpu", {})
    if str(docling_section.get("device", "auto")).lower() not in allowed_devices:
        docling_section["device"] = "auto"
    if str(cfg.get("embedding_device", "auto")).lower() not in allowed_devices:
        cfg["embedding_device"] = "auto"
    config_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def detect_runtime_env() -> RuntimeEnv:
    """Determina si la ejecución actual es `local` (Windows) u `oracle_free_tier` (OCI ARM64/Podman)."""
    env = os.getenv("JULLBRAIN_ENV", "").strip().lower()
    if env in ("oracle_free_tier", "oracle", "podman"):
        return "oracle_free_tier"
    if Path("/run/.containerenv").exists():
        return "oracle_free_tier"
    cfg = load_pipeline_config()
    cfg_env = str(cfg.get("entorno_activo", "local")).strip().lower()
    return "oracle_free_tier" if cfg_env in ("oracle_free_tier", "oracle") else "local"


def get_server_port() -> int:
    """Retorna el puerto unificado del servidor FastAPI / OpenRAG Workspace (default 8080)."""
    raw = os.getenv("JULLBRAIN_PORT", "8080").strip()
    try:
        port = int(raw)
        return port if 1 <= port <= 65535 else 8080
    except ValueError:
        return 8080


def get_active_profile(cfg: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Retorna el perfil de cómputo activo (`local_profile` Auto GPU/CPU u `oracle_free_tier_profile` ARM64 CPU)."""
    loaded = cfg or load_pipeline_config()
    env = detect_runtime_env()
    if env == "oracle_free_tier":
        return dict(loaded.get("oracle_free_tier_profile", DEFAULT_PIPELINE_CONFIG["oracle_free_tier_profile"]))
    return dict(loaded.get("local_profile", DEFAULT_PIPELINE_CONFIG["local_profile"]))
