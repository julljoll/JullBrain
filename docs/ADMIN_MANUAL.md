# Manual de Administración y Operaciones — JullBrain `v1.0.0`

> **Stack IA:** Exclusivamente **IBM** (`IBM Docling` Auto GPU/CPU · `EasyOCR Español` · `IBM DPK` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2` · `IBM Granite Guardian 3.2/3.3` · `IBM OpenRAG`)
> **Agente de Ingeniería:** Exclusivamente **Google Antigravity**
> **Únicos 2 Entornos:** **1. Local (Windows / Linux — Auto GPU compatible / CPU)** y **2. Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 CPU con Podman)**

---

## 🏛️ 1. Operación Local (`orquestador_JullBrain.bat`)

```cmd
orquestador_JullBrain.bat
orquestador_JullBrain.bat --web
orquestador_JullBrain.bat --analizar-expediente [carpeta|archivo] [--ocr]
orquestador_JullBrain.bat --solo-texto | --solo-ocr | --marcar-corruptos
```

- **Autoconfiguración de hardware:** el paso `[1/4]` ejecuta `jullbrain.runtime.configuracion_hardware --emit-env`. Para forzar CPU: `set JULLBRAIN_FORCE_CPU=1`.
- **Inspección del perfil detectado:**
```powershell
.\docling_env\Scripts\python.exe -m jullbrain.runtime.configuracion_hardware --json
```

### Aprovisionamiento y Sellado de Modelos IA Locales (`RAG/modelos_ia/`)
```powershell
.\docling_env\Scripts\python.exe convert_normativas.py --bootstrap-models
```

---

## ☁️ 2. Despliegue en Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex`)

Única nube autorizada (`4 OCPUs ARM64`, `24 GB RAM`, CPU), desplegada con **Podman Rootless**:
```bash
bash deploy_oracle.sh
podman compose -f podman-compose.yml --profile openrag-full up -d   # opcional OpenSearch + Langflow
```
La configuración Free Tier se gestiona en [`oracle_config.json`](file:///c:/VS%20CODE/CODIGO/JullBrain/oracle_config.json).

---

## 🔐 3. Auditoría Forense y Verificación QA

1. **Cadena de Custodia (`logs/audit_forensic.jsonl`):** vía `GET /api/v1/audit`, pestaña **Auditoría** del Workspace u Opción `[12]`.
2. **Sellos de expediente:** `RAG/Informacion_docling_rag/**/<doc>.seal.sha256.json` y `RAG/dictamenes_preliminares/sello_forense_<expediente>.json`.
3. **Reencadenamiento con respaldo (solo si no hay eventos con firma inválida):**
```powershell
.\docling_env\Scripts\python.exe -c "from jullbrain.security.audit_logger import default_audit_logger; print(default_audit_logger.reseal_broken_chain_with_backup())"
```
4. **Validación canónica `.bat` y suite QA offline:**
```powershell
.\docling_env\Scripts\python.exe Idea-Principal\parser_header_canonico.py orquestador_JullBrain.bat
.\docling_env\Scripts\python.exe -m unittest tests.test_unit tests.test_qa_offline -v
```

---

## 🛠️ 4. Troubleshooting Rápido

- **Ollama desconectado:** el sistema cambia a modo *extractivo determinista offline* (`inference_mode: "extractive_offline"`). Para generación neuronal: `ollama pull granite3.3:8b` y `ollama pull ibm/granite3.2-guardian:5b`.
- **`EXPEDIENTE_RAW_TAMPERING_DETECTED` en Opción `[14]`:** el PDF en bruto cambió tras su análisis; restaure la copia original verificada (mismo `SHA-256` del acta) antes de reanalizar.
- **Bóveda `RAG/modelos_ia/` modificada:** `python convert_normativas.py --bootstrap-models` o `GET /api/v1/security/vault`.
- **`DLL load failed ... onnxruntime`:** RapidOCR conmuta automáticamente a `backend="torch"`; EasyOCR Español es el motor prioritario.
- **Error ABI en `docling_env` (`cp312` vs `cp314`):** `pymanager install 3.12` y recrear `docling_env` (ver [guía Docling](file:///c:/VS%20CODE/CODIGO/JullBrain/.agents/skills/conversor-pdf-a-rag/references/docling-troubleshooting.md)).

> Índice completo de documentación: [`docs/README.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/README.md) · [`docs/ARCHITECTURE.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/ARCHITECTURE.md)
