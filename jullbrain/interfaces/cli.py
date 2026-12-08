"""
jullbrain/interfaces/cli.py — Orquestador Terminal TUI (Rich) 100% IBM (Auto GPU / CPU)
=======================================================================================
Centro de Control Forense para JullBrain & UMIF:
- Perfilado automático de hardware (GPU compatible si existe; fallback automático a CPU).
- Conversión segura con IBM Docling (Auto GPU/CPU) + IBM DPK + Validación Cruzada PyMuPDF.
- Embeddings con IBM Granite Embedding 311M Multilingual R2 (768d).
- Lanzamiento del Workspace Web IBM OpenRAG (`/ui` en puerto 8080).
- Visor en vivo de la cadena criptográfica `HMAC-SHA256` (`logs/audit_forensic.jsonl`).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn, TimeRemainingColumn
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from jullbrain.config import (
    BASE_DIR,
    CACHE_DIR,
    CHUNKS_DIR,
    DATOS_BRUTOS_DIR,
    DICTAMENES_DIR,
    INFORMACION_RAG_DIR,
    MANIFEST_PATH,
    detect_runtime_env,
    ensure_rag_directories,
    get_server_port,
    load_pipeline_config,
)
from jullbrain.granite.openrag_adapter import default_openrag_adapter
from jullbrain.retrieval.notebook_manager import default_notebook_manager
from jullbrain.runtime import cleanup, cpu_profiler
from jullbrain.security.audit_logger import (
    compute_file_sha256,
    default_audit_logger,
    validate_document_magic_bytes,
    validate_pdf_magic_bytes,
)
from jullbrain.transforms.docling_converter import (
    CONVERSION_CANCELLED_EXIT_CODE,
    IMAGE_EXTENSIONS,
    RESUME_JOURNAL_PATH,
    _atomic_write_json,
    check_md_completeness,
    detect_pdf_needs_ocr,
    get_pdf_page_count,
    inspect_partial_conversion_progress,
    load_resume_journal,
    resolve_file_cache_dir,
)
from jullbrain.transforms.legal_chunker import LegalArticleChunker
from jullbrain.transforms.metadata_extractor import extract_metadata, load_manifest, save_manifest
from jullbrain.version import __version__

THEME_BG = "#081118"
THEME_TEAL = "#29A99F"
THEME_EMERALD = "#28A872"
THEME_CERULEAN = "#288AA8"
THEME_GREEN = "#28A847"
THEME_COBALT = "#2861A8"


class JullBrainOrquestador:
    """Orquestador terminal principal para JullBrain & UMIF."""

    def __init__(self) -> None:
        ensure_rag_directories()
        self.console = Console(style=f"on {THEME_BG}", force_terminal=True, force_interactive=True)
        self.config = load_pipeline_config()
        self.entorno = detect_runtime_env()
        self.host_info: Dict[str, Any] = {}
        self._last_conversion_cancelled: bool = False
        self._scan_cache_path: Path = CACHE_DIR / "scan_index_cache.json"
        self._scan_cache: Dict[str, Dict[str, Any]] = {}

    def inicializar_hardware_y_modelos(self) -> None:
        """Analiza procesador CPU para Docling y verifica la bóveda local `RAG/modelos_ia/`."""
        try:
            self.host_info = cpu_profiler.mostrar_diagnostico_cpu(self.console)
            vault_info = default_audit_logger.seal_and_verify_model_vault()
            status_vault = vault_info.get("status", "UNKNOWN")
            color = f"bold {THEME_GREEN}" if vault_info.get("valid", False) else "bold red"
            self.console.print(
                f"  [{color}]🔒 Bóveda Criptográfica IBM (RAG/modelos_ia): {status_vault} "
                f"({vault_info.get('total_artifacts', 0)} artefactos verificados con SHA-256)[/]\n"
            )
        except Exception as exc:
            self.console.print(f"[yellow][!] Aviso en diagnóstico inicial: {exc}. Usando CPU por defecto.[/]")

    def mostrar_banner(self) -> None:
        """Muestra el banner canónico de JullBrain & UMIF."""
        banner_ascii = r"""  =========================================================================================
    _____       _ _   ____            _                                                    
   |     |_   _| | | | __ ) _ __ __ _(_)_ __                                               
   | | | | | | | | | |  _ \| .__/ _` | | ._ \                                              
   | |_| | |_| | | | | |_) | | | (_| | | | | |                                             
    \___/ \__,_|_|_| |____/|_|  \__,_|_|_| |_|                                             
  ========================================================================================="""
        self.console.print(f"[bold {THEME_TEAL}]{banner_ascii}[/]")
        self.console.print(
            f"\n[bold {THEME_CERULEAN}]   JullBrain & UMIF Legal-RAG — Versión v{__version__} "
            f"[{THEME_TEAL}](Entorno: {self.entorno.upper()} | 100% IBM Auto GPU/CPU)[/][/]"
        )
        self.console.print(
            f"""
[{THEME_EMERALD}]   Laboratorio Móvil de IA Local e Informática Forense (Descongestión Judicial)
   Desarrollado por: [{THEME_TEAL}]Jull Ortiz — Abogado & Diseñador UX/UI LegalTech & Forense Digital[/]

   [{THEME_TEAL}]Stack IBM[/]    : IBM Docling (Auto GPU/CPU) + IBM DPK + Granite 3.3 + Granite Embedding R2 + Guardian 6D
   [{THEME_TEAL}]Workspace[/]    : IBM OpenRAG Cuadernos (Estilo AnythingLLM) -> http://127.0.0.1:8080/ui
   [{THEME_TEAL}]Despliegue[/]   : Local (Auto GPU/CPU) | Oracle Cloud Always Free Tier (VM.Standard.A1.Flex ARM64)
   [{THEME_TEAL}]Licencia[/]     : Apache 2.0 — Web Oficial: http://www.sha256.us/[/]
[bold {THEME_TEAL}]  =========================================================================================[/]\n"""
        )

    def mostrar_menu(self) -> str:
        """Muestra el menú de operaciones y solicita opción al usuario."""
        iniciados = self.obtener_archivos_iniciados()
        badge_reanudar = (
            f" [bold #FECF06]({len(iniciados)} archivo(s) listos para retomar)[/]"
            if iniciados
            else ""
        )
        self.console.print(f"[bold {THEME_TEAL}]  SELECCIONE UNA OPCIÓN DEL CENTRO DE OPERACIONES JULLBRAIN:[/]\n")
        self.console.print(f"    [bold {THEME_EMERALD}][1][/] [white]Ver Estado del Núcleo ./RAG/ (Convertidos OK vs En Pausa vs Corruptos)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][2][/] [white]Convertir UN Archivo Específico (Elegir: Auto / PDF Texto / OCR Imágenes)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][3][/] [white]Convertir SOLO PDFs de Texto / Word Pendientes (Sin OCR — Máxima Velocidad)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][4][/] [white]Convertir SOLO Imágenes y PDFs Escaneados (Forzar OCR Completo)[/]")
        self.console.print(f"    [bold #00FF41][5][/] [bold white]🚀 Transformación PDF + Auto-OCR al Detectar Imágenes (Sin Pérdida de Datos)[/]")
        self.console.print(f"    [bold red][6][/] [white]Marcar y Restablecer Archivos Corruptos / con Errores como No Convertidos[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][7][/] [white]Verificación QA de Integridad Cruzada (PDF vs Markdown)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][8][/] [white]Verificar / Generar Embeddings IBM Granite Multilingual R2 (768d)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][9][/] [white]Solo Post-Procesado Legal (IBM DPK + Legalizer + Frontmatter OKF)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][10][/] [white]Ejecutar Suite Exhaustiva de QA Testing & Ciberseguridad Offline[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][11][/] [white]Sellar Bóveda Local de Modelos IBM (RAG/modelos_ia) y Limpiar Caché[/]")
        self.console.print(f"    [bold {THEME_CERULEAN}][12][/] [white]Ver Registro Forense Criptográfico (logs/audit_forensic.jsonl)[/]")
        self.console.print(f"    [bold {THEME_TEAL}][13][/] [{THEME_TEAL}]Iniciar Interfaz Web OpenRAG Workspace (Cuadernos estilo AnythingLLM :8080/ui)[/]")
        self.console.print(f"    [bold #00FF41][14][/] [bold white]⚖️ Analizar Expediente Judicial Escaneado (OCR Activo + Sello SHA-256 + Dictamen)[/]")
        self.console.print(f"    [bold #FECF06][15][/] [bold white]⏯️ Reanudar Archivos Iniciados / en Pausa (Continuar justo donde quedó){badge_reanudar}[/]")
        self.console.print(f"    [bold {THEME_COBALT}][0][/] [dim white]Salir[/]\n")
        self.console.print(f"[bold {THEME_TEAL}]  =========================================================================================[/]")

        default_opt = "15" if iniciados else "5"
        raw_choice = Prompt.ask(
            f"  [bold {THEME_TEAL}]Ingrese el número de la opción deseada [0-15][/]",
            choices=[str(i) for i in range(16)] + ["r", "R"],
            default=default_opt,
        )
        return "15" if raw_choice.lower() == "r" else raw_choice

    def escanear_archivos(self) -> List[Dict[str, Any]]:
        """Escanea recursivamente `RAG/datos_brutos/` y comprueba su estado en `RAG/Informacion_docling_rag/`."""
        extensions = (
            "*.pdf", "*.PDF", "*.png", "*.PNG", "*.jpg", "*.JPG",
            "*.jpeg", "*.JPEG", "*.tiff", "*.TIFF", "*.tif", "*.TIF",
            "*.bmp", "*.BMP", "*.webp", "*.WEBP",
            "*.docx", "*.DOCX", "*.doc", "*.DOC",
        )
        encontrados: List[Path] = []
        for ext in extensions:
            for f in DATOS_BRUTOS_DIR.rglob(ext):
                if f.name.startswith(("_repaired_", "_temp_", "~")):
                    continue
                encontrados.append(f)

        encontrados = sorted(set(encontrados), key=lambda x: str(x).lower())
        if not self._scan_cache and self._scan_cache_path.exists():
            try:
                loaded = json.loads(self._scan_cache_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._scan_cache = loaded
            except Exception:
                self._scan_cache = {}

        cache_dirty = False
        resultados: List[Dict[str, Any]] = []
        for idx, file_path in enumerate(encontrados, start=1):
            try:
                rel_path = file_path.relative_to(DATOS_BRUTOS_DIR)
            except ValueError:
                rel_path = Path(file_path.name)
            categoria = rel_path.parent.name if rel_path.parent.name else "Raíz"
            md_path = INFORMACION_RAG_DIR / rel_path.with_suffix(".md")
            tipo = "PDF" if file_path.suffix.lower() == ".pdf" else ("Word" if file_path.suffix.lower() in (".doc", ".docx") else "Imagen")

            src_st = file_path.stat()
            md_st = md_path.stat() if md_path.exists() else None
            sig = f"{src_st.st_mtime_ns}:{src_st.st_size}:{md_st.st_mtime_ns if md_st else 0}:{md_st.st_size if md_st else 0}"
            cache_key = str(rel_path).replace("\\", "/")
            cached_entry = self._scan_cache.get(cache_key)

            if cached_entry and cached_entry.get("sig") == sig:
                paginas = cached_entry["paginas"]
                comp = cached_entry["comp"]
            else:
                paginas = get_pdf_page_count(file_path)
                comp = check_md_completeness(file_path, md_path, total_pages=paginas if isinstance(paginas, int) else None)
                self._scan_cache[cache_key] = {"sig": sig, "paginas": paginas, "comp": comp}
                cache_dirty = True

            es_convertido = bool(comp.get("complete", False))
            es_incompleto = bool(comp.get("exists", False) and not comp.get("complete", False))
            parcial = (
                inspect_partial_conversion_progress(
                    file_path,
                    total_pages=paginas if isinstance(paginas, int) else None,
                    input_root=DATOS_BRUTOS_DIR,
                )
                if not es_convertido
                else {"has_progress": False, "completed_pages": 0, "total_pages": paginas, "next_page": 1, "percent": 0.0}
            )

            resultados.append({
                "indice": idx,
                "file_path": file_path,
                "rel_path": rel_path,
                "categoria": categoria,
                "nombre": file_path.name,
                "tipo": tipo,
                "paginas": paginas,
                "md_path": md_path,
                "convertido": es_convertido,
                "incompleto": es_incompleto,
                "en_pausa": bool(parcial.get("has_progress", False)),
                "progreso_parcial": parcial,
                "estado_detalle": comp.get("reason", ""),
            })

        if cache_dirty:
            try:
                self._scan_cache_path.parent.mkdir(parents=True, exist_ok=True)
                self._scan_cache_path.write_text(json.dumps(self._scan_cache, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass
        return resultados

    def mostrar_tabla_estados(self) -> List[Dict[str, Any]]:
        """Muestra la tabla de documentos en `./RAG/` y su estado de conversión."""
        archivos = self.escanear_archivos()
        if not archivos:
            self.console.print(f"[bold yellow][!] No se encontraron documentos en: {DATOS_BRUTOS_DIR}[/]")
            return []

        tabla = Table(
            title="📂 Núcleo ./RAG/ — Estado de Documentos Jurídicos (datos_brutos → Informacion_docling_rag)",
            title_style=f"bold {THEME_TEAL}",
            border_style=THEME_COBALT,
            box=box.ROUNDED,
            header_style=f"bold {THEME_TEAL}",
        )
        tabla.add_column("#", justify="center", style=THEME_CERULEAN, width=4)
        tabla.add_column("Categoría", style="bold white", width=18)
        tabla.add_column("Documento Fuente", style="white")
        tabla.add_column("Tipo", justify="center", style=THEME_EMERALD, width=8)
        tabla.add_column("Págs", justify="center", style="dim white", width=6)
        tabla.add_column("Estado de Conversión", justify="center", width=32)

        total_convertidos = 0
        corruptos: List[Dict[str, Any]] = []
        en_pausa_list: List[Dict[str, Any]] = []
        for item in archivos:
            if item["convertido"]:
                total_convertidos += 1
                estado_str = f"[bold {THEME_GREEN}]🟢 Convertido [OK][/]"
            elif item.get("en_pausa"):
                en_pausa_list.append(item)
                pp = item["progreso_parcial"]
                estado_str = (
                    f"[bold #FECF06]🟠 En Pausa [{pp['completed_pages']}/{pp['total_pages']}p · {pp['percent']:.0f}%][/]"
                )
            elif item.get("incompleto"):
                corruptos.append(item)
                estado_str = "[bold red]🔴 No convertido [Corrupto][/]"
            else:
                estado_str = "[bold yellow]🟡 No convertido [Pendiente][/]"
            tabla.add_row(
                str(item["indice"]),
                item["categoria"],
                item["nombre"][:55] + ("..." if len(item["nombre"]) > 55 else ""),
                item["tipo"],
                str(item["paginas"]),
                estado_str,
            )

        self.console.print(tabla)
        pendientes = len(archivos) - total_convertidos
        resumen = Text()
        resumen.append("\n  Resumen del Núcleo RAG: ", style="bold")
        resumen.append(f"{len(archivos)} documentos totales  |  ", style="white")
        resumen.append(f"{total_convertidos} convertidos OK  |  ", style=f"bold {THEME_EMERALD}")
        if en_pausa_list:
            resumen.append(f"{len(en_pausa_list)} iniciados/en pausa  |  ", style="bold #FECF06")
        if corruptos:
            resumen.append(f"{len(corruptos)} corruptos/error (No convertidos)  |  ", style="bold red")
        resumen.append(f"{pendientes} pendientes totales\n", style="bold yellow" if pendientes > 0 else f"bold {THEME_GREEN}")
        self.console.print(resumen)
        if en_pausa_list:
            self.console.print("[bold #FECF06]  [⏯️] Archivos iniciados con progreso guardado en disco (listos para reanudar):[/]")
            for p_item in en_pausa_list:
                pp = p_item["progreso_parcial"]
                modo_p = str(pp.get("modo_sugerido", "auto")).upper()
                self.console.print(
                    f"      - #{p_item['indice']} {p_item['rel_path']} -> "
                    f"[bold cyan]{pp['completed_pages']}/{pp['total_pages']} págs ({pp['percent']}%)[/] "
                    f"• retomará en [bold white]pág. {pp['next_page']}[/] [dim](Modo {modo_p})[/]"
                )
            self.console.print("[dim]      Usa Opción [15] (o `orquestador_JullBrain.bat --reanudar`) para continuar justo donde quedó.[/]\n")
        if corruptos:
            self.console.print("[bold red]  [!] Archivos marcados como NO CONVERTIDOS por error/corrupción:[/]")
            for c in corruptos:
                self.console.print(f"      - #{c['indice']} {c['rel_path']} -> [dim]{c['estado_detalle']}[/]")
            self.console.print("[dim]      Usa opción [3] (Texto), [4] (OCR), [5] (Todos) o [6] (Purgar corruptos) para reconvertir.[/]\n")
        return archivos

    @staticmethod
    def _clasificar_modo_archivo(archivo: Path) -> str:
        """Determina si el archivo requiere OCR ('ocr') o puede procesarse rápido como texto ('texto')."""
        suf = archivo.suffix.lower()
        if suf in IMAGE_EXTENSIONS:
            return "ocr"
        if suf == ".pdf":
            return "ocr" if detect_pdf_needs_ocr(archivo) else "texto"
        return "texto"

    def convertir_archivo(self, archivo: Path, modo: str = "auto") -> bool:
        """
        Convierte un solo archivo verificando SHA-256 pre/post conversión y soporte de pausa/cancelación.
        `modo`: 'auto' (detección inteligente), 'texto' (--no-ocr rápido), 'ocr' (--force-ocr).
        """
        self._last_conversion_cancelled = False
        if not archivo.exists():
            self.console.print(f"[bold red][ERROR] El archivo no existe: {archivo}[/]")
            return False

        dev_activo = str(self.host_info.get("docling_device", "cpu")).upper()
        etiqueta_modo = {
            "texto": f"PDF Texto / Sin OCR (Rápido {dev_activo})",
            "ocr": f"OCR Completo Imágenes / Escaneados ({dev_activo})",
            "auto": f"Transformación PDF + Auto-OCR en Imágenes ({dev_activo})",
        }.get(modo, f"Transformación PDF + Auto-OCR ({dev_activo})")

        self.console.print(f"\n[bold {THEME_TEAL}]─── Conversión Forense IBM Docling [{etiqueta_modo}]: {archivo.name} ───[/]")
        sha_antes = compute_file_sha256(archivo)
        inicio = datetime.now()
        cmd = [sys.executable, str(BASE_DIR / "convert_normativas.py"), "--single-file", str(archivo)]
        if modo == "texto":
            cmd.append("--no-ocr")
        elif modo == "ocr":
            cmd.append("--force-ocr")

        try:
            resultado = subprocess.run(cmd, cwd=str(BASE_DIR))
            returncode = resultado.returncode
        except KeyboardInterrupt:
            returncode = CONVERSION_CANCELLED_EXIT_CODE
        duracion = (datetime.now() - inicio).total_seconds()
        sha_despues = compute_file_sha256(archivo)
        integridad_ok = sha_antes == sha_despues
        cancelado = returncode == CONVERSION_CANCELLED_EXIT_CODE
        self._last_conversion_cancelled = cancelado

        default_audit_logger.log_event(
            event_type="DOCLING_CONVERSION",
            user_id="orquestador_local",
            document_sha256=sha_antes,
            action_details={
                "entorno": self.entorno,
                "docling_device": str(self.host_info.get("docling_device", "cpu")),
                "modo_conversion": modo,
                "archivo": archivo.name,
                "sha256_pdf_antes": sha_antes,
                "sha256_pdf_despues": sha_despues,
                "integridad_pdf": "OK" if integridad_ok else "ALERTA_MODIFICACION",
                "exito_conversion": returncode == 0,
                "cancelado_usuario": cancelado,
                "duracion_seg": round(duracion, 2),
            },
        )

        if not integridad_ok:
            self.console.print("[bold red]  [ALERTA FORENSE CRÍTICA] El archivo fuente fue alterado.[/]")
            return False
        if cancelado:
            parcial_now = inspect_partial_conversion_progress(archivo, input_root=DATOS_BRUTOS_DIR)
            extra_pg = (
                f" ({parcial_now['completed_pages']}/{parcial_now['total_pages']} págs aseguradas; "
                f"continuará en pág. {parcial_now['next_page']})"
                if parcial_now.get("has_progress")
                else ""
            )
            self.console.print(
                f"  [bold yellow]⏸ Conversión guardada en pausa tras {duracion:.1f}s{extra_pg}. "
                "Al volver a la computadora usa Opción [15] o `--reanudar` para continuar justo donde quedó.[/]\n"
            )
            return False
        if returncode == 0:
            self.console.print(f"  [bold {THEME_EMERALD}]✅ Conversión completada en {duracion:.2f}s (Espejo Documental OK).[/]\n")
            return True
        self.console.print(f"  [bold red]❌ Error en conversión (código {returncode}). Archivo permanece marcado como NO CONVERTIDO.[/]\n")
        return False

    def _seleccionar_y_convertir(self) -> None:
        archivos = self.mostrar_tabla_estados()
        if not archivos:
            return
        val_prompt = Prompt.ask("Ingrese el # de índice del archivo a convertir (o 'c' para cancelar)")
        if val_prompt.lower() == "c":
            return
        try:
            idx = int(val_prompt)
            seleccionado = next((a for a in archivos if a["indice"] == idx), None)
            if not seleccionado:
                self.console.print(f"[bold red]Índice fuera de rango: {idx}[/]")
                return
            self.console.print(
                f"  Modo de conversión: [bold cyan][1][/] Automático  |  "
                f"[bold green][2][/] Solo PDF Texto (Sin OCR, rápido)  |  "
                f"[bold yellow][3][/] Forzar OCR (Imágenes / Escaneados)"
            )
            modo_sel = Prompt.ask("  Seleccione modo", choices=["1", "2", "3"], default="1")
            modo = {"1": "auto", "2": "texto", "3": "ocr"}[modo_sel]
            self.convertir_archivo(seleccionado["file_path"], modo=modo)
        except ValueError:
            self.console.print("[bold red]Entrada no válida.[/]")

    @staticmethod
    def _format_duration(seconds: float) -> str:
        secs = max(0, int(round(seconds)))
        mins, rem = divmod(secs, 60)
        hrs, mins = divmod(mins, 60)
        if hrs > 0:
            return f"{hrs:02d}:{mins:02d}:{rem:02d}"
        return f"{mins:02d}:{rem:02d}"

    def _convertir_todos_pendientes(self, modo: str = "auto", auto_confirm: bool = False) -> None:
        """
        Convierte documentos pendientes/corruptos filtrados por estrategia de recursos:
          - 'texto': solo PDFs de texto digital y Word (sin OCR, máxima velocidad CPU).
          - 'ocr': solo imágenes y PDFs escaneados / con OCR heredado corrupto (con OCR CPU).
          - 'auto': todos los pendientes/corruptos usando detección automática inteligente.
        """
        pendientes_all = [a for a in self.escanear_archivos() if not a["convertido"]]
        if not pendientes_all:
            self.console.print(f"[bold {THEME_GREEN}]✅ No hay archivos pendientes ni corruptos.[/]\n")
            return

        if modo in ("texto", "ocr"):
            self.console.print(f"  [dim]Clasificando {len(pendientes_all)} archivos pendientes/corruptos para modo '{modo.upper()}'...[/]")
            pendientes = [a for a in pendientes_all if self._clasificar_modo_archivo(a["file_path"]) == modo]
        else:
            pendientes = pendientes_all

        if not pendientes:
            self.console.print(
                f"[bold {THEME_GREEN}]✅ No hay archivos pendientes para el modo '{modo.upper()}' "
                f"(hay {len(pendientes_all)} pendientes en el otro modo).[/]\n"
            )
            return

        # Priorizar siempre primero cualquier archivo que ya tenga progreso parcial guardado en disco
        pendientes.sort(key=lambda a: (0 if a.get("en_pausa") else 1, a["indice"]))

        etiqueta = {
            "texto": "SOLO PDF Texto / Word (Sin OCR — Máxima Velocidad)",
            "ocr": "SOLO Imágenes y PDFs Escaneados (Forzar OCR Completo)",
            "auto": "Transformación PDF Directa + Auto-OCR en Imágenes (Sin Pérdida de Datos)",
        }.get(modo, modo)

        iniciados_en_cola = sum(1 for a in pendientes if a.get("en_pausa"))
        corruptos_en_cola = sum(1 for a in pendientes if a.get("incompleto"))
        detalles_extra: List[str] = []
        if iniciados_en_cola:
            detalles_extra.append(f"{iniciados_en_cola} iniciados que retomarán donde quedaron")
        if corruptos_en_cola:
            detalles_extra.append(f"{corruptos_en_cola} corruptos marcados para reconversión")
        extra_corr = f" ({', '.join(detalles_extra)})" if detalles_extra else ""
        if not auto_confirm:
            if not Confirm.ask(
                f"Modo [bold {THEME_CERULEAN}]{etiqueta}[/]: se procesarán [bold {THEME_TEAL}]{len(pendientes)}[/] archivos{extra_corr}. ¿Continuar?"
            ):
                return

        self._guardar_cola_sesion([str(a["rel_path"]).replace("\\", "/") for a in pendientes], modo=modo)

        total = len(pendientes)
        exitos = fallos = 0
        inicio_lote = datetime.now()
        cancelado_lote = False

        self.console.print(
            f"\n  [bold {THEME_CERULEAN}]Controles durante la conversión: "
            f"[bold cyan][P][/] Pausar  |  [bold green][R][/] Reanudar  |  "
            f"[bold yellow][G][/] Guardar pausa y salir (continuar al volver a la PC)  |  [bold red][C][/] Cancelar[/]\n"
        )

        for idx, item in enumerate(pendientes, start=1):
            procesados = idx - 1
            transcurrido = (datetime.now() - inicio_lote).total_seconds()
            if procesados > 0:
                eta_str = self._format_duration((transcurrido / procesados) * (total - procesados))
            else:
                eta_str = "calculando..."

            pct = (procesados / total) * 100.0
            bloques_llenos = int(round((procesados / total) * 24))
            barra = "█" * bloques_llenos + "░" * (24 - bloques_llenos)
            self.console.print(
                f"[bold {THEME_TEAL}]  Lote [{barra}] {procesados}/{total} ({pct:.1f}%)  •  "
                f"Transcurrido: {self._format_duration(transcurrido)}  •  ETA lote: ~{eta_str}[/]"
            )
            pp_info = item.get("progreso_parcial") or {}
            resume_note = (
                f" | ♻️ Retoma desde pág. {pp_info['next_page']}/{pp_info['total_pages']}"
                if item.get("en_pausa")
                else ""
            )
            self.console.print(
                f"  [dim]Archivo {idx}/{total}: {item['nombre']} ({item['paginas']} págs) | Modo: {modo.upper()}{resume_note}[/]"
            )

            modo_item = modo
            if modo_item == "auto" and item.get("en_pausa") and pp_info.get("modo_sugerido") in ("ocr", "texto"):
                modo_item = str(pp_info["modo_sugerido"])

            if self.convertir_archivo(item["file_path"], modo=modo_item):
                exitos += 1
                restantes_keys = [str(a["rel_path"]).replace("\\", "/") for a in pendientes[idx:]]
                self._guardar_cola_sesion(restantes_keys, modo=modo)
            elif self._last_conversion_cancelled:
                cancelado_lote = True
                restantes_keys = [str(a["rel_path"]).replace("\\", "/") for a in pendientes[idx - 1 :]]
                self._guardar_cola_sesion(restantes_keys, modo=modo)
                break
            else:
                fallos += 1

        total_tiempo = self._format_duration((datetime.now() - inicio_lote).total_seconds())
        if cancelado_lote:
            restantes = total - exitos - fallos
            self.console.print(
                f"\n[bold yellow]⏸ Lote guardado en pausa tras {total_tiempo}: "
                f"{exitos} completados, {fallos} errores, {restantes} pendientes en cola. "
                "Al volver a la computadora usa Opción [15] (o `orquestador_JullBrain.bat --reanudar`) para continuar exactamente donde quedó.[/]\n"
            )
        else:
            self._guardar_cola_sesion([], modo=modo)
            self.console.print(
                f"\n[bold {THEME_EMERALD}]✅ Proceso finalizado en {total_tiempo}: "
                f"{exitos} exitosos, {fallos} errores.[/]\n"
            )

    def _guardar_cola_sesion(self, rel_keys: List[str], modo: str = "auto") -> None:
        """Persiste en `resume_journal.json` la cola de archivos pendientes de la sesión actual."""
        try:
            journal = load_resume_journal(RESUME_JOURNAL_PATH)
            journal["last_queue"] = rel_keys
            journal["last_queue_mode"] = modo
            journal["queue_updated_at_utc"] = datetime.now(timezone.utc).isoformat()
            _atomic_write_json(RESUME_JOURNAL_PATH, journal)
        except Exception:
            pass

    def obtener_archivos_iniciados(self) -> List[Dict[str, Any]]:
        """Retorna la lista de archivos aún no finalizados que poseen progreso parcial guardado en disco."""
        return [a for a in self.escanear_archivos() if (not a["convertido"]) and a.get("en_pausa")]

    def mostrar_aviso_conversiones_pausadas(self) -> None:
        """Si existen conversiones iniciadas/pausadas en `.conversion_cache/`, informa al usuario al abrir JullBrain."""
        iniciados = self.obtener_archivos_iniciados()
        journal = load_resume_journal(RESUME_JOURNAL_PATH)
        cola_guardada = journal.get("last_queue") or []
        if not iniciados and not cola_guardada:
            return

        lineas: List[str] = []
        for it in iniciados[:6]:
            pp = it["progreso_parcial"]
            modo_lbl = str(pp.get("modo_sugerido", "auto")).upper()
            lineas.append(
                f"• [bold white]{it['rel_path']}[/] — [bold #FECF06]{pp['completed_pages']}/{pp['total_pages']} págs "
                f"({pp['percent']}%)[/] → continuará en [bold cyan]pág. {pp['next_page']}[/] [dim]({modo_lbl})[/]"
            )
        if len(iniciados) > 6:
            lineas.append(f"• [dim]... y {len(iniciados) - 6} archivo(s) adicional(es) con progreso guardado.[/]")
        if cola_guardada and not iniciados:
            lineas.append(
                f"• Cola de lote guardada: [bold white]{len(cola_guardada)} archivo(s)[/] pendientes "
                f"(modo `{str(journal.get('last_queue_mode', 'auto')).upper()}`)."
            )
        lineas.append(
            "\nSelecciona [bold #FECF06][15][/] (o ejecuta `orquestador_JullBrain.bat --reanudar`) "
            "para retomar exactamente desde donde quedó."
        )
        self.console.print(
            Panel(
                "\n".join(lineas),
                title="⏯️ Sesiones de Conversión Iniciadas / en Pausa Detectadas",
                border_style="#FECF06",
            )
        )

    def _reanudar_conversiones_iniciadas(self, auto_confirm: bool = False) -> None:
        """
        Reanuda exactamente desde la última página guardada todos los archivos que fueron iniciados
        y quedaron en pausa o interrumpidos al salir/apagar la computadora, además de ofrecer continuar
        la cola pendiente de la sesión si existía un lote en curso.
        """
        todos = self.escanear_archivos()
        iniciados = [a for a in todos if (not a["convertido"]) and a.get("en_pausa")]
        journal = load_resume_journal(RESUME_JOURNAL_PATH)
        cola_keys = set(journal.get("last_queue") or [])
        modo_cola = str(journal.get("last_queue_mode", "auto") or "auto")
        en_cola_extra = [
            a
            for a in todos
            if (not a["convertido"])
            and (not a.get("en_pausa"))
            and (str(a["rel_path"]).replace("\\", "/") in cola_keys)
        ]

        if not iniciados and not en_cola_extra:
            self.console.print(
                f"[bold {THEME_GREEN}]✅ No hay archivos iniciados a medias ni sesiones en pausa pendientes de reanudar.[/]\n"
                "  [dim]Si deseas iniciar archivos nuevos usa Opción [3] (Texto), [4] (OCR) o [5] (Todos).[/]\n"
            )
            return

        if iniciados:
            self.console.print(
                f"\n[bold #FECF06]  ⏯️ Archivos iniciados listos para retomar exactamente donde quedaron ({len(iniciados)}):[/]"
            )
            for item in iniciados:
                pp = item["progreso_parcial"]
                modo_p = str(pp.get("modo_sugerido", "auto")).upper()
                self.console.print(
                    f"    - #{item['indice']} [bold white]{item['rel_path']}[/] -> "
                    f"[bold cyan]{pp['completed_pages']}/{pp['total_pages']} págs ({pp['percent']}%)[/] "
                    f"• reinicia en [bold #00FF41]página {pp['next_page']}[/] [dim](Modo: {modo_p})[/]"
                )

        objetivos: List[Dict[str, Any]] = list(iniciados)
        if en_cola_extra:
            self.console.print(
                f"  [dim]Además hay {len(en_cola_extra)} archivo(s) restantes de la última cola de lote pausada (modo {modo_cola.upper()}).[/]"
            )
            if auto_confirm or Confirm.ask(
                f"  ¿Continuar también los {len(en_cola_extra)} archivo(s) restantes de la cola al terminar los iniciados?",
                default=True,
            ):
                objetivos.extend(en_cola_extra)

        if not auto_confirm and iniciados and not en_cola_extra:
            if not Confirm.ask(
                f"\n  ¿Reanudar ahora los [bold #FECF06]{len(objetivos)}[/] archivo(s) iniciados desde la página exacta donde quedaron?",
                default=True,
            ):
                return

        total = len(objetivos)
        exitos = fallos = 0
        inicio_reanudacion = datetime.now()
        cancelado = False

        for idx, item in enumerate(objetivos, start=1):
            pp = item.get("progreso_parcial") or {}
            if item.get("en_pausa") and pp.get("modo_sugerido") in ("ocr", "texto"):
                modo_item = str(pp["modo_sugerido"])
            else:
                modo_item = modo_cola if modo_cola in ("ocr", "texto", "auto") else "auto"

            nota_pag = (
                f"retomando en pág. {pp['next_page']} de {pp['total_pages']}"
                if item.get("en_pausa")
                else f"{item['paginas']} págs"
            )
            self.console.print(
                f"\n  [bold #FECF06]▶ [{idx}/{total}] Reanudando:[/] [white]{item['nombre']}[/] ({nota_pag} | Modo {modo_item.upper()})"
            )
            if self.convertir_archivo(item["file_path"], modo=modo_item):
                exitos += 1
                restantes_keys = [str(a["rel_path"]).replace("\\", "/") for a in objetivos[idx:]]
                self._guardar_cola_sesion(restantes_keys, modo=modo_cola)
            elif self._last_conversion_cancelled:
                cancelado = True
                restantes_keys = [str(a["rel_path"]).replace("\\", "/") for a in objetivos[idx - 1 :]]
                self._guardar_cola_sesion(restantes_keys, modo=modo_cola)
                break
            else:
                fallos += 1

        dur_str = self._format_duration((datetime.now() - inicio_reanudacion).total_seconds())
        if cancelado:
            self.console.print(
                f"\n[bold yellow]⏸ Reanudación guardada nuevamente en pausa tras {dur_str} ({exitos} completados). "
                "El nuevo avance quedó asegurado en disco.[/]\n"
            )
        else:
            if not self.obtener_archivos_iniciados():
                self._guardar_cola_sesion([], modo="auto")
            self.console.print(
                f"\n[bold {THEME_EMERALD}]✅ Reanudación completada en {dur_str}: {exitos} exitosos, {fallos} errores.[/]\n"
            )

    def _marcar_y_purgar_corruptos(self, auto_confirm: bool = False) -> int:
        """
        Detecta todos los archivos `.md` corruptos, incompletos o con errores de articulado,
        los marca como NO CONVERTIDOS (actualizando manifest.json) y purga los `.md`, `.json`,
        chunks y caché corruptos para forzar una reconversión limpia desde `RAG/datos_brutos/`.
        """
        archivos = self.escanear_archivos()
        corruptos = [a for a in archivos if a.get("incompleto")]
        if not corruptos:
            self.console.print(f"[bold {THEME_GREEN}]✅ No se encontraron archivos corruptos ni incompletos en ./RAG/.[/]\n")
            return 0

        self.console.print(f"\n[bold red]  Se detectaron {len(corruptos)} archivos CORRUPTOS o INCOMPLETOS:[/]")
        for item in corruptos:
            modo_rec = self._clasificar_modo_archivo(item["file_path"]).upper()
            self.console.print(
                f"    - #{item['indice']} [white]{item['rel_path']}[/] [cyan](Recomendado: {modo_rec})[/]\n"
                f"      Motivo: [dim]{item['estado_detalle']}[/]"
            )

        if not auto_confirm:
            if not Confirm.ask(
                f"\n¿Eliminar los `.md`/`.json`/caché corruptos de estos {len(corruptos)} archivos "
                "y marcarlos como [bold red]NO CONVERTIDOS[/] (los originales en RAG/datos_brutos/ NO se tocan)?"
            ):
                return 0

        manifest = load_manifest(str(MANIFEST_PATH))
        limpiados = 0
        for item in corruptos:
            md_path: Path = item["md_path"]
            json_path = md_path.with_suffix(".json")
            chunk_dir = CHUNKS_DIR / item["rel_path"].parent / item["file_path"].stem
            cache_dir = resolve_file_cache_dir(item["file_path"], input_root=DATOS_BRUTOS_DIR)

            for p in (md_path, json_path):
                if p.exists():
                    try:
                        p.unlink()
                    except Exception as exc:
                        self.console.print(f"  [yellow][!] No se pudo borrar {p.name}: {exc}[/]")

            for d in (chunk_dir, cache_dir):
                if d.exists():
                    shutil.rmtree(d, ignore_errors=True)

            rel_key = str(item["rel_path"])
            manifest.pop(rel_key, None)
            manifest.pop(rel_key.replace("\\", "/"), None)
            limpiados += 1

            default_audit_logger.log_event(
                event_type="CORRUPT_MD_RESET",
                user_id="orquestador_local",
                document_sha256=compute_file_sha256(item["file_path"]),
                action_details={
                    "archivo": item["nombre"],
                    "rel_path": rel_key,
                    "motivo": item["estado_detalle"],
                    "accion": "MARCADO_NO_CONVERTIDO_PARA_RECONVERSION",
                },
            )

        save_manifest(str(MANIFEST_PATH), manifest)
        self.console.print(
            f"\n[bold {THEME_EMERALD}]✅ {limpiados} archivos corruptos purgados y marcados como NO CONVERTIDOS.[/]\n"
            "  Usa opción [bold cyan][3][/] (PDF Texto rápido), [bold yellow][4][/] (OCR Imágenes/Escaneados) "
            "o [bold green][5][/] (Todos Automático) para volver a convertirlos.\n"
        )
        return limpiados

    def _ver_audit_log(self, ultimas: int = 20) -> None:
        lineas = list(reversed(default_audit_logger.read_recent_events(limit=ultimas)))
        integrity = default_audit_logger.verify_log_integrity()

        if not lineas:
            self.console.print("[yellow]El registro forense `logs/audit_forensic.jsonl` está vacío todavía.[/]")
            return

        tabla = Table(
            title=f"📜 Cadena Criptográfica HMAC-SHA256 (`logs/audit_forensic.jsonl` — {integrity['status']})",
            title_style=f"bold {THEME_TEAL}",
            border_style=THEME_COBALT,
            box=box.ROUNDED,
            header_style=f"bold {THEME_TEAL}",
        )
        tabla.add_column("Timestamp (UTC)", style="dim white", width=20)
        tabla.add_column("Evento / Archivo", style="bold white")
        tabla.add_column("HMAC-SHA256", style=THEME_CERULEAN, width=18)
        tabla.add_column("Actor", style=THEME_EMERALD, width=18)

        for e in lineas:
            ts = str(e.get("timestamp_utc", ""))[:19].replace("T", " ")
            act = e.get("action_details", {}) if isinstance(e.get("action_details"), dict) else {}
            label = (
                act.get("archivo")
                or act.get("dictamen_md")
                or act.get("expediente")
                or act.get("document_id")
                or e.get("event_type", "EVENT")
            )
            sig = str(e.get("hmac_sha256", ""))
            tabla.add_row(ts, f"{e.get('event_type')}: {label}"[:48], (sig[:14] + "...") if sig else "N/A", str(e.get("actor", ""))[:18])

        self.console.print(tabla)
        self.console.print(
            f"Integridad de cadena: [bold {THEME_GREEN if integrity['valid'] else 'red'}]{integrity['status']}[/] "
            f"(Total eventos: {integrity['total_events']})\n"
        )
        if DICTAMENES_DIR.exists():
            recientes_dict = sorted(DICTAMENES_DIR.glob("dictamen_*.md"), reverse=True)[:5]
            if recientes_dict:
                self.console.print(f"[bold {THEME_CERULEAN}]  📑 Últimos Dictámenes Preliminares exportados en RAG/dictamenes_preliminares/:[/]")
                for d_md in recientes_dict:
                    self.console.print(f"      - {d_md.name} [dim](SHA-256: {compute_file_sha256(d_md)[:16]}...)[/]")
                self.console.print("")

    def _ejecutar_subproceso(self, cmd: List[str], titulo: str) -> int:
        self.console.rule(f"[bold {THEME_TEAL}]{titulo}[/]", style=THEME_COBALT)
        res = subprocess.run(cmd, cwd=str(BASE_DIR))
        self.console.rule(style=THEME_COBALT)
        return res.returncode

    def _iniciar_workspace_web(self) -> None:
        port = get_server_port()
        self.console.print(
            f"\n[bold {THEME_EMERALD}][OPENRAG WORKSPACE] Iniciando interfaz estilo AnythingLLM en http://127.0.0.1:{port}/ui[/]"
        )
        self.console.print("[dim]Presione Ctrl+C para detener el servidor y regresar al menú.[/]\n")
        try:
            subprocess.run(
                [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(port)],
                cwd=str(BASE_DIR),
            )
        except KeyboardInterrupt:
            self.console.print("\n[yellow]Servidor Workspace detenido.[/]")

    def despachar(self, opcion: str) -> None:
        if opcion == "1":
            self.mostrar_tabla_estados()
        elif opcion == "2":
            self._seleccionar_y_convertir()
        elif opcion == "3":
            self._convertir_todos_pendientes(modo="texto")
        elif opcion == "4":
            self._convertir_todos_pendientes(modo="ocr")
        elif opcion == "5":
            self._convertir_todos_pendientes(modo="auto")
        elif opcion == "6":
            self._marcar_y_purgar_corruptos()
        elif opcion == "7":
            self._ejecutar_subproceso(
                [sys.executable, "-m", "jullbrain.transforms.validator", str(INFORMACION_RAG_DIR)],
                titulo="Verificación QA de Integridad Cruzada PDF vs MD",
            )
        elif opcion == "8":
            self._ejecutar_subproceso(
                [sys.executable, "-c", "import json; from jullbrain.granite.embedder import GraniteEmbedder; print(json.dumps(GraniteEmbedder().validate_model_health(), indent=2, ensure_ascii=False))"],
                titulo="Verificación IBM Granite Embedding 311M Multilingual R2 (768d Auto GPU/CPU)",
            )
        elif opcion == "9":
            self._ejecutar_subproceso(
                [sys.executable, str(BASE_DIR / "convert_normativas.py"), "--post-process-only"],
                titulo="Post-Procesado Legal (IBM DPK + Legalizer + Frontmatter OKF)",
            )
        elif opcion == "10":
            self._ejecutar_subproceso(
                [sys.executable, "-m", "unittest", "discover", "tests", "-v"],
                titulo="Suite Exhaustiva de QA Testing & Ciberseguridad Offline",
            )
        elif opcion == "11":
            self._ejecutar_subproceso(
                [sys.executable, str(BASE_DIR / "convert_normativas.py"), "--bootstrap-models"],
                titulo="Sellado SHA-256 de Modelos IBM en RAG/modelos_ia",
            )
            pyc = cleanup.purge_pycache()
            cc = cleanup.purge_conversion_cache(preserve_in_progress=True)
            self.console.print(
                f"[{THEME_EMERALD}][OK] Caché depurada: {pyc} __pycache__, {cc} artefactos temporales "
                "(checkpoints de archivos en pausa preservados).[/]\n"
            )
        elif opcion == "12":
            self._ver_audit_log(ultimas=25)
        elif opcion == "13":
            self._iniciar_workspace_web()
        elif opcion == "14":
            self._analizar_expediente_judicial()
        elif opcion == "15":
            self._reanudar_conversiones_iniciadas()
        elif opcion == "0":
            self.console.print(f"[bold {THEME_EMERALD}]  Sesión de JullBrain finalizada de forma segura.[/]")
            sys.exit(0)

    def _cargar_o_generar_chunks_doc(self, md_path: Path, pdf_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        """Carga chunks `.json` sellados o los genera determinísticamente desde el `.md`."""
        json_path = md_path.with_suffix(".json")
        if json_path.exists():
            try:
                data = json.loads(json_path.read_text(encoding="utf-8"))
                if isinstance(data, list) and data:
                    return data
            except Exception:
                pass
        if not md_path.exists():
            return []
        md_text = md_path.read_text(encoding="utf-8", errors="replace")
        meta = extract_metadata(
            md_text,
            pdf_path=str(pdf_path) if (pdf_path and pdf_path.exists()) else "",
            filename=md_path.name,
        )
        return LegalArticleChunker().chunk_legal_markdown(
            markdown_text=md_text,
            document_id=md_path.name,
            metadata=meta,
        )

    @staticmethod
    def _extraer_hashes_frontmatter_y_sello(md_path: Path) -> Dict[str, Any]:
        """Extrae `hash_pdf_sha256` y `ocr_activado` del `.seal.sha256.json` o del YAML frontmatter del `.md`."""
        info: Dict[str, Any] = {"hash_pdf_sha256": "", "ocr_activado": None}
        seal_file = md_path.with_suffix(".seal.sha256.json")
        if seal_file.exists():
            try:
                seal_data = json.loads(seal_file.read_text(encoding="utf-8"))
                info["hash_pdf_sha256"] = str(seal_data.get("hash_fuente_antes_docling_sha256", "") or "")
                if "ocr_activado" in seal_data:
                    info["ocr_activado"] = bool(seal_data["ocr_activado"])
                return info
            except Exception:
                pass
        if md_path.exists():
            try:
                with open(md_path, "r", encoding="utf-8", errors="ignore") as fh:
                    head = fh.read(1400)
                m_h = re.search(r"^hash_pdf_sha256:\s*['\"]?([0-9a-fA-F]{64})['\"]?", head, re.MULTILINE)
                m_o = re.search(r"^ocr_activado:\s*(true|false)", head, re.MULTILINE | re.IGNORECASE)
                if m_h:
                    info["hash_pdf_sha256"] = m_h.group(1).lower()
                if m_o:
                    info["ocr_activado"] = m_o.group(1).lower() == "true"
            except Exception:
                pass
        return info

    def verificar_y_sellar_expediente_parseado(
        self,
        caso_nombre: str,
        piezas_con_chunks: List[Dict[str, Any]],
        hashes_brutos_pre: Dict[str, str],
    ) -> Dict[str, Any]:
        """
        Verifica criptográficamente (ISO/IEC 27037 · 27042 · Manual Único Cadena de Custodia MP/CICPC):
          1. Que ningún PDF/imagen en bruto haya cambiado durante ni después del análisis con Docling
             (`hmac.compare_digest` contra huella inicial y contra `hash_pdf_sha256` sellado en el `.md`/`.seal`).
          2. Genera un Hash de Seguridad por pieza parseada y un Hash Maestro del Expediente Parseado,
             guardando el acta en `RAG/dictamenes_preliminares/sello_forense_<expediente>.json`.
        """
        piezas_verificadas: List[Dict[str, Any]] = []
        piezas_alteradas: List[str] = []

        t_sello = Table(
            title=f"🔒 Acta Forense de Inmutabilidad y Sello del Expediente Escaneado — {caso_nombre}",
            title_style=f"bold {THEME_TEAL}",
            border_style=THEME_COBALT,
            box=box.ROUNDED,
        )
        t_sello.add_column("Pieza del Expediente", style="bold white", min_width=18, ratio=2)
        t_sello.add_column("Extracción", justify="center", style=THEME_EMERALD, width=12)
        t_sello.add_column("SHA-256 Bruto", style="dim white", width=15)
        t_sello.add_column("Fuente", justify="center", width=13)
        t_sello.add_column("Hash Parseado", style=THEME_CERULEAN, width=15)

        for item in piezas_con_chunks:
            fp: Path = item["file_path"]
            mp: Path = item["md_path"]
            chunks: List[Dict[str, Any]] = item["chunks"]
            fp_key = str(fp.resolve()) if fp.exists() else str(fp)

            sha_pre = hashes_brutos_pre.get(fp_key, "")
            sha_post = compute_file_sha256(fp) if fp.exists() else ""
            meta_seal = self._extraer_hashes_frontmatter_y_sello(mp)
            sha_docling_recorded = meta_seal.get("hash_pdf_sha256", "")
            ocr_flag = meta_seal.get("ocr_activado")

            pre_eq_post = bool(sha_pre and sha_post and hmac.compare_digest(sha_pre, sha_post))
            docling_eq_post = True
            if fp.suffix.lower() != ".md" and len(sha_docling_recorded) == 64 and sha_post:
                docling_eq_post = hmac.compare_digest(sha_post, sha_docling_recorded)

            es_inmutable = pre_eq_post and docling_eq_post
            if not es_inmutable:
                piezas_alteradas.append(fp.name)
                default_audit_logger.log_event(
                    event_type="EXPEDIENTE_RAW_TAMPERING_DETECTED",
                    user_id="analista_umif",
                    severity="CRITICAL",
                    document_sha256=sha_post or "MISSING",
                    action_details={
                        "expediente": caso_nombre,
                        "pieza": fp.name,
                        "sha256_pre_sesion": sha_pre,
                        "sha256_post_docling": sha_post,
                        "sha256_sellado_en_md": sha_docling_recorded,
                    },
                )
                t_sello.add_row(
                    fp.name[:34],
                    "BLOQUEADO",
                    (sha_post[:14] + "...") if sha_post else "N/A",
                    "[bold red]🔴 ALTERADO[/]",
                    "RECHAZADO",
                )
                continue

            sha_md = compute_file_sha256(mp)
            chunks_concat = "|".join(sorted(str(c.get("chunk_sha256", "")) for c in chunks))
            chunks_merkle = hashlib.sha256(chunks_concat.encode("utf-8")).hexdigest()
            hash_pieza_parseada = hashlib.sha256(
                f"{fp.name}|{sha_post}|{sha_md}|{chunks_merkle}".encode("utf-8")
            ).hexdigest()

            modo_lbl = (
                "MD Sellado"
                if fp.suffix.lower() == ".md"
                else ("OCR Español" if ocr_flag is not False else "Digital+OCR")
            )
            t_sello.add_row(
                fp.name[:34],
                modo_lbl,
                f"{sha_post[:14]}...",
                f"[bold {THEME_GREEN}]✅ INMUTABLE[/]",
                f"{hash_pieza_parseada[:14]}...",
            )
            piezas_verificadas.append({
                "pieza": fp.name,
                "ruta_fuente": str(fp),
                "ruta_md": str(mp),
                "ocr_activado": True if fp.suffix.lower() != ".md" and ocr_flag is not False else bool(ocr_flag),
                "sha256_fuente_antes": sha_pre,
                "sha256_fuente_despues": sha_post,
                "sha256_fuente_en_md": sha_docling_recorded or sha_post,
                "fuente_bruta_inmutable": True,
                "sha256_md_parseado": sha_md,
                "sha256_merkle_chunks": chunks_merkle,
                "chunks_count": len(chunks),
                "hash_seguridad_pieza_sha256": hash_pieza_parseada,
            })

        self.console.print(t_sello)

        if piezas_alteradas:
            raise RuntimeError(
                "[ALERTA FORENSE CRÍTICA ISO/IEC 27037] Se detectó alteración en el PDF/archivo en bruto "
                f"después del análisis con Docling en: {', '.join(piezas_alteradas)}. "
                "Análisis bloqueado para preservar la cadena de custodia."
            )

        canonical_expediente = "\n".join(
            f"{p['pieza']}|{p['sha256_fuente_despues']}|{p['sha256_md_parseado']}|{p['hash_seguridad_pieza_sha256']}"
            for p in sorted(piezas_verificadas, key=lambda x: x["pieza"].lower())
        )
        hash_seguridad_expediente = hashlib.sha256(canonical_expediente.encode("utf-8")).hexdigest()

        DICTAMENES_DIR.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", caso_nombre).strip("_")[:40] or "expediente"
        seal_file_out = DICTAMENES_DIR / f"sello_forense_{slug}.json"

        audit_ev = default_audit_logger.log_event(
            event_type="EXPEDIENTE_PARSED_SECURITY_SEAL",
            user_id="analista_umif",
            document_sha256=hash_seguridad_expediente,
            action_details={
                "expediente": caso_nombre,
                "piezas_verificadas": len(piezas_verificadas),
                "inmutabilidad_pdfs_brutos": True,
                "ocr_expediente_escaneado": True,
                "hash_seguridad_expediente_sha256": hash_seguridad_expediente,
            },
        )

        acta_sello = {
            "expediente": caso_nombre,
            "timestamp_utc": audit_ev.get("timestamp_utc", datetime.now(timezone.utc).isoformat()),
            "estandar_forense": "ISO/IEC 27037:2012 + ISO/IEC 27042:2015 + ISO/IEC 42001 + Manual Único Cadena de Custodia MP/CICPC",
            "ocr_hojas_impresas_activo": True,
            "inmutabilidad_fuentes_brutas_verificada": True,
            "hash_seguridad_expediente_sha256": hash_seguridad_expediente,
            "audit_event_id": audit_ev.get("event_id", ""),
            "audit_hmac_sha256": audit_ev.get("hmac_sha256", ""),
            "piezas": piezas_verificadas,
        }
        seal_file_out.write_text(json.dumps(acta_sello, ensure_ascii=False, indent=2), encoding="utf-8")
        self.console.print(
            f"  [bold {THEME_GREEN}]🔑 Hash de Seguridad del Expediente Parseado (SHA-256):[/] [white]{hash_seguridad_expediente}[/]\n"
            f"  [dim]   Acta de Custodia e Inmutabilidad guardada en: {seal_file_out.name} (HMAC: {acta_sello['audit_hmac_sha256'][:18]}...)[/]"
        )
        return acta_sello
    def _analizar_expediente_judicial(self, target_arg: Optional[str] = None, auto_convert_ocr: bool = False) -> None:
        """
        Flujo forense completo para analizar un expediente judicial escaneado de hojas impresas:
          1. Selecciona carpeta de caso, archivo del núcleo RAG o ruta externa y captura SHA-256 inicial.
          2. Convierte piezas pendientes, corruptas o escaneadas sin OCR forzando `modo='ocr'` (`--force-ocr`).
          3. Verifica en tiempo constante (`hmac.compare_digest`) que el PDF en bruto NO cambió tras Docling
             y sella el expediente parseado con `hash_seguridad_expediente_sha256`.
          4. Emite Dictamen Preliminar Jurídico con Semáforo Granite Guardian 6D y Cadena de Custodia Inmutable.
        """
        self.console.rule(
            f"[bold {THEME_TEAL}]⚖️ ANÁLISIS FORENSE DE EXPEDIENTE JUDICIAL ESCANEADO (OCR + SELLO SHA-256)[/]",
            style=THEME_COBALT,
        )

        archivos_rag = self.escanear_archivos()
        carpetas = sorted(
            {a["categoria"] for a in archivos_rag if a["categoria"] and a["categoria"] != "Raíz"},
            key=lambda s: s.lower(),
        )

        caso_nombre = ""
        piezas_seleccionadas: List[Dict[str, Any]] = []

        if target_arg:
            p_arg = Path(target_arg)
            if p_arg.exists() and p_arg.is_file():
                caso_nombre = p_arg.stem
                if p_arg.suffix.lower() == ".md":
                    md_cand = p_arg
                    es_convertido = True
                    es_incompleto = False
                else:
                    md_cand = INFORMACION_RAG_DIR / p_arg.with_suffix(".md").name
                    try:
                        rel = p_arg.resolve().relative_to(DATOS_BRUTOS_DIR.resolve())
                        md_cand = INFORMACION_RAG_DIR / rel.with_suffix(".md")
                    except Exception:
                        pass
                    comp = check_md_completeness(p_arg, md_cand)
                    es_convertido = bool(comp.get("complete", False))
                    es_incompleto = bool(comp.get("exists", False) and not comp.get("complete", False))
                piezas_seleccionadas = [{
                    "file_path": p_arg,
                    "nombre": p_arg.name,
                    "md_path": md_cand,
                    "convertido": es_convertido,
                    "incompleto": es_incompleto,
                }]
            else:
                match_cat = next((c for c in carpetas if c.lower() == target_arg.strip().lower()), None)
                if match_cat:
                    caso_nombre = match_cat
                    piezas_seleccionadas = [a for a in archivos_rag if a["categoria"] == match_cat]
                else:
                    self.console.print(f"[bold red][ERROR] No se encontró el expediente o carpeta: {target_arg}[/]")
                    return
        else:
            tabla = Table(
                title="📁 Expedientes / Carpetas Disponibles en ./RAG/datos_brutos/",
                title_style=f"bold {THEME_TEAL}",
                border_style=THEME_COBALT,
                box=box.ROUNDED,
                header_style=f"bold {THEME_TEAL}",
            )
            tabla.add_column("#", justify="center", style=THEME_CERULEAN, width=4)
            tabla.add_column("Expediente / Rama / Carpeta", style="bold white")
            tabla.add_column("Piezas", justify="center", width=8)
            tabla.add_column("Convertidos OK", justify="center", style=THEME_EMERALD, width=16)
            tabla.add_column("Pendientes/Corruptos", justify="center", style="yellow", width=22)

            for idx, cat in enumerate(carpetas, start=1):
                subset = [a for a in archivos_rag if a["categoria"] == cat]
                ok_n = sum(1 for a in subset if a["convertido"])
                pend_n = len(subset) - ok_n
                tabla.add_row(str(idx), cat, str(len(subset)), str(ok_n), str(pend_n))

            self.console.print(tabla)
            self.console.print(
                "  [dim]Ingresa el # de expediente/carpeta, [bold cyan]F[/] para elegir un archivo específico o ruta externa, o [bold red]C[/] para cancelar.[/]"
            )
            eleccion = Prompt.ask("  Selección de expediente", default="1").strip()
            if eleccion.lower() == "c":
                return
            if eleccion.lower() == "f":
                ruta_in = Prompt.ask("  Ruta del archivo PDF/Word/Imagen/MD (o # índice de Opción [1])").strip().strip('"')
                if ruta_in.isdigit():
                    idx_f = int(ruta_in)
                    item_f = next((a for a in archivos_rag if a["indice"] == idx_f), None)
                    if not item_f:
                        self.console.print(f"[bold red]Índice fuera de rango: {idx_f}[/]")
                        return
                    caso_nombre = item_f["file_path"].stem
                    piezas_seleccionadas = [item_f]
                else:
                    p_ext = Path(ruta_in)
                    if not p_ext.exists() and (DATOS_BRUTOS_DIR / ruta_in).exists():
                        p_ext = DATOS_BRUTOS_DIR / ruta_in
                    if not p_ext.exists():
                        self.console.print(f"[bold red]Archivo no encontrado: {ruta_in}[/]")
                        return
                    caso_nombre = p_ext.stem
                    if p_ext.suffix.lower() == ".md":
                        md_cand = p_ext
                        es_conv = True
                        es_inc = False
                    else:
                        md_cand = INFORMACION_RAG_DIR / p_ext.with_suffix(".md").name
                        try:
                            rel_ext = p_ext.resolve().relative_to(DATOS_BRUTOS_DIR.resolve())
                            md_cand = INFORMACION_RAG_DIR / rel_ext.with_suffix(".md")
                        except Exception:
                            pass
                        comp_ext = check_md_completeness(p_ext, md_cand)
                        es_conv = bool(comp_ext.get("complete", False))
                        es_inc = bool(comp_ext.get("exists", False) and not comp_ext.get("complete", False))
                    piezas_seleccionadas = [{
                        "file_path": p_ext,
                        "nombre": p_ext.name,
                        "md_path": md_cand,
                        "convertido": es_conv,
                        "incompleto": es_inc,
                    }]
            elif eleccion.isdigit() and 1 <= int(eleccion) <= len(carpetas):
                caso_nombre = carpetas[int(eleccion) - 1]
                piezas_seleccionadas = [a for a in archivos_rag if a["categoria"] == caso_nombre]
            else:
                self.console.print("[bold red]Selección no válida.[/]")
                return

        if not piezas_seleccionadas:
            self.console.print("[yellow]No hay documentos en el expediente seleccionado.[/]\n")
            return

        # 1.B Custodia Forense Pre-Análisis (ISO/IEC 27037): validar firma binaria y capturar SHA-256 del PDF en bruto
        hashes_brutos_pre: Dict[str, str] = {}
        for p in piezas_seleccionadas:
            fp = p["file_path"]
            if not fp.exists():
                continue
            suf = fp.suffix.lower()
            if suf == ".pdf":
                m_chk = validate_pdf_magic_bytes(fp)
                if not m_chk.get("valid", False):
                    self.console.print(
                        f"[bold red][ALERTA FORENSE] Cabecera binaria PDF inválida ({m_chk.get('reason')}): {fp.name}[/]"
                    )
                    return
            elif suf in IMAGE_EXTENSIONS or suf == ".docx":
                m_chk = validate_document_magic_bytes(fp.read_bytes()[:4096], fp.name)
                if not m_chk.get("valid", False):
                    self.console.print(
                        f"[bold red][ALERTA FORENSE] Firma binaria inválida ({m_chk.get('reason')}): {fp.name}[/]"
                    )
                    return
            hashes_brutos_pre[str(fp.resolve())] = compute_file_sha256(fp)

        # 2. Expedientes escaneados de hojas impresas: exigir extracción con OCR activado (modo="ocr" / --force-ocr)
        sin_convertir: List[Dict[str, Any]] = []
        for p in piezas_seleccionadas:
            fp = p["file_path"]
            if fp.suffix.lower() == ".md":
                continue
            if not p["convertido"]:
                sin_convertir.append(p)
            else:
                meta_seal = self._extraer_hashes_frontmatter_y_sello(p["md_path"])
                # Si fue convertido previamente sin OCR y el PDF es escaneado, re-extraer con OCR activo
                if meta_seal.get("ocr_activado") is False and fp.suffix.lower() == ".pdf" and detect_pdf_needs_ocr(fp):
                    sin_convertir.append(p)

        if sin_convertir:
            self.console.print(
                f"\n[bold yellow]  [!] {len(sin_convertir)} de {len(piezas_seleccionadas)} piezas del expediente escaneado "
                "requieren extracción forense con OCR activado (IBM Docling + EasyOCR Español):[/]"
            )
            for sc in sin_convertir[:10]:
                self.console.print(f"      - {sc['nombre']} [dim](SHA-256 bruto: {hashes_brutos_pre.get(str(sc['file_path'].resolve()), '')[:16]}...)[/]")
            ejecutar_ocr = auto_convert_ocr or Confirm.ask(
                "  ¿Extraer ahora las piezas escaneadas con OCR Activado (--force-ocr) y verificación SHA-256?",
                default=True,
            )
            if ejecutar_ocr:
                for sc in sin_convertir:
                    # Forzar modo="ocr" porque el expediente judicial proviene de hojas impresas escaneadas
                    ok = self.convertir_archivo(sc["file_path"], modo="ocr")
                    if ok:
                        sc["convertido"] = True
                    elif self._last_conversion_cancelled:
                        break

        # 3. Construir / actualizar Cuaderno Forense del Expediente (Puerta Error Cero + Verificación Post-Docling)
        piezas_listas = [p for p in piezas_seleccionadas if p["convertido"] and p["md_path"].exists()]
        piezas_omitidas = len(piezas_seleccionadas) - len(piezas_listas)
        if piezas_omitidas > 0 and piezas_listas:
            self.console.print(
                f"  [yellow][!] {piezas_omitidas} pieza(s) sin conversión OCR válida/completa fueron omitidas por Puerta Error Cero.[/]"
            )
        if not piezas_listas:
            self.console.print(
                "[bold red]  [ERROR] Ninguna pieza del expediente cuenta aún con Markdown íntegro extraído con OCR.[/]\n"
                "  Ejecuta la conversión OCR aquí mismo o con Opción [4] (`--solo-ocr`).\n"
            )
            return

        piezas_con_chunks: List[Dict[str, Any]] = []
        for pieza in piezas_listas:
            chunks = self._cargar_o_generar_chunks_doc(pieza["md_path"], pieza["file_path"])
            if chunks:
                piezas_con_chunks.append({**pieza, "chunks": chunks})

        if not piezas_con_chunks:
            self.console.print("[bold red]  [ERROR] No se pudieron extraer bloques válidos del expediente.[/]\n")
            return

        try:
            sello_expediente = self.verificar_y_sellar_expediente_parseado(
                caso_nombre=caso_nombre,
                piezas_con_chunks=piezas_con_chunks,
                hashes_brutos_pre=hashes_brutos_pre,
            )
        except RuntimeError as tamper_err:
            self.console.print(f"\n[bold red]  {tamper_err}[/]\n")
            return

        nb_title = f"Expediente: {caso_nombre}"
        existing_nbs = default_notebook_manager.list_notebooks()
        nb_match = next((n for n in existing_nbs if n.get("name") == nb_title), None)
        if nb_match:
            nb_id = nb_match["id"]
        else:
            created = default_notebook_manager.create_notebook(
                name=nb_title,
                description=(
                    f"Cuaderno forense OCR del expediente '{caso_nombre}' "
                    f"(Hash Seguridad: {sello_expediente['hash_seguridad_expediente_sha256'][:16]}...)"
                ),
                user_id="analista_umif",
            )
            nb_id = created["id"]

        total_chunks_caso = 0
        for item_p in piezas_con_chunks:
            chunks = item_p["chunks"]
            fp_res = str(item_p["file_path"].resolve()) if item_p["file_path"].exists() else ""
            sha_src = hashes_brutos_pre.get(fp_res, "")
            doc_id = item_p["md_path"].stem
            default_openrag_adapter.index_notebook_documents(notebook_id=nb_id, doc_id=doc_id, chunks=chunks)
            default_notebook_manager.attach_document(
                notebook_id=nb_id,
                doc_record={
                    "document_id": doc_id,
                    "title": doc_id.replace("_", " "),
                    "source_path": str(item_p["file_path"]),
                    "chunks_count": len(chunks),
                    "sha256": sha_src,
                },
                user_id="analista_umif",
            )
            total_chunks_caso += len(chunks)

        # 4. Opción de adjuntar Leyes Vigentes de referencia por Rama del Derecho
        ramas_ley = {
            "1": ("Civil", "Civil"),
            "2": ("Penal", "Penal"),
            "3": ("Mercantil", "Mercantil"),
            "4": ("Tributario", "Tributario"),
            "5": ("Administrativos", "Administrativo"),
            "6": ("Constitucion", "Constitucional"),
            "7": ("Agrario", "Agrario"),
            "8": ("Informatica", "Informático Forense"),
            "0": ("", "Solo piezas del expediente"),
        }
        self.console.print(
            f"\n  [bold {THEME_EMERALD}]✅ Expediente indexado en Cuaderno Forense `{nb_id}` "
            f"({len(piezas_listas)} piezas · {total_chunks_caso} chunks sellados SHA-256).[/]"
        )
        self.console.print(
            "  ¿Deseas cruzar el expediente contra [bold cyan]Leyes Vigentes de Referencia[/]?\n"
            "    [1] Civil  |  [2] Penal  |  [3] Mercantil  |  [4] Tributario  |  "
            "[5] Administrativo  |  [6] Constitucional  |  [7] Agrario  |  [8] Informático  |  [0] Ninguna"
        )
        rama_sel = Prompt.ask("  Rama normativa de referencia", choices=list(ramas_ley.keys()), default="0")
        folder_ref, rama_lbl = ramas_ley[rama_sel]
        if folder_ref and folder_ref.lower() != caso_nombre.lower():
            ref_dir = INFORMACION_RAG_DIR / folder_ref
            if ref_dir.exists():
                ref_mds = sorted(ref_dir.rglob("*.md"))[:12]
                ref_chunks_total = 0
                for ref_md in ref_mds:
                    ref_chunks = self._cargar_o_generar_chunks_doc(ref_md)
                    if not ref_chunks:
                        continue
                    default_openrag_adapter.index_notebook_documents(
                        notebook_id=nb_id, doc_id=f"LEY_{ref_md.stem}", chunks=ref_chunks
                    )
                    ref_chunks_total += len(ref_chunks)
                self.console.print(
                    f"  [bold {THEME_CERULEAN}]📚 {len(ref_mds)} leyes de referencia ({rama_lbl}, {ref_chunks_total} artículos) cargadas para contraste jurídico.[/]"
                )

        # 5. Bucle interactivo de consultas y emisión de Dictamen Preliminar con Cadena de Custodia
        DICTAMENES_DIR.mkdir(parents=True, exist_ok=True)
        default_q = (
            "Emite un dictamen preliminar jurídico basado exclusivamente en la evidencia cargada, "
            "señalando artículos aplicables (indicando vigencia y año), hechos relevantes y recomendaciones procesales."
        )
        self.console.print("\n  [dim]Escribe tu consulta jurídica (Enter usa la consulta de Dictamen Preliminar completo, o escribe 'salir').[/]")

        primera = True
        while True:
            consulta = Prompt.ask(
                f"  [bold {THEME_TEAL}]Consulta jurídica sobre '{caso_nombre}'[/]",
                default=default_q if primera else "salir",
            ).strip()
            primera = False
            if not consulta or consulta.lower() in ("salir", "exit", "q", "0"):
                break

            res = default_openrag_adapter.query_notebook(
                notebook_id=nb_id,
                user_message=consulta,
                user_id="analista_umif",
                top_k=8,
            )
            default_notebook_manager.append_chat_turn(
                nb_id,
                {
                    "query": consulta,
                    "response": res.get("response", ""),
                    "semaforo": res.get("semaforo", {}),
                    "citations": res.get("citations", []),
                    "evidence_found": res.get("evidence_found", False),
                },
            )

            sem = res.get("semaforo", {})
            sem_status = sem.get("status", "UNKNOWN")
            sem_icon = "🟢" if sem_status == "GROUNDED_OK" else ("🟡" if sem_status == "ABSTENTION_VERIFIED" else "🔴")
            sem_style = "bold green" if sem_status == "GROUNDED_OK" else ("bold yellow" if sem_status == "ABSTENTION_VERIFIED" else "bold red")

            self.console.print(
                Panel(
                    res.get("response", ""),
                    title=f"{sem_icon} DICTAMEN PRELIMINAR — {caso_nombre} [{sem.get('label', sem_status)}]",
                    subtitle=f"Motor: {res.get('model_used', 'IBM Granite')} ({res.get('inference_mode', 'extractive')})",
                    border_style=THEME_TEAL if sem_status == "GROUNDED_OK" else ("yellow" if sem_status == "ABSTENTION_VERIFIED" else "red"),
                )
            )

            citas = res.get("citations", [])
            if citas:
                t_citas = Table(
                    title="📌 Citas Jurídicas Verificadas y Trazabilidad Forense",
                    title_style=f"bold {THEME_CERULEAN}",
                    border_style=THEME_COBALT,
                    box=box.ROUNDED,
                )
                t_citas.add_column("Documento", style="bold white")
                t_citas.add_column("Rama / Vigencia", style=THEME_EMERALD)
                t_citas.add_column("Artículo / Sección", style=THEME_TEAL)
                t_citas.add_column("Chunk SHA-256", style="dim white", width=16)
                t_citas.add_column("Conf.", justify="right", width=7)
                for c in citas:
                    vig = f"{c.get('rama_derecho', 'general')} / {c.get('estado_vigencia', 'VIGENTE')} {c.get('anio_norma', '')}".strip()
                    t_citas.add_row(
                        str(c.get("documento", ""))[:36],
                        vig[:28],
                        str(c.get("articulo", ""))[:32],
                        (str(c.get("chunk_sha256", ""))[:14] + "...") if c.get("chunk_sha256") else "N/A",
                        f"{c.get('nivel_confianza_pct', 0)}%",
                    )
                self.console.print(t_citas)

            coc = res.get("chain_of_custody", {})
            if coc:
                slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", caso_nombre).strip("_")[:40] or "expediente"
                ts_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
                out_md = DICTAMENES_DIR / f"dictamen_{slug}_{ts_tag}.md"
                out_json = DICTAMENES_DIR / f"dictamen_{slug}_{ts_tag}.json"

                md_doc = (
                    f"# DICTAMEN PRELIMINAR JURÍDICO — {caso_nombre}\n\n"
                    f"- **Fecha UTC:** `{coc.get('timestamp_utc', '')}`\n"
                    f"- **Cuaderno Forense:** `{nb_id}`\n"
                    f"- **Modo Extracción Expediente Escaneado:** `OCR Español Activado (--force-ocr)`\n"
                    f"- **Inmutabilidad PDFs en Bruto (Pre == Post Docling):** `VERIFICADA (SHA-256 idéntico)`\n"
                    f"- **Hash de Seguridad del Expediente Parseado (`SHA-256`):** `{sello_expediente['hash_seguridad_expediente_sha256']}`\n"
                    f"- **Consulta:** {consulta}\n"
                    f"- **Semáforo IBM Granite Guardian 6D:** `{sem_status}` ({sem.get('label', '')})\n"
                    f"- **Evento Forense:** `{coc.get('audit_event_id', '')}`\n"
                    f"- **Firma Cadena Inmutable (`HMAC-SHA256`):** `{coc.get('audit_hmac_sha256', '')}`\n\n"
                    f"---\n\n{res.get('response', '')}\n"
                )
                out_md.write_text(md_doc, encoding="utf-8")
                exported_sha = compute_file_sha256(out_md)
                coc["exported_md_path"] = str(out_md)
                coc["exported_md_sha256"] = exported_sha
                coc["hash_seguridad_expediente_sha256"] = sello_expediente["hash_seguridad_expediente_sha256"]
                coc["raw_pdf_immutability_verified"] = True
                coc["expediente_forensic_seal"] = sello_expediente
                out_json.write_text(
                    json.dumps(
                        {
                            "expediente": caso_nombre,
                            "notebook_id": nb_id,
                            "hash_seguridad_expediente_sha256": sello_expediente["hash_seguridad_expediente_sha256"],
                            "raw_pdf_immutability_verified": True,
                            "ocr_hojas_impresas_activo": True,
                            "consulta": consulta,
                            "semaforo": sem,
                            "citations": citas,
                            "expediente_forensic_seal": sello_expediente,
                            "chain_of_custody": coc,
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                default_audit_logger.log_event(
                    event_type="PRELIMINARY_OPINION_EXPORTED",
                    user_id="analista_umif",
                    notebook_id=nb_id,
                    document_sha256=exported_sha,
                    action_details={
                        "expediente": caso_nombre,
                        "dictamen_md": out_md.name,
                        "dictamen_json": out_json.name,
                        "semaforo": sem_status,
                    },
                )
                try:
                    display_out = out_md.relative_to(BASE_DIR)
                except ValueError:
                    display_out = out_md
                self.console.print(
                    f"  [{sem_style}]{sem_icon} Dictamen exportado con Cadena de Custodia Inmutable:[/] "
                    f"[white]{display_out}[/] [dim](SHA-256: {exported_sha[:16]}...)[/]\n"
                )

    def ejecutar_inicio_pdf_auto(self, force_run: bool = False) -> None:
        """
        Modo por defecto al abrir `orquestador_JullBrain.bat`:
        Inicia siempre en Transformación PDF Nativa con detección automática de imágenes y Auto-OCR
        en español sin pérdida de datos (retomando primero los archivos pausados desde su última página).
        """
        import time

        self.mostrar_banner()
        self.inicializar_hardware_y_modelos()
        self.mostrar_aviso_conversiones_pausadas()

        pendientes_all = [a for a in self.escanear_archivos() if not a["convertido"]]
        iniciados = [a for a in pendientes_all if a.get("en_pausa")]
        is_tty = bool(sys.stdin and sys.stdin.isatty())

        if pendientes_all and (is_tty or force_run):
            ir_menu = False
            self.console.print(
                Panel(
                    f"• Motor activo: [bold #00FF41]Transformación PDF Directa + Auto-OCR Español al detectar Imágenes[/]\n"
                    f"• Documentos por procesar: [bold white]{len(pendientes_all)}[/] "
                    f"([bold #FECF06]{len(iniciados)} iniciados retomarán donde quedaron[/])\n"
                    "• Garantía Forense: extrae 100% del texto PDF nativo y activa OCR automáticamente sobre cualquier imagen o página escaneada sin pérdida de datos.",
                    title="🚀 Inicio Automático de Transformación PDF + Auto-OCR",
                    border_style=THEME_TEAL,
                )
            )
            if is_tty and sys.platform == "win32" and not force_run:
                try:
                    import msvcrt

                    self.console.print(
                        "  [bold #29A99F]▶ Iniciando en 3 segundos...[/] "
                        "[dim](Presiona [bold white][Enter][/] para iniciar ya, o [bold yellow][M][/] para abrir solo el Menú)[/]"
                    )
                    deadline = time.time() + 3.0
                    while time.time() < deadline:
                        if msvcrt.kbhit():
                            ch = msvcrt.getwch()
                            if ch.lower() in ("m", "0", "\x1b"):
                                ir_menu = True
                                break
                            if ch in ("\r", "\n", " "):
                                break
                        time.sleep(0.08)
                except Exception:
                    pass

            if not ir_menu:
                self._convertir_todos_pendientes(modo="auto", auto_confirm=True)

        while True:
            try:
                opcion = self.mostrar_menu()
                self.despachar(opcion)
            except KeyboardInterrupt:
                self.console.print("\n[yellow]Operación cancelada por el usuario.[/]")
                break
            except Exception as exc:
                self.console.print(f"[bold red]Error en orquestador: {exc}[/]")

    def ejecutar(self) -> None:
        self.mostrar_banner()
        self.inicializar_hardware_y_modelos()
        self.mostrar_aviso_conversiones_pausadas()
        while True:
            try:
                opcion = self.mostrar_menu()
                self.despachar(opcion)
            except KeyboardInterrupt:
                self.console.print("\n[yellow]Operación cancelada por el usuario.[/]")
                break
            except Exception as exc:
                self.console.print(f"[bold red]Error en orquestador: {exc}[/]")


def main() -> None:
    if len(sys.argv) > 1:
        flag = sys.argv[1].lower()
        orq = JullBrainOrquestador()

        if flag in ("-h", "--help"):
            orq.mostrar_banner()
            orq.console.print(
                "  [bold #29A99F]Uso de orquestador_JullBrain.bat / orquestador.py:[/]\n"
                "    (sin argumentos)         Inicia Transformación PDF + Auto-OCR en Imágenes (sin pérdida)\n"
                "    --menu                   Abre directamente el menú interactivo completo [0-15]\n"
                "    --reanudar               Reanuda conversiones iniciadas/pausadas justo donde quedaron\n"
                "    --solo-texto             Convierte rápido PDFs digitales y Word (sin OCR)\n"
                "    --solo-ocr               Convierte imágenes y PDFs escaneados forzando OCR completo\n"
                "    --analizar-expediente    Analiza expediente judicial escaneado + Dictamen con SHA-256\n"
                "    --marcar-corruptos       Purga .md corruptos para reconversión limpia\n"
                "    --web                    Inicia la interfaz web OpenRAG Workspace (:8080/ui)\n"
                "    --audit                  Muestra la cadena forense HMAC-SHA256\n"
            )
            sys.exit(0)
        if flag == "--menu":
            orq.ejecutar()
            sys.exit(0)
        if flag == "--iniciar-pdf-auto":
            orq.ejecutar_inicio_pdf_auto(force_run="--yes" in sys.argv)
            sys.exit(0)
        if flag == "--web":
            orq._iniciar_workspace_web()
            sys.exit(0)
        if flag in ("--reanudar", "--resume"):
            orq.mostrar_banner()
            orq.inicializar_hardware_y_modelos()
            orq._reanudar_conversiones_iniciadas(auto_confirm="--yes" in sys.argv)
            sys.exit(0)
        if flag == "--solo-texto":
            orq.mostrar_banner()
            orq.inicializar_hardware_y_modelos()
            orq._convertir_todos_pendientes(modo="texto")
            sys.exit(0)
        if flag == "--solo-ocr":
            orq.mostrar_banner()
            orq.inicializar_hardware_y_modelos()
            orq._convertir_todos_pendientes(modo="ocr")
            sys.exit(0)
        if flag == "--marcar-corruptos":
            orq.mostrar_banner()
            orq.inicializar_hardware_y_modelos()
            orq._marcar_y_purgar_corruptos(auto_confirm="--yes" in sys.argv)
            sys.exit(0)
        if flag == "--analizar-expediente":
            orq.mostrar_banner()
            orq.inicializar_hardware_y_modelos()
            extra_args = [a for a in sys.argv[2:] if not a.startswith("--")]
            target_exp = extra_args[0] if extra_args else None
            auto_ocr = any(a in ("--yes", "--ocr", "--force-ocr") for a in sys.argv[2:])
            orq._analizar_expediente_judicial(target_arg=target_exp, auto_convert_ocr=auto_ocr)
            sys.exit(0)
        if flag == "--full":
            orq.mostrar_banner()
            orq.inicializar_hardware_y_modelos()
            orq._convertir_todos_pendientes(modo="auto")
            sys.exit(0)
        if flag == "--qa":
            orq.despachar("7")
            sys.exit(0)
        if flag == "--post":
            orq.despachar("9")
            sys.exit(0)
        if flag == "--embed":
            orq.despachar("8")
            sys.exit(0)
        if flag == "--test":
            orq.despachar("10")
            sys.exit(0)
        if flag == "--clean":
            orq.despachar("11")
            sys.exit(0)
        if flag == "--audit":
            orq._ver_audit_log()
            sys.exit(0)
        if flag == "--single-file" and len(sys.argv) > 2:
            orq.mostrar_banner()
            orq.inicializar_hardware_y_modelos()
            archivo = Path(sys.argv[2])
            if not archivo.exists() and (DATOS_BRUTOS_DIR / sys.argv[2]).exists():
                archivo = DATOS_BRUTOS_DIR / sys.argv[2]
            orq.convertir_archivo(archivo)
            sys.exit(0)

    JullBrainOrquestador().ejecutar()
