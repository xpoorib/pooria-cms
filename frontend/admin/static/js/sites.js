/* Sites management. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const body = document.getElementById("sitesBody");
  const newBtn = document.getElementById("newSiteBtn");

  async function load() {
    body.innerHTML = '<tr><td colspan="6" class="empty">Loading…</td></tr>';
    try {
      const sites = await api.get("/api/v1/sites");
      if (!sites.length) { body.innerHTML = '<tr><td colspan="6" class="empty">No sites.</td></tr>'; return; }
      body.innerHTML = sites.map(s => `
        <tr>
          <td><strong>${ui.escape(s.name)}</strong></td>
          <td><code>${ui.escape(s.slug)}</code></td>
          <td>${s.is_default ? '<span class="badge badge-yes">Default</span>' : '—'}</td>
          <td>${s.is_active ? '<span class="badge badge-yes">Active</span>' : '<span class="badge badge-no">Inactive</span>'}</td>
          <td>${ui.escape(s.locale)}</td>
          <td class="col-actions">${s.is_default ? "" : `<button class="btn btn-sm btn-danger" data-del="${s.id}">Delete</button>`}</td>
        </tr>`).join("");
      body.querySelectorAll("[data-del]").forEach(b => b.onclick = async () => {
        if (!confirm("Delete this site and all its content?")) return;
        try { await api.del(`/api/v1/sites/${b.dataset.del}`); ui.toast("Site deleted", "success"); load(); }
        catch (e) { ui.toast(e.message, "error"); }
      });
    } catch (e) { body.innerHTML = `<tr><td colspan="6" class="empty">${ui.escape(e.message)}</td></tr>`; }
  }

  newBtn.onclick = () => {
    const name = prompt("Site name:"); if (!name) return;
    const slug = prompt("Slug (lowercase, hyphens):"); if (!slug) return;
    api.post("/api/v1/sites", { name, slug }).then(() => { ui.toast("Site created", "success"); load(); }).catch(e => ui.toast(e.message, "error"));
  };
  load();
})();
