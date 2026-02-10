/* ================= FAKE JSON API ================= */

function getUsers() {
  return JSON.parse(localStorage.getItem("users")) || [];
}

function saveUsers(users) {
  localStorage.setItem("users", JSON.stringify(users));
}

//* ================= SIGN UP ================= */

function signup() {
  const name = document.getElementById("name").value.trim();
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;
  const msg = document.getElementById("msg");

  fetch("/api/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password })
  })
  .then(res => res.json())
  .then(data => {
    if (data.error) {
      msg.innerText = data.error;
    } else {
      msg.innerText = "Signup successful! Redirecting...";
      setTimeout(() => location.href = "login.html", 1200);
    }
  });
}

/* ================= LOGIN ================= */

function login() {
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;
  const msg = document.getElementById("msg");

  fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password })
  })
  .then(res => res.json())
  .then(data => {
    if (data.error) {
      msg.innerText = data.error;
    } else {
      sessionStorage.setItem("user", JSON.stringify(data.user));
      location.href = "../index.html";
    }
  });
}

/* ================= AUTH GUARD ================= */

function requireAuth() {
  const user = sessionStorage.getItem("user");
  if (!user) {
    location.href = "auth/login.html";
  }
}

function logout() {
  sessionStorage.clear();
  location.href = "auth/login.html";
}
