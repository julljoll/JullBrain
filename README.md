# ⚖️ JullBrain & UMIF `v1.0.0` — IA Legal-RAG Soberana y Forense (100% IBM · CPU-Only)

> *"El sistema acelera, nunca decide ni sustituye el criterio jurisdiccional."* — Principio Rector (Resolución CNJ n.° 332/2020)

---

## 1. ¿Para qué sirve esta tecnología?

**JullBrain & UMIF** es una plataforma de **Inteligencia Artificial Jurídica Local (Legal-RAG) e Informática Forense** diseñada para asistir a jueces, fiscales, defensores y analistas forenses en la revisión rápida y verificable de leyes, gacetas oficiales y expedientes penales, operando **100% en CPU y sin enviar datos a la nube** (*Air-Gapped*).

En concreto, sirve para:

- **Descongestión judicial y preparación de audiencias preliminares:** reduce el tiempo de búsqueda manual en expedientes voluminosos (por ejemplo, actas, peritajes, artículos del COPP, Código Penal y leyes especiales) permitiendo localizar fundamentos legales exactos en segundos.
- **Digitalización jurídica sin pérdida de estructura (`IBM Docling CPU` + `IBM Data Prep Kit`):** convierte PDFs legales nativos o escaneados en texto estructurado, reconstruye artículos divididos entre páginas, limpia encabezados repetidos de Gaceta Oficial y fragmenta cada norma **1 artículo = 1 unidad atómica**, verificando automáticamente contra el PDF original (`PyMuPDF`) que no falte ningún artículo.
- **Respuestas jurídicas con control anti-alucinación y abstención obligatoria:** utiliza `IBM Granite Embedding R2 (768d)` + búsqueda híbrida (`BM25` + coseno + `RRF`) e `IBM Granite 3.3 8B` con temperatura determinista (`0.0–0.1`), exigiendo verificación post-generación de cada artículo citado (`IBM Granite Guardian 6D`) mediante un semáforo explícito:
  - 🟢 **Anclado (`GROUNDED_OK`):** todas las citas están respaldadas en el documento fuente.
  - 🟡 **Abstención verificada (`ABSTENTION_VERIFIED`):** cuando falta evidencia, el sistema se abstiene en lugar de inventar.
  - 🔴 **Bloqueo / Desanclaje (`GUARDIAN_BLOCKED`):** detiene intentos de *Prompt Injection*, manipulación de evidencia o citas sin respaldo.
- **Cadena de custodia digital e integridad probatoria:** sella documentos, cuadernos de trabajo y pesos locales de modelos con `SHA-256`, redacta datos personales sensibles (cédulas, RIF, teléfonos) y registra cada consulta o ingesta en una bitácora inmutable encadenada con `HMAC-SHA256`, alineada con **ISO/IEC 27037**, **ISO/IEC 27042**, **ISO/IEC 42001** y **NIST AI RMF**.

---

## 2. Nivel Tecnológico Respecto a las Principales Universidades de Estados Unidos

Desde el punto de vista de **arquitectura de ingeniería e IA aplicada**, JullBrain `v1.0.0` implementa el mismo paradigma de **RAG verificable y trazable** investigado actualmente en centros líderes de Estados Unidos como **Stanford RegLab**, **MIT CSAIL / MIT-IBM Watson AI Lab**, **Carnegie Mellon University (CMU)**, **Harvard Law School (Library Innovation Lab)** y **UC Berkeley**, pero optimizado para **ejecución soberana en CPU de bajo costo** (Windows local y Oracle Cloud Always Free ARM64).

| Dimensión Técnica | Referencia en Universidades Top de EE. UU. | Nivel de JullBrain `v1.0.0` |
| :--- | :--- | :--- |
| **Parsing Documental y Chunking Jurídico** | **MIT-IBM Watson AI Lab** (*IBM Docling*, *IBM Data Prep Kit*) y **Harvard LIL** (estructuración de corpus legales). | **Paridad directa:** integra `IBM Docling` y arquitectura `IBM DPK` en 5 etapas con chunking atómico por artículo y doble validación cruzada contra el PDF original. |
| **Recuperación Híbrida y Grafos** | **Stanford / CMU / UC Berkeley** (fusión léxico-semántica `BM25` + dense retrieval + *Reciprocal Rank Fusion* + *reranking* + GraphRAG). | **Nivel de vanguardia aplicada:** combina `BM25` en español, embeddings multilingües de 768 dimensiones (`Granite R2`), `RRF`, *reranker* jurídico por número de artículo y grafo normativo (`LightRAG`). |
| **Control Anti-Alucinación en Derecho** | **Stanford RegLab (2024)** demostró que incluso sistemas legales comerciales con RAG presentan entre **17% y 33%** de alucinaciones sin verificación estricta. | **Diseño alineado al estado del arte:** temperatura `0.0–0.1`, abstención obligatoria, verificación automática de citas (`verify_groundedness`) y guardrails 6D (`Granite Guardian`). |
| **Privacidad Air-Gapped y Trazabilidad Forense** | Mayoría de prototipos universitarios operan en la nube o sin cadena de custodia forense lista para tribunales. | **Diferenciador superior en despliegue local:** operación 100% *Air-Gapped* en CPU, bóveda sellada `SHA-256`, redacción PII y bitácora criptográfica `HMAC-SHA256` bajo normas ISO/IEC. |
| **Escala de Cómputo y Validación Empírica** | Clústeres GPU multi-nodo con modelos de `70B–400B+` parámetros y estudios empíricos ciegos publicados con revisión por pares. | **Brecha real frente a EE. UU.:** JullBrain usa modelos compactos (`5B–8B` en CPU) para eliminar la dependencia de GPU y aún requiere completar su estudio piloto ciego con juristas para medir su tasa empírica de error frente a la línea base de Stanford RegLab. |

### Conclusión del Nivel Comparativo

- **En diseño arquitectónico, seguridad cognitiva y rigor forense:** está al **nivel de ingeniería aplicada de laboratorios de élite (Tier-1)** de EE. UU., adoptando estándares reales de investigación (*IBM Research*, *RRF*, *LightRAG*, verificación de citas post-generación y abstención forzada).
- **En capacidad bruta de cómputo y validación científica:** no compite con supercomputadores GPU de Stanford o MIT entrenando modelos masivos ni sustituye una evaluación clínica/jurídica revisada por pares; su mérito diferencial es llevar esa arquitectura verificable a **hardware común CPU-Only y privacidad total sin internet**.
