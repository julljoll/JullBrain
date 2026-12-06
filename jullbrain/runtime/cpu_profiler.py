"""
jullbrain/runtime/cpu_profiler.py — Perfilador de Procesador (100% CPU-Only)
============================================================================
Analiza el hardware host (Local Windows CPU o Oracle Cloud Always Free ARM64),
calcula la afinidad óptima de hilos para IBM Docling e IBM Granite Embeddings y
bloquea explícitamente cualquier uso de GPU (`CUDA_VISIBLE_DEVICES=""`).
"""

from __future__ import annotations

import os
import platform
import sys
from typing import Any, Dict

from jullbrain.config import (
    BASE_DIR,
    DOCLING_MODELS_DIR,
    GRANITE_EMB_DIR,
    HF_CACHE_DIR,
    MODELS_VAULT_DIR,
    OLLAMA_MODELS_DIR,
    TORCH_CACHE_DIR,
    detect_runtime_env,
    ensure_rag_directories,
)


def analizar_computadora_host() -> Dict[str, Any]:
    """
    Analiza el procesador (CPU), RAM, disco libre, arquitectura, Python y
    la bóveda local `RAG/modelos_ia/` para los 2 únicos entornos autorizados:
    `local` y `oracle_free_tier`.
    """
    ensure_rag_directories()

    so = platform.system()
    arquitectura = platform.machine() or os.environ.get("PROCESSOR_ARCHITECTURE", "x86_64")
    procesador = platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER", "CPU")
    nucleos_logicos = os.cpu_count() or 2
    nucleos_fisicos = max(1, nucleos_logicos // 2)

    ram_total_gb = 8.0
    ram_disponible_gb = 4.0
    disco_libre_gb = 20.0

    try:
        import psutil

        fisicos = psutil.cpu_count(logical=False)
        if fisicos:
            nucleos_fisicos = fisicos
        vm = psutil.virtual_memory()
        ram_total_gb = round(vm.total / (1024 ** 3), 2)
        ram_disponible_gb = round(vm.available / (1024 ** 3), 2)
        du = psutil.disk_usage(str(BASE_DIR))
        disco_libre_gb = round(du.free / (1024 ** 3), 2)
    except Exception:
        pass

    entorno = detect_runtime_env()
    if entorno == "oracle_free_tier":
        # OCI VM.Standard.A1.Flex (4 OCPUs ARM64, 24 GB RAM): 1 worker concurrente para evitar OOM
        hilos_docling = max(2, min(nucleos_logicos, 4))
        workers_lotes = 1
    else:
        hilos_docling = max(2, min(nucleos_logicos - 1, 8)) if nucleos_logicos > 2 else nucleos_logicos
        workers_lotes = max(1, min(2, nucleos_fisicos // 2 if nucleos_fisicos >= 2 else 1))

    archivos_modelos = (
        list(MODELS_VAULT_DIR.rglob("*.safetensors"))
        + list(MODELS_VAULT_DIR.rglob("*.onnx"))
        + list(MODELS_VAULT_DIR.rglob("*.gguf"))
        + list(MODELS_VAULT_DIR.rglob("*.bin"))
    )

    return {
        "entorno": entorno,
        "sistema_operativo": f"{so} {platform.release()} ({platform.version()})",
        "arquitectura": arquitectura,
        "procesador": procesador,
        "nucleos_fisicos": nucleos_fisicos,
        "nucleos_logicos": nucleos_logicos,
        "hilos_optimos_docling": hilos_docling,
        "cpu_hilos_docling": hilos_docling,
        "docling_device": "cpu",
        "embedding_device": "cpu",
        "gpu_disabled": True,
        "workers_optimos": workers_lotes,
        "ram_total_gb": ram_total_gb,
        "ram_disponible_gb": ram_disponible_gb,
        "disco_libre_gb": disco_libre_gb,
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "boveda_modelos_ia": str(MODELS_VAULT_DIR),
        "artefactos_modelos_locales": len(archivos_modelos),
    }


def configurar_entorno_cpu_docling() -> Dict[str, Any]:
    """
    Configura variables de entorno 100% CPU-Only y Zero-Telemetry antes de importar
    IBM Docling o PyTorch, garantizando operación Air-Gapped en `RAG/modelos_ia/`.
    """
    info = analizar_computadora_host()
    hilos_str = str(info["hilos_optimos_docling"])

    # Bloqueo estricto de aceleración GPU para IBM Docling y PyTorch
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "0"

    # Afinidad de hilos CPU para IBM Docling / PyTorch / ONNXRuntime
    os.environ["OMP_NUM_THREADS"] = hilos_str
    os.environ["MKL_NUM_THREADS"] = hilos_str
    os.environ["OPENBLAS_NUM_THREADS"] = hilos_str
    os.environ["VECLIB_MAXIMUM_THREADS"] = hilos_str
    os.environ["NUMEXPR_NUM_THREADS"] = hilos_str
    os.environ["TORCH_NUM_THREADS"] = hilos_str
    os.environ["DOCLING_NUM_THREADS"] = hilos_str

    # Ciberseguridad IBM: Telemetría Cero y Bóveda Local
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_XET_STORAGE"] = "1"
    os.environ["DO_NOT_TRACK"] = "1"
    os.environ["ANONYMIZED_TELEMETRY"] = "False"

    os.environ.setdefault("JULLBRAIN_MODEL_VAULT", str(MODELS_VAULT_DIR))
    os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))
    os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(GRANITE_EMB_DIR))
    if DOCLING_MODELS_DIR.exists() and any(DOCLING_MODELS_DIR.rglob("*.safetensors")):
        os.environ["DOCLING_ARTIFACTS_PATH"] = str(DOCLING_MODELS_DIR)
    else:
        os.environ.pop("DOCLING_ARTIFACTS_PATH", None)
    os.environ.setdefault("TORCH_HOME", str(TORCH_CACHE_DIR))
    os.environ.setdefault("OLLAMA_MODELS", str(OLLAMA_MODELS_DIR))

    try:
        import torch

        torch.set_num_threads(info["hilos_optimos_docling"])
    except Exception:
        pass

    return info


