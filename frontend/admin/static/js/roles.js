/* Roles & permissions management. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const body = document.getElementById("rolesBody");
  const newBtn = document.getElementById("newRoleBtn");
  const ALL_PERMS = [
    "users.view", "users.manage", "roles.manage", "sites.view", "sites.manage",
    "content.view", "content.create", "content.edit_own", "content.edit_any",
    "content.publish", "content.delete", "media.view", "media.manage",
    "themes.manage", "plugins.manage", "settings.manage", "backup.manage",
    "seo.manage", "commerce.manage",
  ];

  async function load() {
    body.innerHTML = '<tr><td colspan="5" class="empty">Loading…</td></tr>';
    try {
      const roles = await api.get("/api/v1/roles");
      if (!roles.length) { body.innerHTML = '<tr><td colspan="5" class="empty">No roles.</td></tr>'; return; }
      body.innerHTML = roles.map(r => `
        <tr>
          <td><strong>${ui.escape(r.label)}</strong><br><code style="font-size:11px;color:var(--fg-faint)">${ui.escape(r.name)}</code></td>
          <td>${ui.escape(r.description || "—")}</td>
          <td>${r.permissions.map(p => `<span class="badge badge-draft" style="margin:1px">${ui.escape(p)}</span>`).join(" ") || "—"}</td>
          <td>${r.is_system ? '<span class="badge badge-yes">System</span>' : '<span class="badge badge-no">Custom</span>'}</td>
          <td class="col-actions">${r.is_system ? "" : `<button class="btn btn-sm btn-danger" data-del="${r.id}">Delete</button>`}</td>
        </tr>`).join("");
      body.querySelectorAll("[data-del]").forEach(b => b.onclick = async () => {
        if (!confirm("Delete this role?")) return;
        try { await api.del(`/api/v1/roles/${b.dataset.del}`); ui.toast("Role deleted", "success"); load(); }
        catch (e) { ui.toast(e.message, "error"); }
      });
    } catch (e) { body.innerHTML = `<tr><td colspan="5" class="empty">${ui.escape(e.message)}</td></tr>`; }
  }

  newBtn.onclick = () => {
    const name = prompt("Role name (e.g. moderator):"); if (!name) return;
    const label = prompt("Label:"); if (!label) return;
    const perms = prompt(`Permissions (comma-separated). Available:\n${ALL_PERMS.join(", ")}`, "content.view,content.edit_own");
    const list = (perms || "").split(",").map(s => s.trim()).filter(Boolean);
    api.post("/api/v1/roles", { name, label, permissions: list }).then(() => { ui.toast("Role created", "success"); load(); }).catch(e => ui.toast(e.message, "error"));
  };
  load();
})();
