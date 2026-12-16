/* Content list with filtering, search, and pagination. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const body = document.getElementById("contentBody");
  const pager = document.getElementById("contentPager");
  const typeSel = document.getElementById("contentTypeFilter");
  const search = document.getElementById("contentSearch");
  let siteId = null;
  let offset = 0;
  const limit = 20;
  let searchTimer = null;

  try {
    const sites = await api.get("/api/v1/sites");
    if (!sites.length) { body.innerHTML = '<tr><td colspan="6" class="empty">No sites yet. Create one first.</td></tr>'; return; }
    siteId = sites[0].id;
  } catch (e) { body.innerHTML = `<tr><td colspan="6" class="empty">${ui.escape(e.message)}</td></tr>`; return; }

  async function load() {
    body.innerHTML = '<tr><td colspan="6" class="empty">Loading…</td></tr>';
    const params = new URLSearchParams({ site_id: siteId, limit, offset });
    params.set("type", typeSel.value);
    if (search.value.trim()) params.set("search", search.value.trim());
    try {
      const rows = await api.get(`/api/v1/content?${params}`);
      if (!rows.length) { body.innerHTML = '<tr><td colspan="6" class="empty">No content found. Click “New” to create one.</td></tr>'; pager.innerHTML = ""; return; }
      body.innerHTML = rows.map(c => `
        <tr>
          <td><strong>${ui.escape(c.title)}</strong></td>
          <td>${ui.escape(c.type)}</td>
          <td>${ui.badge(c.status)}</td>
          <td><code>${ui.escape(c.slug)}</code></td>
          <td>${ui.fmtDate(c.updated_at)}</td>
          <td class="col-actions">
            <a class="btn btn-sm" href="/admin/content/${c.id}/edit">Edit</a>
            ${c.type === "page" ? `<a class="btn btn-sm" href="/admin/builder/${c.id}">Builder</a>` : ""}
          </td>
        </tr>`).join("");
      renderPager(rows.length);
    } catch (e) { body.innerHTML = `<tr><td colspan="6" class="empty">${ui.escape(e.message)}</td></tr>`; }
  }

  function renderPager(count) {
    pager.innerHTML = "";
    if (offset > 0) pager.appendChild(makeBtn("‹ Prev", () => { offset = Math.max(0, offset - limit); load(); }));
    if (count === limit) pager.appendChild(makeBtn("Next ›", () => { offset += limit; load(); }));
  }
  function makeBtn(label, cb) { const b = document.createElement("button"); b.className = "btn btn-sm"; b.textContent = label; b.onclick = cb; return b; }

  typeSel.addEventListener("change", () => { offset = 0; load(); });
  search.addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(() => { offset = 0; load(); }, 300); });
  load();
})();
