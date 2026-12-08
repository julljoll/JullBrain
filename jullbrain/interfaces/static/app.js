(() => {
  "use strict";

  const state = {
    activeNotebookId: null,
    activeNotebookName: "Expediente_Judicial",
    notebooks: [],
    corpusDocs: [],
  };

  const el = (id) => document.getElementById(id);

  async function apiFetch(url, options = {}) {
    const resp = await fetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || `Error HTTP ${resp.status}`);
    }
    return data;
  }

  function clearChildren(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  async function refreshSystemStatus() {
    try {
      const data = await apiFetch("/api/v1/ibm/models");
      el("status-env").textContent = `Entorno: ${String(data.runtime_env || "local").toUpperCase()}`;
      const devLabel = String((data.cpu && data.cpu.docling_device) || "cpu").toUpperCase();
      el("status-cpu").textContent = `Docling ${devLabel} (${data.cpu.hilos_docling} hilos)`;

      const ollamaEl = el("status-ollama");
      if (data.openrag && data.openrag.ollama_online) {
        ollamaEl.textContent = `Ollama OK (${data.openrag.ibm_models_installed.length} IBM)`;
        ollamaEl.className = "pill pill-ok";
      } else {
        ollamaEl.textContent = "Ollama Offline (Extractivo)";
        ollamaEl.className = "pill pill-warn";
      }

      const vaultEl = el("status-vault");
      vaultEl.textContent = `Bóveda: ${data.vault.status || "OK"}`;
      vaultEl.className = data.vault.valid ? "pill pill-ok" : "pill pill-err";

      el("cfg-openrag-mode").value = data.openrag.mode || "embedded";
      el("cfg-granite-model").value = data.ibm_stack.granite_model || "granite3.3:8b";
      el("cfg-temperature").value = String(data.ibm_stack.granite_temperature ?? 0.0);
      el("cfg-redact-pii").checked = Boolean(data.ibm_stack.redact_pii);
    } catch (err) {
      el("cfg-feedback").textContent = err.message;
    }
  }

  async function refreshNotebooks() {
    const data = await apiFetch("/api/v1/notebooks");
    state.notebooks = data.notebooks || [];
    const list = el("notebooks-list");
    clearChildren(list);

    if (state.notebooks.length === 0) {
      const empty = document.createElement("li");
      empty.className = "mono-dim";
      empty.textContent = "Sin cuadernos aún. Crea uno arriba.";
      list.appendChild(empty);
      return;
    }

    state.notebooks.forEach((nb) => {
      const li = document.createElement("li");
      li.className = `notebook-item ${nb.id === state.activeNotebookId ? "active" : ""}`;

      const info = document.createElement("div");
      const title = document.createElement("div");
      title.textContent = nb.name;
      const sha = document.createElement("div");
      sha.className = "mono-dim";
      sha.textContent = `SHA: ${String(nb.sha256_hash || "").slice(0, 12)}...`;
      info.appendChild(title);
      info.appendChild(sha);
      info.addEventListener("click", () => selectNotebook(nb.id));

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-danger btn-sm";
      delBtn.textContent = "✕";
      delBtn.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        await apiFetch(`/api/v1/notebooks/${encodeURIComponent(nb.id)}`, { method: "DELETE" });
        if (state.activeNotebookId === nb.id) {
          state.activeNotebookId = null;
          el("active-nb-title").textContent = "Seleccione o cree un cuaderno";
          el("active-nb-sha").textContent = "SHA-256: —";
        }
        await refreshNotebooks();
      });

      li.appendChild(info);
      li.appendChild(delBtn);
      list.appendChild(li);
    });

    if (!state.activeNotebookId && state.notebooks.length > 0) {
      await selectNotebook(state.notebooks[0].id);
    }
  }

  async function selectNotebook(notebookId) {
    state.activeNotebookId = notebookId;
    const data = await apiFetch(`/api/v1/notebooks/${encodeURIComponent(notebookId)}`);
    const nb = data.notebook;
    state.activeNotebookName = nb.name || "Expediente_Judicial";
    el("active-nb-title").textContent = nb.name;
    el("active-nb-sha").textContent = `SHA-256: ${nb.sha256_hash}`;

    renderAttachedDocuments(nb.documents || []);
    renderNotes(nb.notes || []);
    await refreshChatHistory(notebookId);
    await refreshNotebooksRenderActiveOnly();
  }

  function refreshNotebooksRenderActiveOnly() {
    const items = el("notebooks-list").querySelectorAll(".notebook-item");
    items.forEach((item, idx) => {
      const nb = state.notebooks[idx];
      if (nb) {
        item.classList.toggle("active", nb.id === state.activeNotebookId);
      }
    });
  }

  function renderAttachedDocuments(docs) {
    const list = el("attached-docs-list");
    clearChildren(list);
    if (!docs.length) {
      const li = document.createElement("li");
      li.className = "mono-dim";
      li.textContent = "Sin fuentes vinculadas todavía.";
      list.appendChild(li);
      return;
    }

    docs.forEach((doc) => {
      const li = document.createElement("li");
      li.className = "mini-item";
      const label = document.createElement("span");
      label.textContent = `${doc.title || doc.document_id} (${doc.chunks_count || 0} chunks)`;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-ghost btn-sm";
      btn.textContent = "Quitar";
      btn.addEventListener("click", async () => {
        if (!state.activeNotebookId) return;
        await apiFetch(
          `/api/v1/notebooks/${encodeURIComponent(state.activeNotebookId)}/documents/${encodeURIComponent(doc.document_id)}`,
          { method: "DELETE" }
        );
        await selectNotebook(state.activeNotebookId);
      });
      li.appendChild(label);
      li.appendChild(btn);
      list.appendChild(li);
    });
  }

  function renderCorpusList(filterText = "") {
    const list = el("corpus-docs-list");
    clearChildren(list);
    const q = filterText.trim().toLowerCase();
    const filtered = state.corpusDocs.filter((doc) => {
      if (!q) return true;
      const hay = `${doc.category} ${doc.title} ${doc.rama_derecho || ""} ${doc.estado_vigencia || ""}`.toLowerCase();
      return hay.includes(q);
    });

    if (!filtered.length) {
      const li = document.createElement("li");
      li.className = "mono-dim";
      li.textContent = state.corpusDocs.length
        ? "Sin coincidencias para el filtro actual."
        : "No hay normativas íntegras en RAG/Informacion_docling_rag/.";
      list.appendChild(li);
      return;
    }

    filtered.forEach((doc) => {
      const li = document.createElement("li");
      li.className = "mini-item";
      const infoWrap = document.createElement("div");
      const span = document.createElement("div");
      span.textContent = `[${doc.category}] ${doc.title}`;
      const meta = document.createElement("div");
      meta.className = "mono-dim";
      meta.textContent = `${doc.rama_derecho || "general"} · ${doc.estado_vigencia || "VIGENTE"}`;
      infoWrap.appendChild(span);
      infoWrap.appendChild(meta);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-primary btn-sm";
      btn.textContent = "Vincular";
      btn.addEventListener("click", async () => {
        if (!state.activeNotebookId) {
          alert("Primero selecciona o crea un cuaderno.");
          return;
        }
        await apiFetch(`/api/v1/notebooks/${encodeURIComponent(state.activeNotebookId)}/documents/attach`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            document_id: doc.document_id,
            source_md_path: doc.source_md_path,
          }),
        });
        await selectNotebook(state.activeNotebookId);
      });
      li.appendChild(infoWrap);
      li.appendChild(btn);
      list.appendChild(li);
    });
  }

  async function refreshCorpusLibrary() {
    const data = await apiFetch("/api/v1/documents");
    state.corpusDocs = data.corpus_ready || [];
    const rawDocs = data.documents || [];
    const paused = rawDocs.filter((d) => d.is_paused);
    const pending = rawDocs.filter((d) => !d.is_converted);
    const statusEl = el("pipeline-status-text");
    if (statusEl && !state.pollingPipeline) {
      if (paused.length > 0) {
        const p0 = paused[0];
        statusEl.textContent = `${paused.length} en pausa (${p0.filename}: ${p0.completed_pages}/${p0.total_pages} págs, retoma en pág. ${p0.next_page}) · ${pending.length} pendientes.`;
      } else {
        statusEl.textContent = `${state.corpusDocs.length} convertidos OK · ${pending.length} pendientes de parseo.`;
      }
    }
    const searchEl = el("corpus-search-input");
    renderCorpusList(searchEl ? searchEl.value : "");
  }

  async function triggerPipelineParse(action, singleFile = null) {
    const statusEl = el("pipeline-status-text");
    try {
      const payload = singleFile ? { action, single_file: singleFile } : { action };
      const res = await apiFetch("/api/v1/pipeline/action", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (statusEl) {
        statusEl.textContent = res.message || `Parseo '${action}' en ejecución...`;
      }
      startPipelineLogPoll();
    } catch (err) {
      if (statusEl) {
        statusEl.textContent = `Error: ${err.message}`;
      }
    }
  }

  function startPipelineLogPoll() {
    if (state.pollingPipeline) return;
    state.pollingPipeline = true;
    const timer = setInterval(async () => {
      try {
        const data = await apiFetch("/api/v1/pipeline/logs");
        const logs = data.logs || [];
        const last = logs.length ? logs[logs.length - 1] : "";
        const statusEl = el("pipeline-status-text");
        if (statusEl && last) {
          statusEl.textContent = last.slice(0, 140);
        }
        if (last.includes("finalizada (código 0)") || last.includes("terminó con código") || last.includes("[FATAL]")) {
          clearInterval(timer);
          state.pollingPipeline = false;
          await refreshCorpusLibrary();
          await refreshAudit();
        }
      } catch (_e) {
        clearInterval(timer);
        state.pollingPipeline = false;
      }
    }, 3000);
  }

  function renderNotes(notes) {
    const list = el("notes-list");
    clearChildren(list);
    if (!notes.length) {
      const li = document.createElement("li");
      li.className = "mono-dim";
      li.textContent = "Sin notas forenses fijadas.";
      list.appendChild(li);
      return;
    }
    notes.slice().reverse().forEach((n) => {
      const li = document.createElement("li");
      li.className = "citation-card";
      const strong = document.createElement("strong");
      strong.textContent = n.title;
      const body = document.createElement("p");
      body.textContent = n.content;
      li.appendChild(strong);
      li.appendChild(body);
      list.appendChild(li);
    });
  }

  function appendChatBubble(role, text, extra = {}) {
    const container = el("chat-messages");
    const empty = container.querySelector(".empty-state");
    if (empty) empty.remove();

    const bubble = document.createElement("div");
    bubble.className = `msg-bubble ${role === "user" ? "msg-user" : "msg-bot"}`;

    if (role === "bot" && extra.semaforo) {
      const bar = document.createElement("div");
      bar.className = "semaforo-bar";
      const badge = document.createElement("span");
      const status = extra.semaforo.status || "REVISION_HUMANA";
      const cls =
        status === "GROUNDED_OK" ? "semaforo-green" : status === "ABSTENTION_VERIFIED" ? "semaforo-amber" : "semaforo-red";
      badge.className = `semaforo-badge ${cls}`;
      badge.textContent = `Granite Guardian: ${extra.semaforo.label || status}`;
      bar.appendChild(badge);

      if (state.activeNotebookId && extra.evidence_found) {
        const actionsWrap = document.createElement("div");
        actionsWrap.className = "row-actions";

        const pinBtn = document.createElement("button");
        pinBtn.type = "button";
        pinBtn.className = "btn btn-ghost btn-sm";
        pinBtn.textContent = "Fijar en Notas";
        pinBtn.addEventListener("click", async () => {
          await apiFetch(`/api/v1/notebooks/${encodeURIComponent(state.activeNotebookId)}/notes`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              title: "Cita Verificada OpenRAG",
              content: text.slice(0, 800),
              citations: extra.citations || [],
            }),
          });
          await selectNotebook(state.activeNotebookId);
        });

        const expBtn = document.createElement("button");
        expBtn.type = "button";
        expBtn.className = "btn btn-secondary btn-sm";
        expBtn.textContent = "⬇ Exportar Dictamen (.md)";
        expBtn.addEventListener("click", async () => {
          const exported = await apiFetch("/api/v1/dictamenes/export", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              notebook_id: state.activeNotebookId,
              expediente_name: state.activeNotebookName || "Expediente_Judicial",
              query: extra.query || "Dictamen Preliminar Jurídico",
              response: text,
              semaforo: extra.semaforo || {},
              citations: extra.citations || [],
              chain_of_custody: extra.chain_of_custody || {},
            }),
          });
          const blob = new Blob([exported.markdown_content || text], { type: "text/markdown;charset=utf-8" });
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = exported.filename || "dictamen_preliminar.md";
          document.body.appendChild(a);
          a.click();
          a.remove();
          URL.revokeObjectURL(url);
          await refreshAudit();
        });

        actionsWrap.appendChild(pinBtn);
        actionsWrap.appendChild(expBtn);
        bar.appendChild(actionsWrap);
      }
      bubble.appendChild(bar);
    }

    const body = document.createElement("div");
    body.className = "msg-body";
    body.textContent = text;
    bubble.appendChild(body);

    if (role === "bot" && Array.isArray(extra.citations) && extra.citations.length > 0) {
      const citBox = document.createElement("div");
      citBox.className = "citations-box";
      extra.citations.forEach((c) => {
        const card = document.createElement("div");
        card.className = "citation-card";
        const hdr = document.createElement("strong");
        const vig = `${c.rama_derecho || "general"} · ${c.estado_vigencia || "VIGENTE"} ${c.anio_norma || ""}`.trim();
        const csha = c.chunk_sha256 ? ` · SHA:${String(c.chunk_sha256).slice(0, 10)}...` : "";
        hdr.textContent = `${c.documento} [${vig}] | Pág. ${c.pagina} | ${c.articulo} (${c.nivel_confianza_pct}%)${csha}`;
        const frag = document.createElement("div");
        frag.className = "mono-dim";
        frag.textContent = c.fragmento_literal || "";
        card.appendChild(hdr);
        card.appendChild(frag);
        citBox.appendChild(card);
      });
      bubble.appendChild(citBox);
    }

    container.appendChild(bubble);
    container.scrollTop = container.scrollHeight;
  }

  async function refreshChatHistory(notebookId) {
    const container = el("chat-messages");
    clearChildren(container);
    const data = await apiFetch(`/api/v1/notebooks/${encodeURIComponent(notebookId)}/history`);
    const hist = data.history || [];
    if (!hist.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "Cuaderno verificado. Vincula fuentes en el panel derecho y consulta con IBM Granite Guardian.";
      container.appendChild(empty);
      return;
    }
    hist.forEach((turn) => {
      appendChatBubble("user", turn.query);
      appendChatBubble("bot", turn.response, turn);
    });
  }

  async function refreshAudit() {
    const data = await apiFetch("/api/v1/audit?limit=25");
    const integrity = data.chain_integrity || {};
    const auditStatusEl = el("audit-chain-status");
    auditStatusEl.textContent = `Estado: ${integrity.status || "N/A"} | Eventos: ${integrity.total_events || 0}`;
    auditStatusEl.className = integrity.valid ? "feedback-text" : "mono-dim";
    const list = el("audit-list");
    clearChildren(list);
    (data.audit_logs || []).forEach((ev) => {
      const li = document.createElement("li");
      li.className = "citation-card";
      const hdr = document.createElement("strong");
      hdr.textContent = `${ev.event_type} (${String(ev.timestamp_utc || "").slice(0, 19)})`;
      const sig = document.createElement("div");
      sig.className = "mono-dim";
      sig.textContent = `HMAC: ${String(ev.hmac_sha256 || "").slice(0, 24)}...`;
      li.appendChild(hdr);
      li.appendChild(sig);
      list.appendChild(li);
    });
  }

  function bindEvents() {
    el("btn-new-notebook").addEventListener("click", () => el("new-notebook-form").classList.toggle("hidden"));
    el("btn-cancel-notebook").addEventListener("click", () => el("new-notebook-form").classList.add("hidden"));

    el("btn-create-notebook").addEventListener("click", async () => {
      const name = el("nb-name-input").value.trim();
      const description = el("nb-desc-input").value.trim();
      if (!name) return;
      const res = await apiFetch("/api/v1/notebooks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, description }),
      });
      el("nb-name-input").value = "";
      el("nb-desc-input").value = "";
      el("new-notebook-form").classList.add("hidden");
      state.activeNotebookId = res.notebook.id;
      await refreshNotebooks();
      await selectNotebook(state.activeNotebookId);
    });

    el("btn-save-ibm-config").addEventListener("click", async () => {
      try {
        await apiFetch("/api/v1/ibm/config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            openrag_mode: el("cfg-openrag-mode").value,
            granite_model: el("cfg-granite-model").value.trim(),
            granite_temperature: parseFloat(el("cfg-temperature").value),
            redact_pii: el("cfg-redact-pii").checked,
          }),
        });
        el("cfg-feedback").textContent = "Configuración IBM guardada.";
        await refreshSystemStatus();
      } catch (err) {
        el("cfg-feedback").textContent = err.message;
      }
    });

    el("btn-sync-openrag").addEventListener("click", async () => {
      if (!state.activeNotebookId) return;
      const res = await apiFetch(`/api/v1/openrag/sync/${encodeURIComponent(state.activeNotebookId)}`, {
        method: "POST",
      });
      el("cfg-feedback").textContent = res.message || res.status;
    });

    const searchInput = el("corpus-search-input");
    if (searchInput) {
      searchInput.addEventListener("input", () => renderCorpusList(searchInput.value));
    }

    const quickDictamenBtn = el("btn-quick-dictamen");
    if (quickDictamenBtn) {
      quickDictamenBtn.addEventListener("click", () => {
        el("query-input").value =
          "Emite un dictamen preliminar jurídico basado exclusivamente en la evidencia cargada, señalando artículos aplicables (indicando vigencia y año), hechos relevantes y recomendaciones procesales.";
        el("query-form").requestSubmit();
      });
    }

    el("query-form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const q = el("query-input").value.trim();
      if (!q) return;
      const nbId = state.activeNotebookId || "default_notebook";
      const vigSel = el("query-vigencia-filter") ? el("query-vigencia-filter").value : "";
      el("query-input").value = "";
      appendChatBubble("user", q);
      try {
        const res = await apiFetch("/api/v1/query", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            notebook_id: nbId,
            user_message: q,
            top_k: 10,
            vigencia_filter: vigSel || null,
          }),
        });
        res.query = q;
        appendChatBubble("bot", res.response, res);
        await refreshAudit();
      } catch (err) {
        appendChatBubble("bot", `Error: ${err.message}`);
      }
    });

    el("btn-attach-inline").addEventListener("click", async () => {
      if (!state.activeNotebookId) {
        alert("Selecciona o crea un cuaderno primero.");
        return;
      }
      const docId = el("inline-doc-id").value.trim() || "Norma_Directa";
      const rawText = el("inline-doc-text").value.trim();
      if (!rawText) return;
      await apiFetch(`/api/v1/notebooks/${encodeURIComponent(state.activeNotebookId)}/documents/attach`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_id: docId, raw_text: rawText }),
      });
      el("inline-doc-id").value = "";
      el("inline-doc-text").value = "";
      await selectNotebook(state.activeNotebookId);
    });

    el("btn-upload-pdf").addEventListener("click", async () => {
      const fileInput = el("pdf-upload-input");
      if (!fileInput.files || !fileInput.files[0]) return;
      const categoryVal = el("pdf-category-input").value.trim() || "Otras";
      const fd = new FormData();
      fd.append("file", fileInput.files[0]);
      fd.append("category", categoryVal);
      try {
        const res = await apiFetch("/api/v1/upload", { method: "POST", body: fd });
        el("upload-feedback").textContent = `OK: ${res.filename} (${res.sha256.slice(0, 12)}...)`;
        const autoParse = el("pdf-auto-parse");
        if (autoParse && autoParse.checked) {
          await triggerPipelineParse("single_file", `${res.category}/${res.filename}`);
        } else {
          await refreshCorpusLibrary();
        }
      } catch (err) {
        el("upload-feedback").textContent = err.message;
      }
    });

    const btnResume = el("btn-parse-resume");
    if (btnResume) btnResume.addEventListener("click", () => triggerPipelineParse("resume"));
    const btnParseText = el("btn-parse-text");
    if (btnParseText) btnParseText.addEventListener("click", () => triggerPipelineParse("convert_text"));
    const btnParseOcr = el("btn-parse-ocr");
    if (btnParseOcr) btnParseOcr.addEventListener("click", () => triggerPipelineParse("convert_ocr"));

    el("btn-save-note").addEventListener("click", async () => {
      if (!state.activeNotebookId) return;
      const title = el("note-title-input").value.trim() || "Nota Forense";
      const content = el("note-body-input").value.trim();
      if (!content) return;
      await apiFetch(`/api/v1/notebooks/${encodeURIComponent(state.activeNotebookId)}/notes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, content }),
      });
      el("note-title-input").value = "";
      el("note-body-input").value = "";
      await selectNotebook(state.activeNotebookId);
    });

    el("btn-refresh-audit").addEventListener("click", refreshAudit);

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".tab-pane").forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
        el(`tab-${btn.dataset.tab}`).classList.add("active");
      });
    });
  }

  async function init() {
    bindEvents();
    await refreshSystemStatus();
    await refreshNotebooks();
    await refreshCorpusLibrary();
    await refreshAudit();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
