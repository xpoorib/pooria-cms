/* Visual page builder: drag components from the palette onto a canvas,
   edit their properties in the inspector, preview, and save.
   The document model mirrors app.page_builder.schema exactly. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const cid = window.__CONTENT_ID__;
  const canvas = document.getElementById("canvas");
  const paletteList = document.getElementById("paletteList");
  const inspectorBody = document.getElementById("inspectorBody");
  const saveBtn = document.getElementById("saveDocBtn");
  const previewBtn = document.getElementById("previewBtn");

  let components = [];
  let doc = { version: 1, nodes: [], global_styles: {} };
  let selectedId = null;
  let nextId = 1;

  try {
    components = await api.get("/api/v1/page-builder/components");
  } catch (e) { ui.toast("Failed to load components: " + e.message, "error"); return; }

  try {
    const data = await api.get(`/api/v1/page-builder/documents/${cid}`);
    if (data && data.document && data.document.nodes) { doc = data.document; renumberIds(); }
  } catch (_) {}

  // ----- palette -----
  paletteList.innerHTML = components.map(c => `
    <div class="palette-item" draggable="true" data-type="${ui.escape(c.type)}" data-kind="${ui.escape(c.kind)}">
      ${labelFor(c.type)} <span style="color:var(--fg-faint);font-weight:400">${ui.escape(c.type)}</span>
    </div>`).join("");
  paletteList.querySelectorAll(".palette-item").forEach(el => {
    el.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/new", el.dataset.type); e.dataTransfer.effectAllowed = "copy"; });
  });

  function labelFor(type) {
    const map = { section: "🗂️ Section", container: "📦 Container", row: "↔️ Row", column: "▮ Column", heading: "🔟 Heading", text: "¶ Text", button: "🔘 Button", image: "🖼️ Image", spacer: "⬍ Spacer", html: "</> HTML" };
    return map[type] || type;
  }

  // ----- node helpers -----
  function newId() { return "n" + (nextId++); }
  function renumberIds() {
    let max = 0;
    const walk = (nodes) => nodes.forEach(n => {
      const m = /^n(\d+)$/.exec(n.id || ""); if (m) max = Math.max(max, parseInt(m[1], 10));
      if (n.children) walk(n.children);
    });
    walk(doc.nodes); nextId = max + 1;
  }
  function newNode(type) {
    const def = components.find(c => c.type === type) || {};
    const props = {};
    (def.props || []).forEach(p => { if (p.default !== undefined) props[p.name] = p.default; });
    return { id: newId(), type, props, style: {}, responsive: {}, children: [] };
  }
  function findNode(id, nodes = doc.nodes) {
    for (const n of nodes) {
      if (n.id === id) return { node: n, parent: nodes };
      if (n.children) { const r = findNode(id, n.children); if (r) return r; }
    }
    return null;
  }
  function canHaveChildren(type) { const d = components.find(c => c.type === type); return d && d.can_have_children; }
  function isLayout(type) { const d = components.find(c => c.type === type); return d && d.kind === "layout"; }

  // ----- rendering the canvas tree -----
  function renderCanvas() {
    canvas.innerHTML = "";
    if (!doc.nodes.length) {
      const dz = makeDropZone(doc.nodes);
      canvas.appendChild(dz);
      return;
    }
    doc.nodes.forEach(n => canvas.appendChild(renderNode(n, doc.nodes)));
  }

  function renderNode(node, parentArr) {
    const wrap = document.createElement("div");
    wrap.className = "builder-node";
    wrap.dataset.id = node.id;
    wrap.draggable = true;

    const tools = document.createElement("div");
    tools.className = "node-tools";
    const upBtn = mkBtn("↑", () => move(node, parentArr, -1));
    const dnBtn = mkBtn("↓", () => move(node, parentArr, 1));
    const delBtn = mkBtn("🗑", () => { if (confirm("Delete this component?")) { const i = parentArr.indexOf(node); parentArr.splice(i, 1); renderCanvas(); } });
    tools.append(upBtn, dnBtn, delBtn);
    wrap.appendChild(tools);

    const content = document.createElement("div");
    content.className = "pb-" + node.type;
    content.innerHTML = previewHTML(node);
    wrap.appendChild(content);

    if (canHaveChildren(node.type)) {
      const childZone = document.createElement("div");
      childZone.className = "pb-children";
      if (node.children && node.children.length) {
        node.children.forEach(ch => childZone.appendChild(renderNode(ch, node.children)));
      }
      const dz = makeDropZone(node.children);
      childZone.appendChild(dz);
      wrap.appendChild(childZone);
    }

    wrap.addEventListener("click", (e) => { e.stopPropagation(); select(node.id); });
    wrap.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/move", node.id); e.stopPropagation(); });
    wrap.addEventListener("dragover", (e) => { e.preventDefault(); e.stopPropagation(); });
    return wrap;
  }

  function makeDropZone(targetArr) {
    const dz = document.createElement("div");
    dz.className = "drop-zone";
    dz.textContent = "Drop component here";
    dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("over"); });
    dz.addEventListener("dragleave", () => dz.classList.remove("over"));
    dz.addEventListener("drop", (e) => {
      e.preventDefault(); e.stopPropagation(); dz.classList.remove("over");
      const newType = e.dataTransfer.getData("text/new");
      const moveId = e.dataTransfer.getData("text/move");
      if (newType) { targetArr.push(newNode(newType)); renderCanvas(); }
      else if (moveId) {
        const r = findNode(moveId); if (!r) return;
        const idx = r.parent.indexOf(r.node); r.parent.splice(idx, 1);
        targetArr.push(r.node); renderCanvas();
      }
    });
    return dz;
  }

  function mkBtn(label, cb) { const b = document.createElement("button"); b.className = "btn btn-sm"; b.textContent = label; b.addEventListener("click", (e) => { e.stopPropagation(); cb(); }); return b; }
  function move(node, arr, dir) { const i = arr.indexOf(node); const j = i + dir; if (j < 0 || j >= arr.length) return; [arr[i], arr[j]] = [arr[j], arr[i]]; renderCanvas(); }

  // a lightweight local preview (text only) for the canvas
  function previewHTML(node) {
    const p = node.props || {};
    const esc = ui.escape;
    switch (node.type) {
      case "heading": return `<${p.level || "h2"}>${esc(p.text || "Heading")}</${p.level || "h2"}>`;
      case "text": return esc((p.text || "Paragraph text").split("\n\n")[0]);
      case "button": return `<span class="pb-button pb-button-${p.variant || "primary"}">${esc(p.label || "Button")}</span>`;
      case "image": return `<div class="media-item"><div class="media-icon">🖼️</div></div>`;
      case "spacer": return `<div class="pb-spacer" style="height:${esc(p.height || "24px")}"></div>`;
      case "html": return `<code>${esc((p.content || "").slice(0, 80))}</code>`;
      default: return "";
    }
  }

  // ----- selection + inspector -----
  canvas.addEventListener("click", () => select(null));
  function select(id) {
    selectedId = id;
    document.querySelectorAll(".builder-node").forEach(el => el.classList.toggle("selected", el.dataset.id === id));
    renderInspector();
  }
  function renderInspector() {
    if (!selectedId) { inspectorBody.innerHTML = '<p class="empty">Select a component to edit its properties.</p>'; return; }
    const r = findNode(selectedId); if (!r) return;
    const node = r.node;
    const def = components.find(c => c.type === node.type) || { props: [] };
    let html = `<div class="field"><span>Component</span><strong>${ui.escape(node.type)}</strong></div>`;
    def.props.forEach(p => {
      const val = node.props[p.name] != null ? node.props[p.name] : (p.default != null ? p.default : "");
      if (p.type === "boolean") {
        html += `<label class="field"><span>${ui.escape(p.name)}</span><input type="checkbox" data-prop="${ui.escape(p.name)}" ${val ? "checked" : ""}/></label>`;
      } else if (p.type === "select") {
        html += `<label class="field"><span>${ui.escape(p.name)}</span><select class="select" data-prop="${ui.escape(p.name)}">${p.options.map(o => `<option ${o === val ? "selected" : ""}>${ui.escape(o)}</option>`).join("")}</select></label>`;
      } else if (p.type === "text") {
        html += `<label class="field"><span>${ui.escape(p.name)}</span><textarea class="input" rows="4" data-prop="${ui.escape(p.name)}">${ui.escape(val)}</textarea></label>`;
      } else {
        html += `<label class="field"><span>${ui.escape(p.name)}</span><input class="input" data-prop="${ui.escape(p.name)}" value="${ui.escape(val)}"/></label>`;
      }
    });
    // style fields
    const s = node.style || {};
    html += `<div class="palette-head" style="margin:8px 0">Style</div>`;
    ["background_color", "color", "padding", "text_align"].forEach(k => {
      html += `<label class="field"><span>${ui.escape(k)}</span><input class="input" data-style="${ui.escape(k)}" value="${ui.escape(s[k] || "")}"/></label>`;
    });
    inspectorBody.innerHTML = html;
    inspectorBody.querySelectorAll("[data-prop]").forEach(el => el.addEventListener("input", () => {
      const name = el.dataset.prop;
      const def2 = def.props.find(pp => pp.name === name);
      node.props[name] = def2 && def2.type === "boolean" ? el.checked : el.value;
      renderCanvas(); select(node.id);
    }));
    inspectorBody.querySelectorAll("[data-style]").forEach(el => el.addEventListener("input", () => {
      node.style[el.dataset.style] = el.value; renderCanvas(); select(node.id);
    }));
  }

  // ----- save & preview -----
  saveBtn.addEventListener("click", async () => {
    saveBtn.disabled = true;
    try {
      await api.put(`/api/v1/page-builder/documents/${cid}`, { document: doc, css: null });
      ui.toast("Page saved", "success");
    } catch (e) { ui.toast(e.message, "error"); }
    saveBtn.disabled = false;
  });

  previewBtn.addEventListener("click", async () => {
    const modal = document.getElementById("previewModal");
    try {
      const res = await api.post("/api/v1/page-builder/render", { document: doc });
      const frame = document.getElementById("previewFrame");
      const docHtml = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Inter,Arial,sans-serif;margin:0;padding:24px;color:#1a1d24}.pb-row{display:flex;gap:16px;flex-wrap:wrap}.pb-column{flex:1;min-width:200px}.pb-button{display:inline-block;padding:8px 16px;border-radius:6px;background:#2a4ef5;color:#fff;text-decoration:none}img{max-width:100%}figure{margin:0}</style></head><body>${res.html}</body></html>`;
      frame.srcdoc = docHtml;
      modal.hidden = false;
    } catch (e) { ui.toast(e.message, "error"); }
  });
  document.querySelectorAll("[data-close]").forEach(el => el.addEventListener("click", () => { document.getElementById("previewModal").hidden = true; }));

  renderCanvas();
})();
