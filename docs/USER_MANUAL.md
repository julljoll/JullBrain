# Manual de Usuario — JullBrain & UMIF `v1.0.0` (IBM OpenRAG Workspace)

> **Principio Rector:** *"El sistema acelera, nunca decide ni sustituye el criterio jurisdiccional."*
> **Stack IA:** Exclusivamente **IBM** (`IBM Docling Auto GPU/CPU` · `EasyOCR Español` · `IBM DPK` · `IBM Granite 3.3 8B` · `IBM Granite Embedding 311M Multilingual R2` · `IBM Granite Guardian 6D` · `IBM OpenRAG Workspace`)

---

## 🚀 1. Acceso Rápido al Sistema

### Opción A — Consola TUI Interactiva (Local Auto GPU/CPU)
Ejecuta [`orquestador_JullBrain.bat`](file:///c:/VS%20CODE/CODIGO/JullBrain/orquestador_JullBrain.bat). Primero verifica el hardware del equipo (usa GPU compatible si existe, si no CPU) y luego abre el menú `[0]`–`[14]`:
- `[1]` Revisar el estado del núcleo `RAG/` (convertidos OK vs pendientes / corruptos).
- `[2]`–`[5]` Convertir documentos (Auto, solo PDF texto, solo OCR imágenes/escaneados, todos) con controles `[P]` Pausar, `[R]` Reanudar y `[C]` Cancelar.
- `[6]` Marcar archivos corruptos como no convertidos para reconversión.
- `[12]` Consultar la cadena criptográfica `HMAC-SHA256` y los últimos dictámenes exportados.
- `[13]` Iniciar el Workspace Web.
- **`[14]` ⚖️ Analizar Expediente Judicial Escaneado** (ver sección 2).

### Opción B — Interfaz Web *JullBrain OpenRAG Workspace* (Estilo AnythingLLM)
```cmd
orquestador_JullBrain.bat --web
```
Abre **`http://127.0.0.1:8080/ui`** (también disponible en OCI Always Free Tier en `:8080/ui`).

---

## ⚖️ 2. Análisis de Expedientes Judiciales Escaneados (Opción `[14]`)

```cmd
orquestador_JullBrain.bat --analizar-expediente
orquestador_JullBrain.bat --analizar-expediente "Caso Seniat Codigo 1904" --ocr
```

1. **Selección:** elige una carpeta de expediente, un archivo del núcleo `RAG/` (`F` + índice) o una ruta externa.
2. **Custodia inicial:** se valida la firma binaria y se calcula el `SHA-256` de cada PDF/imagen en bruto.
3. **OCR obligatorio:** como el expediente proviene de hojas impresas escaneadas, las piezas pendientes o extraídas sin OCR se procesan con **IBM Docling + EasyOCR Español forzado** (`--force-ocr`).
4. **Acta de inmutabilidad:** se verifica que el PDF en bruto **no cambió** después de Docling; cada pieza muestra `✅ INMUTABLE` o `🔴 ALTERADO` (en cuyo caso el dictamen se bloquea).
5. **Hash de Seguridad del Expediente:** se genera `hash_seguridad_expediente_sha256` y el acta `RAG/dictamenes_preliminares/sello_forense_<expediente>.json`.
6. **Dictamen Preliminar:** consultas con Semáforo Guardian 6D, opcionalmente cruzadas con leyes vigentes por rama, exportadas como `.md` + `.json` firmados.

---

## 🧠 3. Guía de los 3 Paneles del OpenRAG Workspace (`/ui`)

1. **Panel Izquierdo — Cuadernos & Control IA Local IBM:**
   - **Cuadernos `SHA-256`:** `+ Nuevo` crea un expediente; si su archivo es alterado en disco, la carga se bloquea (`HTTP 403`).
   - **Control IA:** motor OpenRAG (`Embebido Local (Auto GPU/CPU)` o servidor externo), modelo `granite3.3:8b`, temperatura `0.0 – 0.1` y redacción de PII venezolano.
2. **Panel Central — Chat Jurídico-Forense:**
   - Selector de **vigencia** (todas, solo `VIGENTE` + expediente, solo `VIGENTE`, solo expediente, solo `HISTORICO`) y botón **⚖️ Emitir Dictamen Preliminar**.
   - Cada respuesta muestra citas (`Documento · Rama · Vigencia · Página · Artículo · Chunk SHA-256 · Confianza`), botón **Fijar en Notas** y **⬇ Exportar Dictamen (.md)**.
3. **Panel Derecho — Fuentes, Notas y Auditoría:**
   - **Fuentes:** subir evidencia forense (PDF, DOCX o imagen, validada por firma binaria + `SHA-256`), ingestar texto legal y buscar/vincular las normativas íntegras del corpus.
   - **Notas:** notas fijadas del expediente.
   - **Auditoría:** cadena `HMAC-SHA256` en tiempo real (`CHAIN_VERIFIED`).

---

## 🚦 4. Semáforo Anti-Alucinación IBM Granite Guardian 6D

| Semáforo | Estado | Significado para el Operador de Justicia |
| :--- | :--- | :--- |
| 🟢 **Verde** | `GROUNDED_OK` | Todas las citas de artículos (`1–9.999`) existen literalmente en los fragmentos recuperados. |
| 🟡 **Ámbar** | `ABSTENTION_VERIFIED` | No existe respaldo suficiente; el sistema se abstiene con: *"No encontré evidencia suficiente en los documentos cargados para responder esta pregunta."* |
| 🔴 **Rojo** | `GUARDIAN_BLOCKED` / `MISGROUNDING_DETECTED` | Bloqueo por Prompt Injection/manipulación forense o sustitución de una cita LLM no respaldada por evidencia literal. |
