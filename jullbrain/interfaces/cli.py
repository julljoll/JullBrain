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

import shutil
import subprocess
import sys
from datetime import datetime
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
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn, TimeRemainingColumn
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from jullbrain.config import (
    BASE_DIR,
    CACHE_DIR,
    CHUNKS_DIR,
    DATOS_BRUTOS_DIR,
    INFORMACION_RAG_DIR,
    MANIFEST_PATH,
    detect_runtime_env,
    ensure_rag_directories,
    get_server_port,
    load_pipeline_config,
)
from jullbrain.runtime import cleanup, cpu_profiler
from jullbrain.security.audit_logger import compute_file_sha256, default_audit_logger
from jullbrain.transforms.docling_converter import (
    CONVERSION_CANCELLED_EXIT_CODE,
    IMAGE_EXTENSIONS,
    check_md_completeness,
    detect_pdf_needs_ocr,
    get_pdf_page_count,
)
from jullbrain.transforms.metadata_extractor import load_manifest, save_manifest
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
        self.console.print(f"[bold {THEME_TEAL}]  SELECCIONE UNA OPCIÓN DEL CENTRO DE OPERACIONES JULLBRAIN:[/]\n")
        self.console.print(f"    [bold {THEME_EMERALD}][1][/] [white]Ver Estado del Núcleo ./RAG/ (Convertidos OK vs No Convertidos / Corruptos)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][2][/] [white]Convertir UN Archivo Específico (Elegir: Auto / PDF Texto / OCR Imágenes)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][3][/] [white]Convertir SOLO PDFs de Texto / Word Pendientes (Sin OCR — Máxima Velocidad)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][4][/] [white]Convertir SOLO Imágenes y PDFs Escaneados (Con OCR Auto GPU/CPU)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][5][/] [white]Convertir TODOS los Pendientes / Corruptos (Modo Automático Inteligente)[/]")
        self.console.print(f"    [bold red][6][/] [white]Marcar y Restablecer Archivos Corruptos / con Errores como No Convertidos[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][7][/] [white]Verificación QA de Integridad Cruzada (PDF vs Markdown)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][8][/] [white]Verificar / Generar Embeddings IBM Granite Multilingual R2 (768d)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][9][/] [white]Solo Post-Procesado Legal (IBM DPK + Legalizer + Frontmatter OKF)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][10][/] [white]Ejecutar Suite Exhaustiva de QA Testing & Ciberseguridad Offline[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][11][/] [white]Sellar Bóveda Local de Modelos IBM (RAG/modelos_ia) y Limpiar Caché[/]")
        self.console.print(f"    [bold {THEME_CERULEAN}][12][/] [white]Ver Registro Forense Criptográfico (logs/audit_forensic.jsonl)[/]")
        self.console.print(f"    [bold {THEME_TEAL}][13][/] [{THEME_TEAL}]Iniciar Interfaz Web OpenRAG Workspace (Cuadernos estilo AnythingLLM :8080/ui)[/]")
        self.console.print(f"    [bold {THEME_COBALT}][0][/] [dim white]Salir[/]\n")
        self.console.print(f"[bold {THEME_TEAL}]  =========================================================================================[/]")

        return Prompt.ask(
            f"  [bold {THEME_TEAL}]Ingrese el número de la opción deseada [0-13][/]",
            choices=[str(i) for i in range(14)],
            default="13",
        )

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
        resultados: List[Dict[str, Any]] = []
        for idx, file_path in enumerate(encontrados, start=1):
            try:
                rel_path = file_path.relative_to(DATOS_BRUTOS_DIR)
            except ValueError:
                rel_path = Path(file_path.name)
            categoria = rel_path.parent.name if rel_path.parent.name else "Raíz"
            md_path = INFORMACION_RAG_DIR / rel_path.with_suffix(".md")
            tipo = "PDF" if file_path.suffix.lower() == ".pdf" else ("Word" if file_path.suffix.lower() in (".doc", ".docx") else "Imagen")
            paginas = get_pdf_page_count(file_path)
            comp = check_md_completeness(file_path, md_path, total_pages=paginas if isinstance(paginas, int) else None)
            resultados.append({
                "indice": idx,
                "file_path": file_path,
                "rel_path": rel_path,
                "categoria": categoria,
                "nombre": file_path.name,
                "tipo": tipo,
                "paginas": paginas,
                "md_path": md_path,
                "convertido": bool(comp.get("complete", False)),
                "incompleto": bool(comp.get("exists", False) and not comp.get("complete", False)),
                "estado_detalle": comp.get("reason", ""),
            })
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
        tabla.add_column("Estado de Conversión", justify="center", width=28)

        total_convertidos = 0
        corruptos: List[Dict[str, Any]] = []
        for item in archivos:
            if item["convertido"]:
                total_convertidos += 1
                estado_str = f"[bold {THEME_GREEN}]🟢 Convertido [OK][/]"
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
        if corruptos:
            resumen.append(f"{len(corruptos)} corruptos/error (No convertidos)  |  ", style="bold red")
        resumen.append(f"{pendientes} pendientes totales\n", style="bold yellow" if pendientes > 0 else f"bold {THEME_GREEN}")
        self.console.print(resumen)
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
            "ocr": f"OCR Imágenes / Escaneados ({dev_activo})",
            "auto": f"Automático Inteligente ({dev_activo})",
        }.get(modo, f"Automático ({dev_activo})")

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
            self.console.print(
                f"  [bold yellow]⏹ Conversión cancelada por el usuario tras {duracion:.1f}s. "
                "Progreso parcial guardado en .conversion_cache/ (vuelve a ejecutar para reanudar).[/]\n"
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

        etiqueta = {
            "texto": "SOLO PDF Texto / Word (Sin OCR — Máxima Velocidad)",
            "ocr": "SOLO Imágenes y PDFs Escaneados (Con OCR Auto GPU/CPU)",
            "auto": "TODOS los Pendientes / Corruptos (Automático)",
        }.get(modo, modo)

        corruptos_en_cola = sum(1 for a in pendientes if a.get("incompleto"))
        extra_corr = f" (incluye {corruptos_en_cola} corruptos marcados para reconversión)" if corruptos_en_cola else ""
        if not auto_confirm:
            if not Confirm.ask(
                f"Modo [bold {THEME_CERULEAN}]{etiqueta}[/]: se procesarán [bold {THEME_TEAL}]{len(pendientes)}[/] archivos{extra_corr}. ¿Continuar?"
            ):
                return

        total = len(pendientes)
        exitos = fallos = 0
        inicio_lote = datetime.now()
        cancelado_lote = False

        self.console.print(
            f"\n  [bold {THEME_CERULEAN}]Controles durante la conversión: "
            f"[bold cyan][P][/] Pausar  |  [bold green][R][/] Reanudar  |  [bold red][C][/] Cancelar y guardar progreso[/]\n"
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
            self.console.print(
                f"  [dim]Archivo {idx}/{total}: {item['nombre']} ({item['paginas']} págs) | Modo: {modo.upper()}[/]"
            )

            if self.convertir_archivo(item["file_path"], modo=modo):
                exitos += 1
            elif self._last_conversion_cancelled:
                cancelado_lote = True
                break
            else:
                fallos += 1

        total_tiempo = self._format_duration((datetime.now() - inicio_lote).total_seconds())
        if cancelado_lote:
            restantes = total - exitos - fallos
            self.console.print(
                f"\n[bold yellow]⏹ Lote pausado/cancelado tras {total_tiempo}: "
                f"{exitos} exitosos, {fallos} errores, {restantes} pendientes. "
                "Vuelve a ejecutar esta opción para reanudar exactamente donde quedó.[/]\n"
            )
        else:
            self.console.print(
                f"\n[bold {THEME_EMERALD}]✅ Proceso finalizado en {total_tiempo}: "
                f"{exitos} exitosos, {fallos} errores.[/]\n"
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
            cache_dir = CACHE_DIR / item["file_path"].stem.strip()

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
            label = act.get("archivo") or act.get("document_id") or e.get("event_type", "EVENT")
            sig = str(e.get("hmac_sha256", ""))
            tabla.add_row(ts, f"{e.get('event_type')}: {label}"[:48], (sig[:14] + "...") if sig else "N/A", str(e.get("actor", ""))[:18])

        self.console.print(tabla)
        self.console.print(
            f"Integridad de cadena: [bold {THEME_GREEN if integrity['valid'] else 'red'}]{integrity['status']}[/] "
            f"(Total eventos: {integrity['total_events']})\n"
        )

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
                titulo="Verificación IBM Granite Embedding 311M Multilingual R2 (768d CPU)",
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
            cc = cleanup.purge_conversion_cache()
            self.console.print(f"[{THEME_EMERALD}][OK] Caché depurada: {pyc} __pycache__, {cc} artefactos temporales.[/]\n")
        elif opcion == "12":
            self._ver_audit_log(ultimas=25)
        elif opcion == "13":
            self._iniciar_workspace_web()
        elif opcion == "0":
            self.console.print(f"[bold {THEME_EMERALD}]  Sesión de JullBrain finalizada de forma segura.[/]")
            sys.exit(0)

    def ejecutar(self) -> None:
        self.mostrar_banner()
        self.inicializar_hardware_y_modelos()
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

        if flag == "--web":
            orq._iniciar_workspace_web()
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
