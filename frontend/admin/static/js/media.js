/* Media library: list + upload. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const grid = document.getElementById("mediaGrid");
  const input = document.getElementById("uploadInput");
  let siteId = null;

  async function init() {
    try {
      const sites = await api.get("/api/v1/sites");
      if (!sites.length) { grid.innerHTML = '<div class="empty">No sites yet.</div>'; return; }
      siteId = sites[0].id;
      await load();
    } catch (e) { grid.innerHTML = `<div class="empty">${ui.escape(e.message)}</div>`; }
  }

  async function load() {
    grid.innerHTML = '<div class="empty">Loading…</div>';
    try {
      const items = await api.get(`/api/v1/media?site_id=${siteId}`);
      if (!items.length) { grid.innerHTML = '<div class="empty">No media yet. Upload a file.</div>'; return; }
      grid.innerHTML = items.map(m => {
        const isImg = m.mime_type && m.mime_type.startsWith("image/");
        const thumb = isImg ? `<img src="/media-files/${m.site_id}/${m.filename}" alt="${ui.escape(m.alt_text || "")}" />` : `<div class="media-icon">📄</div>`;
        return `<div class="media-item" data-id="${m.id}">${thumb}<div class="media-meta">${ui.escape(m.original_filename)}</div></div>`;
      }).join("");
      grid.querySelectorAll(".media-item").forEach(el => el.addEventListener("click", () => {
        const m = items.find(x => x.id == el.dataset.id);
        alert(`${m.original_filename}\nType: ${m.mime_type}\nSize: ${(m.size_bytes/1024).toFixed(1)} KB\nURL: ${m.url}`);
      }));
    } catch (e) { grid.innerHTML = `<div class="empty">${ui.escape(e.message)}</div>`; }
  }

  async function uploadFiles(files) {
    if (!siteId) { ui.toast("No site selected", "error"); return; }
    for (const file of files) {
      try {
        const form = new FormData();
        form.append("file", file);
        await fetch(`/api/v1/media?site_id=${siteId}`, { method: "POST", body: form, credentials: "same-origin" });
        ui.toast(`Uploaded ${file.name}`, "success");
      } catch (e) { ui.toast(`Failed: ${file.name}`, "error"); }
    }
    await load();
  }
  input.addEventListener("change", () => uploadFiles(input.files));
  init();
})();
