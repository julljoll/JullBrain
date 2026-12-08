@echo off
@REM ==============================================================================
@REM 🏛️ JULLBRAIN & UMIF - ENCABEZADO CANÓNICO ARCHIVO SCRIPT (.BAT)
@REM ==============================================================================
@REM Proyecto         : Jullbrain / UMIF (Unidad Móvil Informática Forense)
@REM Idea Principal   : Laboratorio Móvil con IA Local para análisis de expedientes judiciales,
@REM                    agilización de audiencias preliminares y descongestión judicial.
@REM Autor            : Jull Ortiz
@REM Rol Profesional  : Abogado - Diseñador UX/UI Especializado en LegalTech & Forense Digital
@REM Certificación UX : IBM Enterprise Design Thinking / IBM UX Design Professional
@REM Sitio Web        : http://www.sha256.us/
@REM Stack Tecnológico: IBM Docling (Auto GPU/CPU), IBM DPK, IBM Granite 3.3, Granite Embedding R2,
@REM                    IBM Granite Guardian (Ciberseguridad & Anti-Alucinaciones), IBM OpenRAG,
@REM                    Google OKF, Google Antigravity, Podman, Oracle Cloud Free Tier, SHA-256.
@REM Leyes Nacionales : Ley Delitos Informáticos (G.O. 37.313) | Ley Mensajes de Datos y Firmas (G.O. 37.072)
@REM                    Ley de Infogobierno (G.O. 40.274) | Decreto CENIF (G.O. 39.847) | Normativas SUSCERTE
@REM                    Manual Único de Cadena de Custodia (MP/CICPC 2017) | COPP | Código Penal
@REM Estándares Int.  : ISO/IEC 27001:2022 | ISO/IEC 27002:2022 | ISO/IEC 27037:2012 | ISO/IEC 27042:2015
@REM                    ISO/IEC 42001 | NIST AI RMF | UNE 197010:2015 | NIST SP 800-101 / 800-86 | ACPO v5 | RFC 3227 | SWGDE
@REM Licencia         : Apache 2.0
@REM ==============================================================================

chcp 65001 >nul 2>nul
cd /d "%~dp0"
title JullBrain ^& UMIF v1.0.0 - Centro de Control Legal-RAG (100%% IBM Auto GPU/CPU)

:: ── FASE 1: Inicio Directo en Consola Local [Elevacion UAC opcional solo con --admin] ──
if /i not "%~1"=="--admin" goto SKIP_ELEVATION
net session >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process cmd.exe -ArgumentList '/k \"\"%~f0\" ELEVATED\"' -Verb RunAs" 2>nul
    if not errorlevel 1 exit /b
    echo  [AVISO] Continuando en modo usuario estandar...
)
:SKIP_ELEVATION

:: ── FASE 2: Interfaz Gráfica (Colores ANSI y Arte ASCII JullBrain) ──
for /F "tokens=1,2 delims=#" %%a in ('"prompt #$H#$E# & echo on & for %%b in (1) do rem"') do set "ESC=%%b"
set "COLOR_H1=%ESC%[1;38;2;41;169;159m"
set "COLOR_TXT=%ESC%[1;38;2;40;168;114m"
set "COLOR_CYAN=%ESC%[1;38;2;40;138;168m"
set "COLOR_ERR=%ESC%[1;31m"
set "COLOR_RESET=%ESC%[0m"

echo %COLOR_H1%  =========================================================================================%COLOR_RESET%
echo %COLOR_H1%   ██╗██╗   ██╗██╗     ██╗     ██████╗ ██████╗  █████╗ ██╗███╗   ██╗%COLOR_RESET%
echo %COLOR_H1%   ██║██║   ██║██║     ██║     ██╔══██╗██╔══██╗██╔══██╗██║████╗  ██║%COLOR_RESET%
echo %COLOR_H1%   ██║██║   ██║██║     ██║     ██████╔╝██████╔╝███████║██║██╔██╗ ██║%COLOR_RESET%
echo %COLOR_H1%   ██║██║   ██║██║     ██║     ██╔══██╗██╔══██╗██╔══██║██║██║╚██╗██║%COLOR_RESET%
echo %COLOR_H1%   ╚█████╔╝╚██████╔╝███████╗███████╗██████╔╝██║  ██║██║  ██║██║██║ ╚████║%COLOR_RESET%
echo %COLOR_H1%    ╚════╝  ╚═════╝ ╚══════╝╚══════╝╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝╚═╝  ╚═══╝%COLOR_RESET%
echo %COLOR_H1%  =========================================================================================%COLOR_RESET%
echo %COLOR_TXT%   JullBrain ^& UMIF v1.0.0 - Pipeline Forense Legal-RAG [IBM Docling Auto GPU/CPU + IBM OpenRAG]%COLOR_RESET%
echo %COLOR_CYAN%   Entorno Local Auto GPU/CPU ^| Boveda IA en .\RAG\modelos_ia ^| Workspace en http://127.0.0.1:8080/ui%COLOR_RESET%
echo %COLOR_TXT%   Modo Activo: Transformacion PDF Directa + Auto-OCR Espanol al detectar Imagenes [Sin Perdida]%COLOR_RESET%
echo %COLOR_CYAN%   Controles: [P] Pausar ^| [R] Reanudar ^| [G] Guardar pausa y salir ^| Modos: --menu ^| --reanudar ^| --web%COLOR_RESET%
echo %COLOR_H1%  =========================================================================================%COLOR_RESET%

