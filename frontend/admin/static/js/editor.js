/* Content editor: create / edit / save / revisions. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const cid = window.__CONTENT_ID__;
  const els = {
    title: document.getElementById("fldTitle"),
    body: document.getElementById("fldBody"),
    status: document.getElementById("fldStatus"),
    slug: document.getElementById("fldSlug"),
    excerpt: document.getElementById("fldExcerpt"),
    site: document.getElementById("fldSite"),
    type: document.getElementById("fldType"),
    tags: document.getElementById("fldTags"),
    save: document.getElementById("saveBtn"),
    saveDraft: document.getElementById("saveDraftBtn"),
    openBuilder: document.getElementById("openBuilder"),
    revCard: document.getElementById("revisionsCard"),
    revList: document.getElementById("revisionList"),
  };

  // Populate sites.
  let sites = [];
  try {
    sites = await api.get("/api/v1/sites");
    els.site.innerHTML = sites.map(s => `<option value="${s.id}">${ui.escape(s.name)}</option>`).join("");
  } catch (e) { ui.toast(e.message, "error"); }

  let current = null;
  if (cid) {
    try {
      current = await api.get(`/api/v1/content/${cid}`);
      els.title.value = current.title || "";
      els.body.value = current.body || "";
      els.status.value = current.status || "draft";
      els.slug.value = current.slug || "";
      els.excerpt.value = current.excerpt || "";
      els.site.value = current.site_id;
      els.type.value = current.type || "post";
      els.tags.value = (current.tags || []).join(", ");
      if (current.type === "page") {
        els.openBuilder.hidden = false;
        els.openBuilder.href = `/admin/builder/${cid}`;
      }
      loadRevisions(cid);
    } catch (e) { ui.toast("Failed to load content: " + e.message, "error"); }
  } else if (sites.length) {
    els.site.value = sites[0].id;
  }

  async function loadRevisions(id) {
    try {
      const revs = await api.get(`/api/v1/content/${id}/revisions`);
      if (!revs.length) return;
      els.revCard.hidden = false;
      els.revList.innerHTML = revs.map(r => `
        <li><span>v${r.version} · ${ui.fmtDate(r.created_at)}</span>
          <button class="btn btn-sm" data-rev="${r.id}">Restore</button></li>`).join("");
      els.revList.querySelectorAll("button[data-rev]").forEach(b => b.addEventListener("click", async () => {
        if (!confirm("Restore this revision? Current content will be snapshotted first.")) return;
        try {
          const restored = await api.post(`/api/v1/content/${id}/revisions/${b.dataset.rev}/restore`);
          els.title.value = restored.title; els.body.value = restored.body || "";
          els.status.value = restored.status; els.slug.value = restored.slug;
          ui.toast("Revision restored", "success");
          loadRevisions(id);
        } catch (e) { ui.toast(e.message, "error"); }
      }));
    } catch (_) {}
  }

  function gather(status) {
    return {
      site_id: parseInt(els.site.value, 10),
      type: els.type.value,
      title: els.title.value.trim(),
      slug: els.slug.value.trim() || undefined,
      excerpt: els.excerpt.value.trim() || undefined,
      body: els.body.value,
      status: status || els.status.value,
      tag_names: els.tags.value.split(",").map(t => t.trim()).filter(Boolean),
    };
  }

  async function save(asDraft) {
    const payload = gather(asDraft ? "draft" : null);
    if (!payload.title) { ui.toast("Title is required", "error"); return; }
    try {
      let saved;
      if (current) {
        const body = { ...payload };
        delete body.site_id; delete body.type;
        saved = await api.patch(`/api/v1/content/${current.id}`, body);
      } else {
        saved = await api.post("/api/v1/content", payload);
      }
      current = saved;
      els.slug.value = saved.slug;
      els.status.value = saved.status;
      ui.toast("Saved", "success");
      if (!cid) { window.location.replace(`/admin/content/${saved.id}/edit`); }
      else { loadRevisions(saved.id); }
    } catch (e) { ui.toast(e.message, "error"); }
  }

  els.save.addEventListener("click", () => save(false));
  els.saveDraft.addEventListener("click", () => save(true));
})();
