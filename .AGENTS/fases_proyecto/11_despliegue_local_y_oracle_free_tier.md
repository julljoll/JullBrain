# Fase 11 — Despliegue Exclusivo: Local (Auto GPU compatible / CPU) y Oracle Cloud Always Free Tier (`v1.0.0`)

## 1. Rol responsable
**R2 — Desarrollador/a Python, Podman Rootless & Oracle Cloud Always Free Tier**.

## 2. Propósito
Aprovisionar **JullBrain & UMIF `v1.0.0`** (`IBM Docling Auto GPU/CPU` + `EasyOCR Español` + `IBM DPK` + `IBM Granite 3.3` + `Granite Embedding 311M Multilingual R2` + `IBM Granite Guardian 6D` + **IBM OpenRAG Workspace `/ui`**) exclusivamente en los **2 únicos entornos autorizados**:
1. **Entorno Local (Windows / Linux 64-bit, Auto GPU compatible / CPU):** vía [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat) y [`configuracion_hardware.py`](file:///c:/VS%20CODE/CODIGO/JullBrain/jullbrain/runtime/configuracion_hardware.py).
2. **Nube (Oracle Cloud Infrastructure Always Free Tier):** instancia gratuita `VM.Standard.A1.Flex` (`4 OCPUs ARM64`, `24 GB RAM`, CPU) en **Podman Rootless**.

## 3. Entradas
- Núcleo `RAG/` (`datos_brutos/`, `Informacion_docling_rag/`, `normativas_chunks/`, `modelos_ia/`, `notebooks_db/`, `lightrag_db/`, `dictamenes_preliminares/`).
- [`Containerfile`](file:///c:/VS%20CODE/CODIGO/JullBrain/Containerfile), [`podman-compose.yml`](file:///c:/VS%20CODE/CODIGO/JullBrain/podman-compose.yml), [`deploy_oracle.sh`](file:///c:/VS%20CODE/CODIGO/JullBrain/deploy_oracle.sh) y [`oracle_config.json`](file:///c:/VS%20CODE/CODIGO/JullBrain/oracle_config.json).

## 4. Salidas
- **Local:** Consola TUI Rich (`[0–14]`, incluida Opción `[14]` de expedientes escaneados) y servidor Zero-Trust FastAPI + **OpenRAG Workspace** en `http://127.0.0.1:8080/ui`.
- **OCI Free Tier:** Contenedores rootless `jullbrain-core` (`mem_limit: 6g`) y `jullbrain-ollama` (`mem_limit: 14g`), más perfil opcional `--profile openrag-full` (`jullbrain-opensearch` 1.5 GB + `jullbrain-langflow` 2 GB) ajustado a 24 GB RAM.
- Bóveda `RAG/modelos_ia/` sellada con `SHA-256` (`vault_manifest_sha256.json`).

## 5. Dependencias tecnológicas
- Local: Windows 10/11 64-bit, Python `3.12–3.14` (`docling_env`), autoconfiguración adaptativa `CUDA`/`MPS`/`CPU` (`requirements.txt`).
- OCI Free Tier: Oracle Linux 9 / Ubuntu 24.04 LTS (ARM64), Podman 4.x/5.x Rootless, `podman-compose`, `requirements_oracle.txt`.

## 6. Reglas obligatorias
1. **Hardware Adaptativo en Local y Free Tier en OCI:** en Local usa GPU compatible si existe o CPU como fallback (`JULLBRAIN_FORCE_CPU=1` opcional); en OCI Free Tier usa exclusivamente `VM.Standard.A1.Flex` ARM64 CPU (prohibido `VM.GPU.A10.1`).
2. **Modelos IA locales en `RAG/modelos_ia/`:** todos los pesos residen en el volumen local con `HF_HUB_DISABLE_TELEMETRY=1`, `DO_NOT_TRACK=1` y `trust_remote_code=False`.
3. **Podman Rootless:** ejecución sin privilegios root (`--security-opt=no-new-privileges`, `--userns=keep-id`).

## 7. Comandos de Referencia

```cmd
:: Entorno 1: Local Windows Auto GPU/CPU
orquestador_JullBrain.bat
orquestador_JullBrain.bat --analizar-expediente
orquestador_JullBrain.bat --web
```

```bash
# Entorno 2: Oracle Cloud Always Free Tier (VM.Standard.A1.Flex 4 OCPUs / 24 GB RAM)
bash deploy_oracle.sh

# Opcional: levantar OpenRAG Server completo (OpenSearch + Langflow) en OCI Free Tier
podman compose -f podman-compose.yml --profile openrag-full up -d
```

## 8. Criterios de aceptación
- [x] `orquestador_JullBrain.bat` ejecuta `configuracion_hardware.py --emit-env`, define `JULLBRAIN_PORT=8080` y aprueba `parser_header_canonico.py`.
- [x] `oracle_config.json` define únicamente `always_free_arm64` (`gpu_disabled: true`).
- [x] `podman-compose.yml` respeta el presupuesto máximo de 24 GB RAM en OCI Free Tier.
