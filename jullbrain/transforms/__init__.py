"""
jullbrain.transforms — Dominio de Ingesta y Transformación Documental (IBM Data Prep Kit + Docling CPU-Only)
"""

from jullbrain.transforms.legal_chunker import LegalArticleChunker
from jullbrain.transforms.legalizer import clean_noise, detect_instrument_type, legalize, normalize_article_marker
from jullbrain.transforms.metadata_extractor import extract_metadata, inject_frontmatter, sha256_file
from jullbrain.transforms.validator import (
    cross_validate_against_pdf,
    extract_article_blocks,
    validate_article_length,
    validate_md_file,
    validate_sequence,
)


def __getattr__(name: str):
    if name in ("build_cpu_converter", "convert_single_document", "detect_pdf_needs_ocr"):
        from jullbrain.transforms import docling_converter

        return getattr(docling_converter, name)
    if name in (
        "AbstractIBMTransform",
        "TransformResult",
        "LegalHierarchyTransform",
        "MetadataFrontmatterTransform",
        "LegalArticleChunkerTransform",
        "ForensicValidatorTransform",
        "GraniteGuardianTransform",
        "IBMDataPrepPipeline",
    ):
        from jullbrain import dpk_framework

        return getattr(dpk_framework, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "legalize",
    "clean_noise",
    "normalize_article_marker",
    "detect_instrument_type",
    "extract_metadata",
    "inject_frontmatter",
    "sha256_file",
    "LegalArticleChunker",
    "extract_article_blocks",
    "validate_sequence",
    "validate_article_length",
    "validate_md_file",
    "cross_validate_against_pdf",
    "build_cpu_converter",
    "convert_single_document",
    "detect_pdf_needs_ocr",
    "AbstractIBMTransform",
    "TransformResult",
    "LegalHierarchyTransform",
    "MetadataFrontmatterTransform",
    "LegalArticleChunkerTransform",
    "ForensicValidatorTransform",
    "GraniteGuardianTransform",
    "IBMDataPrepPipeline",
]
