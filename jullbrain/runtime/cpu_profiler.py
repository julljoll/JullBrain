"""
jullbrain/runtime/cpu_profiler.py — Perfilador Adaptativo de Hardware (Auto GPU / CPU)
======================================================================================
Analiza el hardware host (Local Windows/Linux con detección automática de GPU compatible
o CPU, y Oracle Cloud Always Free ARM64) delegando en `configuracion_hardware.py`.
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


from jullbrain.runtime.configuracion_hardware import (
    aplicar_configuracion_hardware,
    detectar_hardware_completo,
)


def analizar_computadora_host() -> Dict[str, Any]:
    """
    Delega el diagnóstico completo del hardware host (CPU, RAM, disco, GPU pasiva
    y bóveda local `RAG/modelos_ia/`) en `jullbrain/runtime/configuracion_hardware.py`.
    """
    return detectar_hardware_completo()


def configurar_entorno_cpu_docling() -> Dict[str, Any]:
    """
    Delega la autoconfiguración adaptativa de hardware (GPU compatible o CPU) y Zero-Telemetry
    en `jullbrain/runtime/configuracion_hardware.py`.
    """
    return aplicar_configuracion_hardware()


def mostrar_diagnostico_cpu(console: Any = None) -> Dict[str, Any]:
    """Muestra la tabla Rich con el perfilado de hardware (Auto GPU / CPU) y bóveda local."""
    from rich import box
    from rich.console import Console
    from rich.table import Table

    if console is None:
        console = Console()

    info = configurar_entorno_cpu_docling()

    tabla = Table(
        title="🖥️ Diagnóstico de Hardware Host & Motor IBM Docling (Auto GPU / CPU)",
        title_style="bold #29A99F",
        border_style="#2861A8",
        header_style="bold #29A99F",
        box=box.ROUNDED,
    )
    tabla.add_column("Parámetro del Sistema", style="bold #288AA8", width=30)
    tabla.add_column("Valor Detectado / Configuración Aplicada", style="white")

    tabla.add_row(
        "Entorno / Perfil Hardware",
        f"[bold #28A872]{info['entorno'].upper()}[/] | Perfil: [bold white]{str(info.get('perfil_hardware', 'estandar')).upper()}[/] ({info.get('modo_ejecucion', 'CPU')})",
    )
    tabla.add_row("Sistema Operativo", f"{info['sistema_operativo']} [{info['arquitectura']}]")
    tabla.add_row("Procesador (CPU)", f"{str(info['procesador'])[:65]}")
    tabla.add_row(
        "Núcleos / Hilos Docling",
        f"{info['nucleos_fisicos']} Físicos / {info['nucleos_logicos']} Lógicos → "
        f"[bold #28A847]{info['hilos_optimos_docling']} hilos asignados (lote {info.get('batch_pages_optimo', 15)} págs)[/]",
    )
    tabla.add_row("GPU Detectada (Host)", f"{str(info.get('gpu_resumen', 'No detectada'))[:75]}")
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
