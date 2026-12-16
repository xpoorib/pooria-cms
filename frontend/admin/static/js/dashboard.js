/* Dashboard: gather summary statistics. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };

  async function count(path, key) {
    try {
      const data = await api.get(path);
      const list = Array.isArray(data) ? data : (data.items || []);
      set(key, list.length);
    } catch (e) { set(key, "—"); }
  }
  await count("/api/v1/sites", "statSites");
  await count("/api/v1/users", "statUsers");
  // Pages/posts require a site; use the first site.
  try {
    const sites = await api.get("/api/v1/sites");
    if (sites.length) {
      const sid = sites[0].id;
      const pages = await api.get(`/api/v1/content?site_id=${sid}&type=page&limit=1`);
      const posts = await api.get(`/api/v1/content?site_id=${sid}&type=post&limit=1`);
      set("statPages", pages.length);
      set("statPosts", posts.length);
    } else {
      set("statPages", 0); set("statPosts", 0);
    }
  } catch (e) { set("statPages", "—"); set("statPosts", "—"); }
})();
