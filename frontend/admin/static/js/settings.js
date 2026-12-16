/* Settings + system info. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const info = document.getElementById("sysInfo");
  try {
    const [health, me, sites, roles] = await Promise.all([
      api.get("/health"),
      api.get("/api/v1/auth/me").catch(() => null),
      api.get("/api/v1/sites").catch(() => []),
      api.get("/api/v1/roles").catch(() => []),
    ]);
    info.innerHTML = `
      <table class="table" style="margin:0">
        <tr><th>Version</th><td>${ui.escape(health.version)}</td></tr>
        <tr><th>Status</th><td>${ui.escape(health.status)}</td></tr>
        <tr><th>Signed in as</th><td>${me ? ui.escape(me.username) : "—"}</td></tr>
        <tr><th>Permissions</th><td>${me ? me.permissions.length : 0}</td></tr>
        <tr><th>Sites</th><td>${sites.length}</td></tr>
        <tr><th>Roles</th><td>${roles.length}</td></tr>
      </table>`;
  } catch (e) { info.innerHTML = `<p class="empty">${ui.escape(e.message)}</p>`; }
})();
