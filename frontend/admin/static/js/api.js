/* POORIA CMS admin client — shared API + UI utilities.
   All requests use relative URLs and the signed session cookie. */
(function () {
  "use strict";

  const api = {
    async request(path, opts = {}) {
      const cfg = {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
        ...opts,
      };
      if (cfg.body && !(cfg.body instanceof FormData) && !cfg.headers["Content-Type"]) {
        cfg.headers["Content-Type"] = "application/json";
        cfg.body = JSON.stringify(cfg.body);
      }
      const res = await fetch(path, cfg);
      const ctype = res.headers.get("content-type") || "";
      const isJson = ctype.includes("application/json");
      const payload = isJson ? await res.json() : await res.text();
      if (!res.ok) {
        const msg = (isJson && payload && payload.error && payload.error.message) || `Request failed (${res.status})`;
        const err = new Error(msg);
        err.status = res.status;
        err.body = payload;
        throw err;
      }
      return payload;
    },
    get(p) { return this.request(p); },
    post(p, body) { return this.request(p, { method: "POST", body }); },
    put(p, body) { return this.request(p, { method: "PUT", body }); },
    patch(p, body) { return this.request(p, { method: "PATCH", body }); },
    del(p) { return this.request(p, { method: "DELETE" }); },
  };

  const ui = {
    toast(message, kind = "") {
      const stack = document.getElementById("toastStack");
      if (!stack) { alert(message); return; }
      const el = document.createElement("div");
      el.className = "toast " + kind;
      el.textContent = message;
      stack.appendChild(el);
      setTimeout(() => el.remove(), 3200);
    },
    q(query) { return document.querySelector(query); },
    qall(query) { return Array.from(document.querySelectorAll(query)); },
    escape(str) {
      const d = document.createElement("div");
      d.textContent = str == null ? "" : String(str);
      return d.innerHTML;
    },
    fmtDate(iso) {
      if (!iso) return "—";
      const d = new Date(iso);
      return isNaN(d) ? iso : d.toLocaleString(undefined, { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
    },
    badge(status) {
      const cls = { published: "badge-published", draft: "badge-draft", pending: "badge-pending", scheduled: "badge-scheduled", trash: "badge-trash" }[status] || "badge-draft";
      return `<span class="badge ${cls}">${ui.escape(status)}</span>`;
    },
  };

  // Auth bootstrap: load current user + wire global chrome.
  async function bootstrap() {
    const theme = localStorage.getItem("pooria-theme");
    if (theme) document.documentElement.setAttribute("data-theme", theme);
    const toggle = document.getElementById("themeToggle");
    if (toggle) toggle.addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("pooria-theme", next);
    });
    const menu = document.getElementById("menuToggle");
    const sidebar = document.getElementById("sidebar");
    if (menu && sidebar) menu.addEventListener("click", () => sidebar.classList.toggle("open"));

    // Highlight active nav.
    const view = window.__VIEW__;
    if (view) document.querySelectorAll(".sidebar-nav a").forEach(a => {
      if (a.dataset.view === view) a.classList.add("active");
    });

    // Load user chip.
    const nameEl = document.getElementById("userName");
    const avatarEl = document.getElementById("userAvatar");
    if (nameEl) {
      try {
        const me = await api.get("/api/v1/auth/me");
        nameEl.textContent = me.display_name || me.username;
        avatarEl.textContent = (me.display_name || me.username || "?").charAt(0).toUpperCase();
        if (!me.permissions.includes("*") && !me.permissions.includes("settings.manage")) {
          const link = document.querySelector('.sidebar-nav a[data-view="settings"]');
          if (link) link.style.display = "none";
        }
      } catch (e) {
        if (nameEl) nameEl.textContent = "Guest";
      }
    }
    // Sign out via API then redirect.
    const logout = document.getElementById("logoutBtn");
    if (logout) logout.addEventListener("click", async (e) => {
      e.preventDefault();
      try { await api.post("/api/v1/auth/logout"); } catch (_) {}
      window.location.href = "/admin/login";
    });
  }

  window.PooriaAPI = api;
  window.PooriaUI = ui;
  document.addEventListener("DOMContentLoaded", bootstrap);
})();
