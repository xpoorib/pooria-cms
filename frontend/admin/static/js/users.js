/* Users management: list, create, edit, delete. */
(async function () {
  const { PooriaAPI: api, PooriaUI: ui } = window;
  const body = document.getElementById("usersBody");
  const newBtn = document.getElementById("newUserBtn");

  async function load() {
    body.innerHTML = '<tr><td colspan="6" class="empty">Loading…</td></tr>';
    try {
      const users = await api.get("/api/v1/users");
      if (!users.length) { body.innerHTML = '<tr><td colspan="6" class="empty">No users.</td></tr>'; return; }
      body.innerHTML = users.map(u => `
        <tr>
          <td><strong>${ui.escape(u.username)}</strong></td>
          <td>${ui.escape(u.email)}</td>
          <td>${ui.escape(u.display_name || "—")}</td>
          <td>${u.is_superuser ? '<span class="badge badge-yes">Yes</span>' : '<span class="badge badge-no">No</span>'}</td>
          <td>${u.is_active ? '<span class="badge badge-yes">Active</span>' : '<span class="badge badge-trash">Inactive</span>'}</td>
          <td class="col-actions">
            <button class="btn btn-sm" data-edit="${u.id}">Edit</button>
            <button class="btn btn-sm btn-danger" data-del="${u.id}">Delete</button>
          </td>
        </tr>`).join("");
      body.querySelectorAll("[data-edit]").forEach(b => b.onclick = () => editUser(b.dataset.edit, users));
      body.querySelectorAll("[data-del]").forEach(b => b.onclick = () => delUser(b.dataset.del));
    } catch (e) { body.innerHTML = `<tr><td colspan="6" class="empty">${ui.escape(e.message)}</td></tr>`; }
  }

  async function editUser(id, users) {
    const u = users.find(x => x.id == id);
    const displayName = prompt("Display name:", u.display_name || "");
    if (displayName === null) return;
    try {
      await api.patch(`/api/v1/users/${id}`, { display_name: displayName });
      ui.toast("User updated", "success"); load();
    } catch (e) { ui.toast(e.message, "error"); }
  }
  async function delUser(id) {
    if (!confirm("Delete this user?")) return;
    try { await api.del(`/api/v1/users/${id}`); ui.toast("User deleted", "success"); load(); }
    catch (e) { ui.toast(e.message, "error"); }
  }

  newBtn.onclick = () => {
    const email = prompt("Email:"); if (!email) return;
    const username = prompt("Username:"); if (!username) return;
    const password = prompt("Password (min 8 chars):"); if (!password) return;
    api.post("/api/v1/users", { email, username, password }).then(() => { ui.toast("User created", "success"); load(); }).catch(e => ui.toast(e.message, "error"));
  };
  load();
})();