:: ── FASE 3: Detección y Autoconfiguración Adaptativa de Hardware (jullbrain/runtime/configuracion_hardware.py) ──
echo.
echo %COLOR_CYAN%  [1/4] [██████░░░░░░░░░░░░░░░░░░]  25%% - Probando Hardware del dispositivo [Auto GPU compatible / CPU]...%COLOR_RESET%

set /a "DOCLING_THREADS=%NUMBER_OF_PROCESSORS%-1"
if %DOCLING_THREADS% LSS 2 set "DOCLING_THREADS=2"
if %DOCLING_THREADS% GTR 8 set "DOCLING_THREADS=8"

set "JULLBRAIN_ENV=local"
set "JULLBRAIN_PORT=8080"
set "JULLBRAIN_DEVICE=cpu"
set "JULLBRAIN_USE_GPU=0"
set "JULLBRAIN_HW_MODE=CPU (Fallback)"
set "OMP_NUM_THREADS=%DOCLING_THREADS%"
set "MKL_NUM_THREADS=%DOCLING_THREADS%"
set "OPENBLAS_NUM_THREADS=%DOCLING_THREADS%"
set "TORCH_NUM_THREADS=%DOCLING_THREADS%"
set "DOCLING_NUM_THREADS=%DOCLING_THREADS%"
set "JULLBRAIN_HW_PROFILE=estandar"
set "JULLBRAIN_BATCH_PAGES=15"
set "JULLBRAIN_HW_CPU=%PROCESSOR_IDENTIFIER%"
set "JULLBRAIN_HW_RAM=Pendiente de deteccion Python"
set "JULLBRAIN_HW_GPU=Probando compatibilidad GPU..."

if not exist "logs" mkdir "logs"
if exist "docling_env\Scripts\python.exe" (
    "docling_env\Scripts\python.exe" -m jullbrain.runtime.configuracion_hardware --emit-env > "logs\.hw_env.tmp" 2>nul
    if exist "logs\.hw_env.tmp" (
        for /f "usebackq tokens=1,* delims==" %%a in ("logs\.hw_env.tmp") do (
            set "%%a=%%b"
        )
        del /q "logs\.hw_env.tmp" >nul 2>nul
    )
)

echo         Perfil Hardware  : %JULLBRAIN_HW_PROFILE% [%PROCESSOR_ARCHITECTURE%]
echo         Modo Aceleracion : %JULLBRAIN_HW_MODE% [Dispositivo IA: %JULLBRAIN_DEVICE%]
echo         Procesador CPU   : %JULLBRAIN_HW_CPU%
echo         Hilos / Lote     : %NUMBER_OF_PROCESSORS% nucleos detectados -^> %DOCLING_NUM_THREADS% hilos / lote %JULLBRAIN_BATCH_PAGES% pags
echo         Memoria RAM      : %JULLBRAIN_HW_RAM%
echo         GPU Detectada    : %JULLBRAIN_HW_GPU%

:: Variables de Ciberseguridad IBM y Bóveda Local Air-Gapped en RAG\modelos_ia
set "HF_HUB_DISABLE_TELEMETRY=1"
set "HF_HUB_DISABLE_XET_STORAGE=1"
set "DO_NOT_TRACK=1"
set "ANONYMIZED_TELEMETRY=False"
set "JULLBRAIN_MODEL_VAULT=%~dp0RAG\modelos_ia"
set "HF_HOME=%~dp0RAG\modelos_ia\huggingface"
set "SENTENCE_TRANSFORMERS_HOME=%~dp0RAG\modelos_ia\granite_embeddings"
set "DOCLING_ARTIFACTS_PATH=%~dp0RAG\modelos_ia\docling"
set "TORCH_HOME=%~dp0RAG\modelos_ia\torch"
set "OLLAMA_MODELS=%~dp0RAG\modelos_ia\ollama"

if not exist "RAG\datos_brutos" mkdir "RAG\datos_brutos"
if not exist "RAG\Informacion_docling_rag" mkdir "RAG\Informacion_docling_rag"
if not exist "RAG\normativas_chunks" mkdir "RAG\normativas_chunks"
if not exist "RAG\modelos_ia\docling" mkdir "RAG\modelos_ia\docling"
if not exist "RAG\modelos_ia\granite_embeddings" mkdir "RAG\modelos_ia\granite_embeddings"
if not exist "RAG\modelos_ia\granite_llm" mkdir "RAG\modelos_ia\granite_llm"
if not exist "RAG\modelos_ia\granite_guardian" mkdir "RAG\modelos_ia\granite_guardian"
if not exist "RAG\modelos_ia\huggingface" mkdir "RAG\modelos_ia\huggingface"
if not exist "RAG\modelos_ia\torch" mkdir "RAG\modelos_ia\torch"
if not exist "RAG\modelos_ia\ollama" mkdir "RAG\modelos_ia\ollama"
if not exist "RAG\notebooks_db" mkdir "RAG\notebooks_db"
if not exist "RAG\lightrag_db" mkdir "RAG\lightrag_db"
if not exist "RAG\dictamenes_preliminares" mkdir "RAG\dictamenes_preliminares"
if not exist "RAG\modelos_ia\easyocr" mkdir "RAG\modelos_ia\easyocr"
if not exist "logs" mkdir "logs"

