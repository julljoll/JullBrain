# Manual de Usuario — JullBrain & UMIF `v1.0.0` (IBM OpenRAG Workspace)

> **Principio Rector:** *"El sistema acelera, nunca decide ni sustituye el criterio jurisdiccional."*
> **Stack IA:** Exclusivamente **IBM** (`IBM Docling CPU-Only` · `IBM DPK` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2` · `IBM Granite Guardian 6D` · `IBM OpenRAG Workspace`)

---

## 🚀 1. Acceso Rápido al Sistema

### Opción A — Consola TUI Interactiva (Local Windows CPU)
Ejecuta [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat) para acceder al menú de operaciones en terminal (`[1]`–`[10]`):
- Revisar el estado del núcleo `RAG/` (`datos_brutos` vs `Informacion_docling_rag`).
- Convertir normativas con **IBM Docling (CPU-Only)** + Doble Validación Cruzada PyMuPDF.
- Verificar la bóveda `RAG/modelos_ia/`, ejecutar QA Testing y consultar la cadena `HMAC-SHA256`.
- Elegir la opción **`[10]`** para iniciar el Workspace Web.

### Opción B — Interfaz Web *JullBrain OpenRAG Workspace* (Estilo AnythingLLM)
Para abrir directamente la interfaz web en **`http://127.0.0.1:8080/ui`** (también disponible en OCI Always Free Tier en el puerto `:8080/ui`):
```cmd
orquestador_JullBrain.bat --web
```

---

## 🧠 2. Guía de los 3 Paneles del OpenRAG Workspace (`/ui`)

1. **Panel Izquierdo — Cuadernos (`RAG/notebooks_db/`) & Control IA Local IBM:**
   - **Cuadernos aislados con `SHA-256`:** Pulsa **`+ Nuevo`** para crear un expediente o causa penal. Cada cuaderno recibe un hash `SHA-256` inmutable (`NotebookManager`); si alguien altera el archivo en disco, el sistema bloquea su carga (`HTTP 403`) y registra una alerta crítica.
   - **Control IA Local IBM:** Selecciona el motor OpenRAG (`Embebido Local (CPU)` u `OpenRAG Server Externo`), el modelo `granite3.3:8b`, la temperatura jurídica estricta (`0.0 – 0.1`) y activa o desactiva la redacción automática de PII venezolano (`Cédula V-/E-`, `RIF`, teléfonos, correos).
2. **Panel Central — Chat Jurídico-Forense con Citas Verificadas:**
   - Formula preguntas sobre las fuentes vinculadas al cuaderno activo.
   - Cada respuesta incluye **tarjetas desplegables de trazabilidad** (Documento, Página, Artículo, Fragmento Literal y Confianza) y el botón **"Fijar en Notas"** (`Pin to Notes`) para preparar audiencias preliminares.
3. **Panel Derecho — Fuentes, Biblioteca Corpus `RAG/`, Notas y Auditoría:**
   - **Pestaña `Fuentes`:** Sube PDFs forenses (validación estricta `%PDF-` y `SHA-256`), ingesta texto legal directo por artículo o vincula leyes ya convertidas desde `RAG/Informacion_docling_rag/` con un clic.
   - **Pestaña `Notas`:** Consulta y redacta notas fijadas del expediente.
   - **Pestaña `Auditoría`:** Visualiza en tiempo real la cadena criptográfica `HMAC-SHA256` (`logs/audit_forensic.jsonl`) y su estado (`CHAIN_VERIFIED`).

---

## 🚦 3. Semáforo Anti-Alucinación IBM Granite Guardian 6D

Todas las consultas pasan por validación Pre y Post inferencia:

| Semáforo | Estado | Significado para el Operador de Justicia |
| :--- | :--- | :--- |
| 🟢 **Verde** | `GROUNDED_OK` | Todas las citas de artículos existen literalmente en los fragmentos recuperados del cuaderno. |
| 🟡 **Ámbar** | `ABSTENTION_VERIFIED` | No existe respaldo suficiente en las fuentes cargadas; el sistema se abstiene con: *"No encontré evidencia suficiente en los documentos cargados para responder esta pregunta."* |
| 🔴 **Rojo** | `GUARDIAN_BLOCKED` / `MISGROUNDING_DETECTED` | Bloqueo por intento de Prompt Injection/manipulación forense (HAP) o sustitución de una cita LLM no respaldada por evidencia literal. |
