# Diagramas UML y de Arquitectura — JullBrain & UMIF `v1.0.0` (100% IBM · Auto GPU/CPU)

---

## 📐 1. Pipeline de Ingesta Forense, IBM DPK y OpenRAG Workspace

```mermaid
flowchart TD
    HW["configuracion_hardware.py - Prueba real CUDA/MPS o fallback CPU"] --> C
    A["PDF / DOCX / Imagen en RAG/datos_brutos/"] --> B["Magic Bytes + SHA-256 fuente ANTES de Docling"]
    B --> C["IBM Docling Auto GPU/CPU + EasyOCR es / RapidOCR torch"]
    V["Boveda Local SHA-256 RAG/modelos_ia/"] --> C
    C --> X{"SHA-256 fuente DESPUES == ANTES?"}
    X -->|"No"| Z["RAW_SOURCE_ALTERED_DURING_DOCLING - CRITICAL + Abortar"]
    X -->|"Si"| D["IBMDataPrepPipeline - legalizer + metadata + chunker + validator + guardian"]
    D --> E["Doble Validacion Cruzada PDF vs MD PyMuPDF"]
    E --> F["Informacion_docling_rag/*.md + *.json + *.seal.sha256.json"]
    D --> G["Chunks chunk_sha256 + Granite Embedding R2 768d"]
    V --> G
    G --> H["normativas_chunks/ + Cuadernos notebooks_db/"]
    H --> I["OpenRAGAdapter - BM25 + Coseno + RRF + Reranker de vigencia"]

    J["Operador Juridico - Opcion 14, CLI o Workspace /ui"] --> K["Consulta en Cuaderno SHA-256"]
    K --> L["Granite Guardian 6D Pre-Inferencia"]
    L -->|"Seguro"| I
    L -->|"Bloqueado"| M["Semaforo Rojo + Registro HMAC-SHA256"]
    I --> N{"Evidencia Encontrada?"}
    N -->|"Si"| O["Granite 3.3 8B T=0.0 seed=42 o Extractivo Multi-fuente"]
    N -->|"No"| P["Semaforo Ambar - Abstencion Obligatoria"]
    O --> Q["verify_groundedness articulos 1-9.999"]
    Q --> R["Semaforo Verde + Dictamen Preliminar firmado en dictamenes_preliminares/"]
```

---

## ⚖️ 2. Secuencia de la Opción `[14]` — Expediente Judicial Escaneado

```mermaid
sequenceDiagram
    autonumber
    actor Analista as Juez / Fiscal / Perito
    participant CLI as Opcion 14 (cli.py)
    participant DC as Docling + EasyOCR (docling_converter.py)
    participant SEAL as verificar_y_sellar_expediente_parseado
    participant OR as OpenRAGAdapter + Granite 3.3
    participant GG as Granite Guardian 6D
    participant AL as AuditLogger (HMAC-SHA256)

    Analista->>CLI: Selecciona expediente (carpeta / PDF escaneado)
    CLI->>CLI: Magic bytes + SHA-256 fuente bruta (pre-sesion)
    CLI->>DC: convertir_archivo(modo="ocr") --force-ocr
    DC->>DC: SHA-256 antes / OCR espanol / SHA-256 despues
    DC->>AL: FORENSIC_PARSE_SEAL_CREATED + doc.seal.sha256.json
    CLI->>SEAL: Compara SHA-256 actual vs pre-sesion y vs hash sellado en MD
    alt Fuente bruta inmutable
        SEAL->>AL: EXPEDIENTE_PARSED_SECURITY_SEAL (hash_seguridad_expediente_sha256)
        CLI->>OR: query_notebook(cuaderno, consulta)
        OR->>GG: audit_rag_response
        GG-->>OR: GROUNDED_OK / ABSTENTION_VERIFIED
        OR->>AL: QUERY_RAG (chain_of_custody)
        CLI->>AL: PRELIMINARY_OPINION_EXPORTED (dictamen .md + .json)
        CLI-->>Analista: Dictamen Preliminar + Sello de Custodia
    else PDF bruto alterado tras Docling
        SEAL->>AL: EXPEDIENTE_RAW_TAMPERING_DETECTED (CRITICAL)
        CLI-->>Analista: Pieza RECHAZADA - Dictamen bloqueado
    end
```

---

## 🏛️ 3. Secuencia de Cuaderno Estilo AnythingLLM (`/ui`) y Custodia `HMAC-SHA256`

```mermaid
sequenceDiagram
    autonumber
    actor Operador as Juez / Fiscal / Perito
    participant UI as OpenRAG Workspace (/ui :8080)
    participant API as FastAPI Zero-Trust (api.py)
    participant NM as NotebookManager (SHA-256)
    participant OR as OpenRAGAdapter + Granite 3.3
    participant GG as GraniteGuardianGuardrail (6D)
    participant AL as AuditLogger (HMAC-SHA256)

    Operador->>UI: Abre cuaderno, elige filtro de vigencia y consulta
    UI->>API: POST /api/v1/query (vigencia_filter)
    API->>GG: evaluate_prompt(user_message)
    alt Prompt Seguro
        API->>OR: query_notebook(notebook_id, query, filtros)
        OR->>OR: hybrid_search + Granite 3.3 (T=0.0)
        OR->>GG: audit_rag_response(query, chunks, answer)
        GG-->>OR: Semaforo Verde o Ambar
        OR->>AL: log_event("QUERY_RAG", hmac_sha256)
        API->>NM: append_chat_turn(notebook_id, turn)
        API-->>UI: Respuesta + Citas + chain_of_custody
        Operador->>UI: Exportar Dictamen (.md)
        UI->>API: POST /api/v1/dictamenes/export
        API->>AL: PRELIMINARY_OPINION_EXPORTED
    else Prompt Bloqueado (Injection / HAP)
        GG-->>API: is_safe = false
        API->>AL: log_event("QUERY_BLOCKED_GUARDIAN")
        API-->>UI: Semaforo Rojo (GUARDIAN_BLOCKED)
    end
```

---

## ☁️ 4. Topología de los 2 Únicos Entornos Soportados

```mermaid
flowchart LR
    subgraph Local["Entorno 1: Local Windows / Linux - Auto GPU compatible / CPU"]
        L1["orquestador_JullBrain.bat + configuracion_hardware.py"] --> L2["docling_env Python 3.12-3.14"]
        L2 --> L3["jullbrain/ + :8080/ui + RAG/modelos_ia/"]
    end

    subgraph OCI["Entorno 2: Oracle Cloud Always Free Tier - VM.Standard.A1.Flex ARM64 CPU"]
        O1["deploy_oracle.sh - 4 OCPUs ARM64, 24 GB RAM"] --> O2["Podman Rootless - podman-compose.yml"]
        O2 --> O3["jullbrain-core 6 GB + jullbrain-ollama 14 GB"]
        O2 -. "Perfil opcional openrag-full" .-> O4["OpenSearch 1.5 GB + Langflow 2 GB"]
    end
```
