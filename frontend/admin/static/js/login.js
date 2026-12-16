/* Login page logic. */
document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const hint = document.getElementById("loginHint");
  hint.textContent = "";
  const btn = form.querySelector("button[type=submit]");
  btn.disabled = true;
  btn.textContent = "Signing in…";
  try {
    const { email, password } = Object.fromEntries(new FormData(form));
    await PooriaAPI.post("/api/v1/auth/login", { email, password });
    window.location.href = "/admin/dashboard";
  } catch (err) {
    hint.textContent = err.message;
    btn.disabled = false;
    btn.textContent = "Sign in";
  }
});
