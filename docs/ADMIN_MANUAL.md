# Manual de Administración y Operaciones — JullBrain `v1.0.0`

> **Stack IA:** Exclusivamente **IBM** (`IBM Docling` CPU-Only · `IBM DPK` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2` · `IBM Granite Guardian 3.2/3.3` · `IBM OpenRAG`)
> **Agente de Ingeniería:** Exclusivamente **Google Antigravity**
> **Únicos 2 Entornos:** **1. Local (Windows CPU)** y **2. Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex` ARM64 con Podman)**

---

## 🏛️ 1. Operación Local en Windows (`orquestador_JullBrain.bat`)

Ejecuta con doble clic o desde terminal:
```cmd
orquestador_JullBrain.bat
```
Para abrir directamente el **OpenRAG Workspace** en `http://127.0.0.1:8080/ui`:
```cmd
orquestador_JullBrain.bat --web
```

### Aprovisionamiento y Sellado de Modelos IA Locales (`RAG/modelos_ia/`)
```powershell
.\docling_env\Scripts\python.exe convert_normativas.py --bootstrap-models
```

---

## ☁️ 2. Despliegue en Oracle Cloud Always Free Tier (`VM.Standard.A1.Flex`)

Única nube autorizada (`4 OCPUs ARM64`, `24 GB RAM`, **CPU-Only**), desplegada con **Podman Rootless**:
```bash
bash deploy_oracle.sh
```
Para activar el perfil completo de OpenRAG Server (`OpenSearch` + `Langflow`) dentro de los 24 GB RAM:
```bash
podman compose -f podman-compose.yml --profile openrag-full up -d
```
La configuración Free Tier se gestiona en [`oracle_config.json`](file:///c:/VS%20CODE/CODIGO/JullBrain/oracle_config.json).

---

## 🔐 3. Auditoría Forense `HMAC-SHA256` y Verificación QA

1. **Cadena de Custodia (`logs/audit_forensic.jsonl`):** Verificable vía `GET /api/v1/audit` o la pestaña **Auditoría** del Workspace `/ui`.
2. **Validación Canónica `.bat` y Suite QA Offline:**
```powershell
.\docling_env\Scripts\python.exe Idea-Principal\parser_header_canonico.py orquestador_JullBrain.bat
.\docling_env\Scripts\python.exe -m unittest discover tests -v
```

---

## 🛠️ 4. Troubleshooting Rápido (Local CPU & OCI Always Free)

- **Ollama desconectado en local:** Si el servicio Ollama no está escuchando en `http://localhost:11434`, el Workspace cambia automáticamente a modo *extractivo determinista offline* sin alucinar citas (`inference_mode: "extractive_offline"`). Para habilitar generación neuronal: `ollama pull granite3.3:8b` y `ollama pull ibm/granite3.2-guardian:5b`.
- **Bóveda `RAG/modelos_ia/` sin sellar o modificada:** Ejecuta `python convert_normativas.py --bootstrap-models` o consulta `GET /api/v1/security/vault` para regenerar/verificar `vault_manifest_sha256.json`.
- **Error ABI en `docling_env` Windows (`cp312` vs `cp314`):** Ejecuta `pymanager install 3.12` y `& "$env:LOCALAPPDATA\Python\pythoncore-3.12-64\python.exe" -m venv --upgrade docling_env` (ver [guía Docling](file:///c:/VS%20CODE/CODIGO/JullBrain/.AGENTS/skills/conversor-pdf-a-rag/references/docling-troubleshooting.md)).

> Índice completo de documentación: [`docs/README.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/README.md) · [`docs/UML_DIAGRAMS.md`](file:///c:/VS%20CODE/CODIGO/JullBrain/docs/UML_DIAGRAMS.md)
