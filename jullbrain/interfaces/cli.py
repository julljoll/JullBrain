"""
jullbrain/interfaces/cli.py — Orquestador Terminal TUI (Rich) 100% IBM CPU-Only
==============================================================================
Centro de Control Forense para JullBrain & UMIF:
- Perfilado automático de procesador CPU (sin GPU).
- Conversión segura con IBM Docling (CPU-Only) + IBM DPK + Validación Cruzada PyMuPDF.
- Embeddings con IBM Granite Embedding 311M Multilingual R2 (768d).
- Lanzamiento del Workspace Web IBM OpenRAG (`/ui` en puerto 8080).
- Visor en vivo de la cadena criptográfica `HMAC-SHA256` (`logs/audit_forensic.jsonl`).
"""

from __future__ import annotations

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
    DATOS_BRUTOS_DIR,
    INFORMACION_RAG_DIR,
    detect_runtime_env,
    ensure_rag_directories,
    get_server_port,
    load_pipeline_config,
)
from jullbrain.runtime import cleanup, cpu_profiler
from jullbrain.security.audit_logger import compute_file_sha256, default_audit_logger
from jullbrain.transforms.docling_converter import check_md_completeness, get_pdf_page_count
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
            f"[{THEME_TEAL}](Entorno: {self.entorno.upper()} | 100% IBM CPU-Only)[/][/]"
        )
        self.console.print(
            f"""
[{THEME_EMERALD}]   Laboratorio Móvil de IA Local e Informática Forense (Descongestión Judicial)
   Desarrollado por: [{THEME_TEAL}]Jull Ortiz — Abogado & Diseñador UX/UI LegalTech & Forense Digital[/]

   [{THEME_TEAL}]Stack IBM[/]    : IBM Docling (CPU-Only) + IBM DPK + Granite 3.3 + Granite Embedding R2 + Guardian 6D
   [{THEME_TEAL}]Workspace[/]    : IBM OpenRAG Cuadernos (Estilo AnythingLLM) -> http://127.0.0.1:8080/ui
   [{THEME_TEAL}]Despliegue[/]   : Local (Windows CPU) | Oracle Cloud Always Free Tier (VM.Standard.A1.Flex ARM64)
   [{THEME_TEAL}]Licencia[/]     : Apache 2.0 — Web Oficial: http://www.sha256.us/[/]
[bold {THEME_TEAL}]  =========================================================================================[/]\n"""
        )

    def mostrar_menu(self) -> str:
        """Muestra el menú de operaciones y solicita opción al usuario."""
        self.console.print(f"[bold {THEME_TEAL}]  SELECCIONE UNA OPCIÓN DEL CENTRO DE OPERACIONES JULLBRAIN:[/]\n")
        self.console.print(f"    [bold {THEME_EMERALD}][1][/] [white]Ver Estado del Núcleo ./RAG/ (Documentos Brutos vs Procesados)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][2][/] [white]Convertir UN Archivo Específico con IBM Docling CPU (Modo Seguro)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][3][/] [white]Convertir Todos los Archivos Pendientes (Secuencial CPU-Only)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][4][/] [white]Verificación QA de Integridad Cruzada (PDF vs Markdown)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][5][/] [white]Verificar / Generar Embeddings IBM Granite Multilingual R2 (768d)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][6][/] [white]Solo Post-Procesado Legal (IBM DPK + Legalizer + Frontmatter OKF)[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][7][/] [white]Ejecutar Suite Exhaustiva de QA Testing & Ciberseguridad Offline[/]")
        self.console.print(f"    [bold {THEME_EMERALD}][8][/] [white]Sellar Bóveda Local de Modelos IBM (RAG/modelos_ia) y Limpiar Caché[/]")
        self.console.print(f"    [bold {THEME_CERULEAN}][9][/] [white]Ver Registro Forense Criptográfico (logs/audit_forensic.jsonl)[/]")
        self.console.print(f"    [bold {THEME_TEAL}][10][/] [{THEME_TEAL}]Iniciar Interfaz Web OpenRAG Workspace (Cuadernos estilo AnythingLLM :8080/ui)[/]")
        self.console.print(f"    [bold {THEME_COBALT}][0][/] [dim white]Salir[/]\n")
        self.console.print(f"[bold {THEME_TEAL}]  =========================================================================================[/]")

        return Prompt.ask(
            f"  [bold {THEME_TEAL}]Ingrese el número de la opción deseada [0-10][/]",
            choices=[str(i) for i in range(11)],
            default="10",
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
        tabla.add_column("Estado de Conversión", justify="center", width=22)

        total_convertidos = 0
        total_incompletos = 0
        for item in archivos:
            if item["convertido"]:
                total_convertidos += 1
                estado_str = f"[bold {THEME_GREEN}]🟢 Ya convertido [OK][/]"
            elif item.get("incompleto"):
                total_incompletos += 1
                estado_str = "[bold dark_orange]🟠 Incompleto [Reconv][/]"
            else:
                estado_str = "[bold yellow]🔴 Pendiente [..][/]"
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
        if total_incompletos > 0:
            resumen.append(f"{total_incompletos} incompletos  |  ", style="bold dark_orange")
        resumen.append(f"{pendientes} pendientes\n", style="bold yellow" if pendientes > 0 else f"bold {THEME_GREEN}")
        self.console.print(resumen)
        return archivos

    def convertir_archivo(self, archivo: Path) -> bool:
        """Convierte un solo archivo verificando SHA-256 pre/post conversión."""
        if not archivo.exists():
            self.console.print(f"[bold red][ERROR] El archivo no existe: {archivo}[/]")
            return False

        self.console.print(f"\n[bold {THEME_TEAL}]─── Conversión Forense IBM Docling (CPU-Only): {archivo.name} ───[/]")
        sha_antes = compute_file_sha256(archivo)
        inicio = datetime.now()
        cmd = [sys.executable, str(BASE_DIR / "convert_normativas.py"), "--single-file", str(archivo)]
        resultado = subprocess.run(cmd, cwd=str(BASE_DIR))
        duracion = (datetime.now() - inicio).total_seconds()
        sha_despues = compute_file_sha256(archivo)
        integridad_ok = sha_antes == sha_despues

        default_audit_logger.log_event(
            event_type="DOCLING_CONVERSION",
            user_id="orquestador_local",
            document_sha256=sha_antes,
            action_details={
                "entorno": self.entorno,
                "docling_device": "cpu",
                "archivo": archivo.name,
                "sha256_pdf_antes": sha_antes,
                "sha256_pdf_despues": sha_despues,
                "integridad_pdf": "OK" if integridad_ok else "ALERTA_MODIFICACION",
                "exito_conversion": resultado.returncode == 0,
                "duracion_seg": round(duracion, 2),
            },
        )

        if not integridad_ok:
            self.console.print("[bold red]  [ALERTA FORENSE CRÍTICA] El archivo fuente fue alterado.[/]")
            return False
        if resultado.returncode == 0:
            self.console.print(f"  [bold {THEME_EMERALD}]✅ Conversión completada en {duracion:.2f}s (Espejo Documental OK).[/]\n")
            return True
        self.console.print(f"  [bold red]❌ Error en conversión (código {resultado.returncode}).[/]\n")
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
            self.convertir_archivo(seleccionado["file_path"])
        except ValueError:
            self.console.print("[bold red]Entrada no válida.[/]")

    def _convertir_todos_pendientes(self) -> None:
        pendientes = [a for a in self.escanear_archivos() if not a["convertido"]]
        if not pendientes:
            self.console.print(f"[bold {THEME_GREEN}]✅ No hay archivos pendientes.[/]\n")
            return
        if not Confirm.ask(f"Se detectaron [bold {THEME_TEAL}]{len(pendientes)}[/] pendientes. ¿Convertir en CPU secuencialmente?"):
            return

        exitos = fallos = 0
        with Progress(
            SpinnerColumn(),
            TextColumn(f"[bold {THEME_TEAL}]{{task.description}}"),
            BarColumn(),
            MofNCompleteColumn(),
            TimeRemainingColumn(),
            console=self.console,
        ) as progress:
            tarea = progress.add_task("Procesando documentos...", total=len(pendientes))
            for item in pendientes:
                progress.update(tarea, description=f"Procesando: [white]{item['nombre'][:35]}[/]")
                if self.convertir_archivo(item["file_path"]):
                    exitos += 1
                else:
                    fallos += 1
                progress.advance(tarea)
        self.console.print(f"\n[bold {THEME_EMERALD}]Proceso finalizado: {exitos} exitosos, {fallos} errores.[/]\n")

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
            self._convertir_todos_pendientes()
        elif opcion == "4":
            self._ejecutar_subproceso(
                [sys.executable, "-m", "jullbrain.transforms.validator", str(INFORMACION_RAG_DIR)],
                titulo="Verificación QA de Integridad Cruzada PDF vs MD",
            )
        elif opcion == "5":
            self._ejecutar_subproceso(
                [sys.executable, "-c", "import json; from jullbrain.granite.embedder import GraniteEmbedder; print(json.dumps(GraniteEmbedder().validate_model_health(), indent=2, ensure_ascii=False))"],
                titulo="Verificación IBM Granite Embedding 311M Multilingual R2 (768d CPU)",
            )
        elif opcion == "6":
            self._ejecutar_subproceso(
                [sys.executable, str(BASE_DIR / "convert_normativas.py"), "--post-process-only"],
                titulo="Post-Procesado Legal (IBM DPK + Legalizer + Frontmatter OKF)",
            )
        elif opcion == "7":
            self._ejecutar_subproceso(
                [sys.executable, "-m", "unittest", "discover", "tests", "-v"],
                titulo="Suite Exhaustiva de QA Testing & Ciberseguridad Offline",
            )
        elif opcion == "8":
            self._ejecutar_subproceso(
                [sys.executable, str(BASE_DIR / "convert_normativas.py"), "--bootstrap-models"],
                titulo="Sellado SHA-256 de Modelos IBM en RAG/modelos_ia",
            )
            pyc = cleanup.purge_pycache()
            cc = cleanup.purge_conversion_cache()
            self.console.print(f"[{THEME_EMERALD}][OK] Caché depurada: {pyc} __pycache__, {cc} artefactos temporales.[/]\n")
        elif opcion == "9":
            self._ver_audit_log(ultimas=25)
        elif opcion == "10":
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
        if flag == "--full":
            orq.mostrar_banner()
            orq.inicializar_hardware_y_modelos()
            orq._convertir_todos_pendientes()
            sys.exit(0)
        if flag == "--qa":
            orq.despachar("4")
            sys.exit(0)
        if flag == "--post":
            orq.despachar("6")
            sys.exit(0)
        if flag == "--embed":
            orq.despachar("5")
            sys.exit(0)
        if flag == "--test":
            orq.despachar("7")
            sys.exit(0)
        if flag == "--clean":
            orq.despachar("8")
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