:: Localizar el interprete Python compatible [3.12 prioritario para ruedas binarias Docling/NumPy, fallback 3.14]
set "SYS_PYTHON="
if exist "%LOCALAPPDATA%\Python\pythoncore-3.12-64\python.exe" set "SYS_PYTHON=%LOCALAPPDATA%\Python\pythoncore-3.12-64\python.exe"
if not defined SYS_PYTHON if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "SYS_PYTHON=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if defined SYS_PYTHON goto PYTHON_DETECTED
for /f "delims=" %%p in ('where python 2^>nul') do (
    echo "%%p" | findstr /i "WindowsApps" >nul
    if errorlevel 1 (
        set "SYS_PYTHON=%%p"
        goto PYTHON_DETECTED
    )
)
:PYTHON_DETECTED

echo %COLOR_CYAN%  [2/4] [████████████░░░░░░░░░░░░]  50%% - Verificando entorno virtual 'docling_env'...%COLOR_RESET%
set "VENV_VALID=0"
if exist "docling_env\Scripts\python.exe" (
    "docling_env\Scripts\python.exe" -c "import sys; print('        Python Venv activo:', sys.version.split()[0])" 2>nul
    if not errorlevel 1 set "VENV_VALID=1"
)

if "%VENV_VALID%"=="0" (
    if "%SYS_PYTHON%"=="" (
        echo %COLOR_ERR%  [ERROR] No se encontro Python 3.12-3.14 instalado en el sistema.%COLOR_RESET%
        echo           Ejecute: pymanager install 3.14  o instale Python desde https://www.python.org/
        pause
        exit /b 1
    )
    echo %COLOR_H1%        Actualizando/creando entorno virtual 'docling_env' con: "%SYS_PYTHON%"...%COLOR_RESET%
    if exist "docling_env" rmdir /s /q "docling_env"
    "%SYS_PYTHON%" -m venv docling_env
    if errorlevel 1 (
        echo %COLOR_ERR%  [ERROR] Fallo al crear el entorno virtual docling_env.%COLOR_RESET%
        pause
        exit /b 1
    )
)

call "docling_env\Scripts\activate.bat"
chcp 65001 >nul 2>nul

:: Si docling_env fue recien creado, aplicar ahora la autoconfiguracion de hardware
if "%VENV_VALID%"=="0" (
    "docling_env\Scripts\python.exe" -m jullbrain.runtime.configuracion_hardware --emit-env > "logs\.hw_env.tmp" 2>nul
    if exist "logs\.hw_env.tmp" (
        for /f "usebackq tokens=1,* delims==" %%a in ("logs\.hw_env.tmp") do (
            set "%%a=%%b"
        )
        del /q "logs\.hw_env.tmp" >nul 2>nul
    )
)

:: ── FASE 4: Verificación Rápida de Dependencias IBM y Ejecución ──
echo %COLOR_CYAN%  [3/4] [██████████████████░░░░░░]  75%% - Verificando dependencias IBM Docling, EasyOCR, Granite y OpenRAG Workspace...%COLOR_RESET%
"docling_env\Scripts\python.exe" -c "import importlib.util as u, sys; req=('docling','rich','pypdf','yaml','fastapi'); ok=all(u.find_spec(m) for m in req) and bool(u.find_spec('pymupdf') or u.find_spec('fitz')); sys.exit(0 if ok else 1)" 2>nul
if errorlevel 1 (
    echo %COLOR_H1%        Descargando e instalando paquetes desde requirements.txt...%COLOR_RESET%
    "docling_env\Scripts\python.exe" -m pip install --upgrade pip
    "docling_env\Scripts\python.exe" -m pip install -r requirements.txt
)

echo %COLOR_CYAN%  [4/4] [████████████████████████] 100%% - Iniciando Transformacion PDF + Auto-OCR Inteligente JullBrain v1.0.0...%COLOR_RESET%
echo.
if "%~1"=="" (
    "docling_env\Scripts\python.exe" orquestador.py --iniciar-pdf-auto
) else if /i "%~1"=="ELEVATED" (
    "docling_env\Scripts\python.exe" orquestador.py
) else if /i "%~1"=="--admin" (
    "docling_env\Scripts\python.exe" orquestador.py --iniciar-pdf-auto
) else (
    "docling_env\Scripts\python.exe" orquestador.py %*
)
set "JB_EXIT=%errorlevel%"
if not "%JB_EXIT%"=="0" (
    echo.
    echo %COLOR_ERR%  [!] El proceso finalizo con codigo %JB_EXIT%. Revise los mensajes anteriores.%COLOR_RESET%
    pause
)
exit /b %JB_EXIT%
