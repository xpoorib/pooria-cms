/* First-run installer logic. */
document.getElementById("setupForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const hint = document.getElementById("setupHint");
  hint.textContent = "";
  const btn = form.querySelector("button[type=submit]");
  btn.disabled = true;
  btn.textContent = "Installing…";
  try {
    const d = Object.fromEntries(new FormData(form));
    await PooriaAPI.post("/api/v1/auth/setup", d);
    window.location.href = "/admin/dashboard";
  } catch (err) {
    hint.textContent = err.message;
    btn.disabled = false;
    btn.textContent = "Create admin & install";
  }
});
