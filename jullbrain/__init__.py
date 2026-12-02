"""
jullbrain — Paquete Modular Senior (IBM Data Prep Kit, IBM Docling CPU-Only & IBM OpenRAG)
===========================================================================================
Organiza el ecosistema JullBrain v0.4.0 bajo la arquitectura oficial de IBM Research:
- `jullbrain.config`        : Configuración soberana, rutas `RAG/` y gobernanza 100% IBM.
- `jullbrain.version`       : Fuente Única de Verdad (SSOT) SemVer 2.0.0 (`0.4.0`).
- `jullbrain.dpk_framework` : Motor de Transformaciones Deterministas (IBM Data Prep Kit - DPK).
- `jullbrain.transforms`    : Etapa 1 — Ingesta Docling (CPU-Only), Jerarquía, Metadata, Chunker y Validación.
- `jullbrain.granite`       : Etapa 2 — Embeddings Granite R2 (768d), RAG Engine, OpenRAG Adapter y LightRAG.
- `jullbrain.security`      : Etapa 3 — Guardrails Cognitivos 6D (Granite Guardian) y Custodia HMAC-SHA256.
- `jullbrain.retrieval`     : Etapa 4 — Indexador Híbrido Local BM25 + k-NN RRF y Cuadernos SHA-256.
- `jullbrain.runtime`       : Etapa 5 — Perfilador CPU-Only (Local / OCI Always Free) y Limpieza.
- `jullbrain.interfaces`    : Etapa 6 — Consola TUI Rich, API REST FastAPI Zero-Trust y OpenRAG Workspace (/ui).
"""

from jullbrain.dpk_framework import (
    AbstractIBMTransform,
    ForensicValidatorTransform,
    GraniteGuardianTransform,
    IBMDataPrepPipeline,
    LegalArticleChunkerTransform,
    LegalHierarchyTransform,
    MetadataFrontmatterTransform,
    TransformResult,
)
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

__all__ = [
    "__version__",
    "__version_info__",
    "__git_tag__",
    "SEMVER_SPEC_VERSION",
    "SemanticVersion",
    "CURRENT_SEMVER",
    "PUBLIC_API_DECLARATION",
    "get_version_metadata",
    "AbstractIBMTransform",
    "TransformResult",
    "LegalHierarchyTransform",
    "MetadataFrontmatterTransform",
    "LegalArticleChunkerTransform",
    "ForensicValidatorTransform",
    "GraniteGuardianTransform",
    "IBMDataPrepPipeline",
]
