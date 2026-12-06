"""
jullbrain/runtime/configuracion_hardware.py — Detección y Autoconfiguración Adaptativa (GPU / CPU)
==================================================================================================
Módulo dedicado e independiente para probar el hardware del dispositivo donde se ejecuta
JullBrain (cualquier PC Windows/Linux/macOS x86_64 o ARM64) y configurar automáticamente
el acelerador óptimo:

  1. Prueba de Acelerador GPU compatible (PyTorch CUDA/ROCm o Apple MPS):
     - Si se detecta una GPU compatible y operativa mediante prueba real de tensor,
       activa aceleración GPU para IBM Docling, EasyOCR y IBM Granite Embeddings.
     - Si no hay GPU compatible (o en Oracle Cloud Always Free ARM64 / `JULLBRAIN_FORCE_CPU=1`),
       cambia automáticamente a ejecución optimizada en procesador (CPU).
  2. Procesador (CPU): modelo, arquitectura, núcleos físicos/lógicos e hilos óptimos.
  3. Memoria RAM y Disco: perfil de rendimiento (`ligero`, `estandar`, `alto_rendimiento`,
     `gpu_acelerado`, `oracle_arm64_free`) y ajuste dinámico de `batch_pages`.

Uso directo desde consola o desde `orquestador_JullBrain.bat`:
    python -m jullbrain.runtime.configuracion_hardware
    python -m jullbrain.runtime.configuracion_hardware --emit-env
    python -m jullbrain.runtime.configuracion_hardware --json
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

from jullbrain.config import (
    BASE_DIR,
    DOCLING_MODELS_DIR,
    EASYOCR_MODELS_DIR,
    GRANITE_EMB_DIR,
    HF_CACHE_DIR,
    MODELS_VAULT_DIR,
    OLLAMA_MODELS_DIR,
    TORCH_CACHE_DIR,
    detect_runtime_env,
    ensure_rag_directories,
)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def detectar_gpus_host() -> List[Dict[str, Any]]:
    """
    Realiza un inventario de los adaptadores gráficos/GPU instalados en el dispositivo host.
    """
    gpus: List[Dict[str, Any]] = []
    so = platform.system()

    if so == "Windows":
        try:
            ps_cmd = (
                "Get-CimInstance Win32_VideoController | "
                "Select-Object Name, AdapterRAM, DriverVersion | ConvertTo-Json -Compress"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=6,
            )
            if res.returncode == 0 and res.stdout.strip():
                data = json.loads(res.stdout.strip())
                if isinstance(data, dict):
                    data = [data]
                for item in data:
                    nombre = str(item.get("Name") or "").strip()
                    if not nombre:
                        continue
                    vram_raw = item.get("AdapterRAM") or 0
                    try:
                        vram_gb = round(int(vram_raw) / (1024 ** 3), 2) if int(vram_raw) > 0 else 0.0
                    except Exception:
                        vram_gb = 0.0
                    gpus.append({
                        "nombre": nombre,
                        "vram_gb": vram_gb,
                        "driver": str(item.get("DriverVersion") or "").strip(),
                    })
        except Exception:
            pass
    elif so == "Linux":
        try:
            drm_dir = Path("/sys/class/drm")
            if drm_dir.exists():
                cards = sorted(p.name for p in drm_dir.iterdir() if p.name.startswith("card") and "-" not in p.name)
                for card in cards:
                    gpus.append({
                        "nombre": f"Linux DRM ({card})",
                        "vram_gb": 0.0,
                        "driver": "",
                    })
        except Exception:
            pass

    return gpus


def detectar_acelerador_compatible(entorno: str = "local") -> Dict[str, Any]:
    """
    Ejecuta una prueba real de compatibilidad de GPU con PyTorch:
      - Si `JULLBRAIN_FORCE_CPU=1` o `entorno == 'oracle_free_tier'`, selecciona CPU.
      - Comprueba CUDA/ROCm (`torch.cuda.is_available()`) con un tensor de prueba real.
      - Comprueba Apple Silicon MPS (`torch.backends.mps.is_available()`).
      - Si ninguna GPU es compatible o utilizable, retorna fallback seguro a CPU.
    """
    force_cpu = str(os.environ.get("JULLBRAIN_FORCE_CPU", "")).strip().lower() in ("1", "true", "yes")
    if force_cpu or entorno == "oracle_free_tier":
        return {
            "device": "cpu",
            "gpu_compatible": False,
            "backend": "cpu",
            "gpu_activa_nombre": "",
            "gpu_vram_gb": 0.0,
            "motivo": "CPU seleccionado (entorno Oracle Free ARM64 o JULLBRAIN_FORCE_CPU=1)",
        }

    try:
        import torch

        if torch.cuda.is_available() and torch.cuda.device_count() > 0:
            try:
                _probe = torch.zeros(1, device="cuda")
                del _probe
                props = torch.cuda.get_device_properties(0)
                vram_gb = round(props.total_memory / (1024 ** 3), 2)
                gpu_name = torch.cuda.get_device_name(0)
                return {
                    "device": "cuda",
                    "gpu_compatible": True,
                    "backend": "cuda",
                    "gpu_activa_nombre": gpu_name,
                    "gpu_vram_gb": vram_gb,
                    "motivo": f"GPU compatible verificada ({gpu_name}, {vram_gb} GB VRAM)",
                }
            except Exception as exc:
                return {
                    "device": "cpu",
                    "gpu_compatible": False,
                    "backend": "cpu",
                    "gpu_activa_nombre": "",
                    "gpu_vram_gb": 0.0,
                    "motivo": f"GPU CUDA detectada pero incompatible ({exc}); usando CPU",
                }

        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            try:
                _probe = torch.zeros(1, device="mps")
                del _probe
                return {
                    "device": "mps",
                    "gpu_compatible": True,
                    "backend": "mps",
                    "gpu_activa_nombre": "Apple Silicon MPS",
                    "gpu_vram_gb": 0.0,
                    "motivo": "GPU Apple Silicon MPS verificada",
                }
            except Exception:
                pass
    except Exception:
        pass

    return {
        "device": "cpu",
        "gpu_compatible": False,
        "backend": "cpu",
        "gpu_activa_nombre": "",
        "gpu_vram_gb": 0.0,
        "motivo": "Sin GPU compatible para PyTorch; usando procesador (CPU)",
    }


def detectar_nombre_cpu() -> str:
    """Obtiene el nombre legible del procesador en Windows/Linux."""
    so = platform.system()
    if so == "Windows":
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except Exception:
            pass
    return platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER", "CPU Genérica")


def detectar_hardware_completo() -> Dict[str, Any]:
    """
    Inspecciona GPU compatible, CPU, RAM, disco, arquitectura y bóveda local
    para auto-configurar JullBrain de manera óptima en cualquier dispositivo.
    """
    ensure_rag_directories()

    so = platform.system()
    arquitectura = platform.machine() or os.environ.get("PROCESSOR_ARCHITECTURE", "x86_64")
    procesador = detectar_nombre_cpu()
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
    acelerador = detectar_acelerador_compatible(entorno=entorno)
    gpu_compatible = bool(acelerador["gpu_compatible"])
    dispositivo_ia = str(acelerador["device"])

    # Auto-ajuste de hilos CPU y tamaño de lote según hardware detectado
    if entorno == "oracle_free_tier":
        hilos_docling = max(2, min(nucleos_logicos, 4))
        workers_lotes = 1
        perfil_hardware = "oracle_arm64_free"
        batch_pages_optimo = 10
    elif gpu_compatible:
        hilos_docling = max(2, min(nucleos_logicos - 1, 8)) if nucleos_logicos > 2 else nucleos_logicos
        workers_lotes = max(1, min(2, nucleos_fisicos // 2 if nucleos_fisicos >= 2 else 1))
        perfil_hardware = "gpu_acelerado"
        batch_pages_optimo = 20 if acelerador.get("gpu_vram_gb", 0) >= 6.0 else 15
    else:
        if nucleos_logicos <= 2:
            hilos_docling = nucleos_logicos
        else:
            hilos_docling = max(2, min(nucleos_logicos - 1, 8))
        workers_lotes = max(1, min(2, nucleos_fisicos // 2 if nucleos_fisicos >= 2 else 1))

        if ram_total_gb < 8.5:
            perfil_hardware = "ligero"
            batch_pages_optimo = 5
            hilos_docling = min(hilos_docling, 4)
        elif ram_total_gb < 16.5:
            perfil_hardware = "estandar"
            batch_pages_optimo = 10
        else:
            perfil_hardware = "alto_rendimiento"
            batch_pages_optimo = 15

    gpus_detectadas = detectar_gpus_host()
    if gpu_compatible:
        vram_txt = f" ({acelerador['gpu_vram_gb']} GB VRAM)" if acelerador.get("gpu_vram_gb") else ""
        gpu_estado = f"{acelerador['gpu_activa_nombre']}{vram_txt} [GPU ACTIVA: {dispositivo_ia.upper()}]"
        modo_ejecucion = f"GPU ({dispositivo_ia.upper()})"
    elif gpus_detectadas:
        gpu_resumen = ", ".join(
            f"{g['nombre']} ({g['vram_gb']} GB)" if g.get("vram_gb") else g["nombre"]
            for g in gpus_detectadas
        )
        gpu_estado = f"{gpu_resumen} [No compatible con PyTorch -> CPU]"
        modo_ejecucion = "CPU (Fallback automático)"
    else:
        gpu_estado = "No detectada [Ejecución en CPU]"
        modo_ejecucion = "CPU (Nativo)"

    archivos_modelos = (
        list(MODELS_VAULT_DIR.rglob("*.safetensors"))
        + list(MODELS_VAULT_DIR.rglob("*.onnx"))
        + list(MODELS_VAULT_DIR.rglob("*.gguf"))
        + list(MODELS_VAULT_DIR.rglob("*.bin"))
        + list(MODELS_VAULT_DIR.rglob("*.pth"))
    )

    return {
        "entorno": entorno,
        "perfil_hardware": perfil_hardware,
        "modo_ejecucion": modo_ejecucion,
        "sistema_operativo": f"{so} {platform.release()} ({platform.version()})",
        "arquitectura": arquitectura,
        "procesador": procesador,
        "nucleos_fisicos": nucleos_fisicos,
        "nucleos_logicos": nucleos_logicos,
        "hilos_optimos_docling": hilos_docling,
        "cpu_hilos_docling": hilos_docling,
        "batch_pages_optimo": batch_pages_optimo,
        "docling_device": dispositivo_ia,
        "embedding_device": dispositivo_ia,
        "ocr_use_gpu": gpu_compatible,
        "gpu_compatible": gpu_compatible,
        "gpu_disabled": not gpu_compatible,
        "gpu_activa_nombre": acelerador["gpu_activa_nombre"],
        "gpu_vram_gb": acelerador["gpu_vram_gb"],
        "gpus_detectadas": gpus_detectadas,
        "gpu_resumen": gpu_estado,
        "workers_optimos": workers_lotes,
        "ram_total_gb": ram_total_gb,
        "ram_disponible_gb": ram_disponible_gb,
        "disco_libre_gb": disco_libre_gb,
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "boveda_modelos_ia": str(MODELS_VAULT_DIR),
        "artefactos_modelos_locales": len(archivos_modelos),
    }


def aplicar_configuracion_hardware() -> Dict[str, Any]:
    """
    Aplica las variables de entorno óptimas para el hardware detectado:
    - Activa GPU automáticamente si existe una GPU compatible verificada.
    - De lo contrario configura ejecución optimizada en CPU.
    - Mantiene telemetría cero y bóveda local en `RAG/modelos_ia/`.
    """
    info = detectar_hardware_completo()
    hilos_str = str(info["hilos_optimos_docling"])

    # 1. Acelerador auto-detectado (GPU compatible si existe; fallback CPU si no)
    os.environ["JULLBRAIN_DEVICE"] = str(info["docling_device"])
    os.environ["JULLBRAIN_USE_GPU"] = "1" if info["gpu_compatible"] else "0"
    if not info["gpu_compatible"]:
        os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "0"

    # 2. Afinidad de hilos CPU y perfil auto-ajustado al dispositivo actual
    os.environ["OMP_NUM_THREADS"] = hilos_str
    os.environ["MKL_NUM_THREADS"] = hilos_str
    os.environ["OPENBLAS_NUM_THREADS"] = hilos_str
    os.environ["VECLIB_MAXIMUM_THREADS"] = hilos_str
    os.environ["NUMEXPR_NUM_THREADS"] = hilos_str
    os.environ["TORCH_NUM_THREADS"] = hilos_str
    os.environ["DOCLING_NUM_THREADS"] = hilos_str
    os.environ["JULLBRAIN_HW_PROFILE"] = str(info["perfil_hardware"])
    os.environ["JULLBRAIN_BATCH_PAGES"] = str(info["batch_pages_optimo"])

    # 3. Telemetría cero y bóveda local de modelos IBM
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_XET_STORAGE"] = "1"
    os.environ["DO_NOT_TRACK"] = "1"
    os.environ["ANONYMIZED_TELEMETRY"] = "False"

    os.environ.setdefault("JULLBRAIN_MODEL_VAULT", str(MODELS_VAULT_DIR))
    os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))
    os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(GRANITE_EMB_DIR))
    os.environ.setdefault("EASYOCR_MODULE_PATH", str(EASYOCR_MODELS_DIR))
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="JullBrain - Detección y Autoconfiguración Adaptativa de Hardware (GPU compatible / CPU)"
    )
    parser.add_argument("--json", action="store_true", help="Imprime el perfil de hardware en formato JSON.")
    parser.add_argument(
        "--emit-env",
        action="store_true",
        help="Emite pares CLAVE=VALOR para ser aplicados directamente por orquestador_JullBrain.bat.",
    )
    args = parser.parse_args()

    info = aplicar_configuracion_hardware()

    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return

    if args.emit_env:
        env_pairs = {
            "JULLBRAIN_DEVICE": str(info["docling_device"]),
            "JULLBRAIN_USE_GPU": "1" if info["gpu_compatible"] else "0",
            "JULLBRAIN_HW_MODE": str(info["modo_ejecucion"]),
            "DOCLING_THREADS": str(info["hilos_optimos_docling"]),
            "OMP_NUM_THREADS": str(info["hilos_optimos_docling"]),
            "MKL_NUM_THREADS": str(info["hilos_optimos_docling"]),
            "OPENBLAS_NUM_THREADS": str(info["hilos_optimos_docling"]),
            "TORCH_NUM_THREADS": str(info["hilos_optimos_docling"]),
            "DOCLING_NUM_THREADS": str(info["hilos_optimos_docling"]),
            "JULLBRAIN_HW_PROFILE": str(info["perfil_hardware"]),
            "JULLBRAIN_BATCH_PAGES": str(info["batch_pages_optimo"]),
            "JULLBRAIN_HW_CPU": str(info["procesador"])[:80],
            "JULLBRAIN_HW_RAM": f"{info['ram_disponible_gb']} GB libres / {info['ram_total_gb']} GB total",
            "JULLBRAIN_HW_GPU": str(info["gpu_resumen"])[:90],
        }
        for key, val in env_pairs.items():
            safe_val = val.replace("&", " ").replace("|", "/").replace("<", "").replace(">", "")
            print(f"{key}={safe_val}")
        return

    print(f"  Perfil Hardware : {info['perfil_hardware'].upper()} ({info['entorno'].upper()})")
    print(f"  Modo Aceleración: {info['modo_ejecucion']} (Docling={info['docling_device']}, Embeddings={info['embedding_device']}, OCR_GPU={info['ocr_use_gpu']})")
    print(f"  Procesador (CPU): {info['procesador']}")
    print(f"  Núcleos / Hilos : {info['nucleos_fisicos']} físicos / {info['nucleos_logicos']} lógicos -> {info['hilos_optimos_docling']} hilos asignados")
    print(f"  Memoria RAM     : {info['ram_disponible_gb']} GB libres de {info['ram_total_gb']} GB (lote óptimo: {info['batch_pages_optimo']} págs)")
    print(f"  GPU Host        : {info['gpu_resumen']}")


if __name__ == "__main__":
    main()
