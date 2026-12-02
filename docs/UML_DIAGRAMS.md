# Diagramas UML y de Arquitectura — JullBrain & UMIF `v0.4.0` (100% IBM · CPU-Only)

---

## 📐 1. Pipeline de Ingesta CPU-Only, IBM DPK y OpenRAG Workspace

```mermaid
flowchart TD
    A["PDF / DOCX en RAG/datos_brutos/"] --> B["Validacion Magic Bytes %PDF- + SHA-256 (audit_logger.py)"]
    B --> C["IBM Docling CPU-Only (cpu_profiler.py + detect_pdf_needs_ocr)"]
    V["Boveda Local SHA-256 (RAG/modelos_ia/)"] --> C
    C --> D["IBMDataPrepPipeline (legalizer + metadata_extractor + legal_chunker)"]
    D --> E["Doble Validacion Cruzada PDF vs MD PyMuPDF (validator.py)"]
    E --> F["RAG/Informacion_docling_rag/*.md"]
    D --> G["Chunks Atomicos 1:1 + Granite Embedding Multilingual R2 (768d CPU)"]
    V --> G
    G --> H["RAG/normativas_chunks/* + Cuadernos RAG/notebooks_db/"]
    H --> I["OpenRAGAdapter (BM25 + Coseno 768d + RRF + Reranker)"]

    J["Operador Juridico (OpenRAG Workspace /ui :8080 o CLI Rich)"] --> K["Consulta en Cuaderno SHA-256"]
    K --> L["IBM Granite Guardian 6D Pre-Inferencia (Injection, HAP, PII VE)"]
    L -->|"Seguro"| I
    L -->|"Bloqueado"| M["Semaforo Rojo + Registro HMAC-SHA256"]
    I --> N{"Evidencia Encontrada?"}
    N -->|"Si"| O["IBM Granite 3.3 8B (T=0.0, seed=42) o Extractivo Offline"]
    N -->|"No"| P["Semaforo Ambar: Abstencion Explicita Obligatoria"]
    O --> Q["IBM Granite Guardian Post-Inferencia (verify_groundedness)"]
    Q --> R["Semaforo Verde: Citas Verificadas + logs/audit_forensic.jsonl"]
```

---

## 🏛️ 2. Secuencia de Cuaderno Estilo AnythingLLM y Custodia `HMAC-SHA256`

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

    Operador->>UI: Abre cuaderno y envia consulta juridica
    UI->>API: POST /api/v1/query
    API->>GG: evaluate_prompt(user_message)
    alt Prompt Seguro
        API->>OR: query_notebook(notebook_id, query)
        OR->>OR: hybrid_search + Granite 3.3 (T=0.0)
        OR->>GG: audit_rag_response(query, chunks, answer)
        GG-->>OR: Semaforo Verde (GROUNDED_OK) o Ambar (ABSTENTION)
        OR->>AL: log_event("QUERY_RAG", hmac_sha256)
        API->>NM: append_chat_turn(notebook_id, turn)
        API-->>UI: Respuesta + Citas Literales + Semaforo
    else Prompt Bloqueado (Injection / HAP)
        GG-->>API: is_safe = false
        API->>AL: log_event("QUERY_BLOCKED_GUARDIAN")
        API-->>UI: Semaforo Rojo (GUARDIAN_BLOCKED)
    end
```

---

## ☁️ 3. Topología de los 2 Únicos Entornos Soportados (CPU-Only)

```mermaid
flowchart LR
    subgraph Local["Entorno 1: Local Windows CPU"]
        L1["orquestador_JullBrain.bat (CUDA_VISIBLE_DEVICES='')"] --> L2["docling_env Python 3.12-3.14"]
        L2 --> L3["jullbrain/ + :8080/ui + RAG/modelos_ia/"]
    end

    subgraph OCI["Entorno 2: Oracle Cloud Always Free Tier (VM.Standard.A1.Flex)"]
        O1["deploy_oracle.sh (4 OCPUs ARM64, 24 GB RAM)"] --> O2["Podman Rootless (podman-compose.yml)"]
        O2 --> O3["jullbrain-core (6 GB) + jullbrain-ollama (14 GB)"]
        O2 -. "Perfil opcional --profile openrag-full" .-> O4["OpenSearch (1.5 GB) + Langflow (2 GB)"]
    end
```