def mostrar_diagnostico_cpu(console: Any = None) -> Dict[str, Any]:
    """Muestra la tabla Rich con el perfilado de procesador (CPU-Only) y bóveda local."""
    from rich import box
    from rich.console import Console
    from rich.table import Table

    if console is None:
        console = Console()

    info = configurar_entorno_cpu_docling()

    tabla = Table(
        title="🖥️ Diagnóstico de Hardware Host & Motor IBM Docling (100% CPU-Only)",
        title_style="bold #29A99F",
        border_style="#2861A8",
        header_style="bold #29A99F",
        box=box.ROUNDED,
    )
    tabla.add_column("Parámetro del Sistema", style="bold #288AA8", width=30)
    tabla.add_column("Valor Detectado / Configuración Aplicada", style="white")

    tabla.add_row("Entorno Activo", f"[bold #28A872]{info['entorno'].upper()}[/] (Modo CPU Soberano)")
    tabla.add_row("Sistema Operativo", f"{info['sistema_operativo']} [{info['arquitectura']}]")
    tabla.add_row("Procesador (CPU)", f"{str(info['procesador'])[:65]}")
    tabla.add_row(
        "Núcleos / Hilos Docling",
        f"{info['nucleos_fisicos']} Físicos / {info['nucleos_logicos']} Lógicos → "
        f"[bold #28A847]{info['hilos_optimos_docling']} hilos asignados (GPU deshabilitada)[/]",
    )
    tabla.add_row(
        "Memoria RAM / Disco Libre",
        f"{info['ram_disponible_gb']} GB libres de {info['ram_total_gb']} GB | Disco: {info['disco_libre_gb']} GB",
    )
    tabla.add_row("Intérprete Python", f"Python {info['python_version']} ({info['python_executable']})")
    tabla.add_row(
        "Bóveda Local Modelos IBM",
        f"{info['boveda_modelos_ia']} ({info['artefactos_modelos_locales']} artefactos locales)",
    )

    console.print(tabla)
    console.print()
    return info
