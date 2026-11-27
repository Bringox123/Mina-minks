// Studio sign-in with Firebase Auth (STUDIO_AUTH_BACKEND=firebase, FIREBASE_HANDOFF.md §6).

const FIREBASE_APP_URL = "https://www.gstatic.com/firebasejs/11.1.0/firebase-app.js";
const FIREBASE_AUTH_URL = "https://www.gstatic.com/firebasejs/11.1.0/firebase-auth.js";

function readCsrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  if (match) return decodeURIComponent(match[1]);
  return document.querySelector("[name=csrfmiddlewaretoken]")?.value || "";
}

function createField({ id, name, label, type, autocomplete, autofocus = false }) {
  const wrap = document.createElement("div");
  wrap.className = "field";

  const labelEl = document.createElement("label");
  labelEl.className = "field__label";
  labelEl.htmlFor = id;
  labelEl.textContent = label;

  const input = document.createElement("input");
  input.className = "field__input";
  input.id = id;
  input.name = name;
  input.type = type;
  input.autocomplete = autocomplete;
  input.required = true;
  if (autofocus) input.autofocus = true;

  wrap.append(labelEl, input);
  return { wrap, input };
}

function mapAuthError(err) {
  const code = err && typeof err.code === "string" ? err.code : "";
  switch (code) {
    case "auth/invalid-credential":
    case "auth/wrong-password":
    case "auth/user-not-found":
    case "auth/invalid-email":
      return "That email or password isn't right.";
    case "auth/user-disabled":
      return "This studio account has been disabled.";
    case "auth/too-many-requests":
      return "Too many sign-in attempts. Wait a moment and try again.";
    case "auth/network-request-failed":
      return "Network error reaching Firebase. Check your connection and try again.";
    default:
      if (code.startsWith("auth/")) {
        return "Sign-in failed. Check your email and password and try again.";
      }
      return "Could not complete sign-in. Check your connection and try again.";
  }
}

async function initStudioLogin(root) {
  const errorEl = root.querySelector("[data-error]");
  if (!errorEl) return;
  if (!errorEl.id) errorEl.id = "firebase-login-error";

  const showError = (message) => {
    errorEl.textContent = message;
    errorEl.hidden = false;
  };

  const clearError = () => {
    errorEl.textContent = "";
    errorEl.hidden = true;
  };

  if (!root.dataset.apiKey) {
    showError("Firebase sign-in isn't configured yet (FIREBASE_WEB_API_KEY is empty).");
    return;
  }

  let initializeApp;
  let getAuth;
  let signInWithEmailAndPassword;
  let signOut;
  let connectAuthEmulator;
  try {
    const [appMod, authMod] = await Promise.all([
      import(FIREBASE_APP_URL),
      import(FIREBASE_AUTH_URL),
    ]);
    ({ initializeApp } = appMod);
    ({ getAuth, signInWithEmailAndPassword, signOut, connectAuthEmulator } = authMod);
  } catch {
    showError("Could not load Firebase sign-in. Check your connection and reload.");
    return;
  }

  const firebaseConfig = { apiKey: root.dataset.apiKey };
  if (root.dataset.authDomain) firebaseConfig.authDomain = root.dataset.authDomain;
  if (root.dataset.projectId) firebaseConfig.projectId = root.dataset.projectId;

  const app = initializeApp(firebaseConfig);
  const auth = getAuth(app);

  const useEmulator =
    new URLSearchParams(window.location.search).get("authEmulator") === "1" ||
    root.dataset.apiKey === "demo-key";
  if (useEmulator) {
    connectAuthEmulator(auth, "http://127.0.0.1:9099", { disableWarnings: true });
  }

  const form = document.createElement("form");
  form.className = "stack";
  form.noValidate = true;

  const emailField = createField({
    id: "studio-email",
    name: "email",
    label: "Email",
    type: "email",
    autocomplete: "email",
    autofocus: true,
  });
  const passwordField = createField({
    id: "studio-password",
    name: "password",
    label: "Password",
    type: "password",
    autocomplete: "current-password",
  });

  const submitBtn = document.createElement("button");
  submitBtn.className = "btn btn--primary";
  submitBtn.type = "submit";
  submitBtn.textContent = "Sign in";

  const setFieldErrors = (invalidInputs) => {
    for (const input of [emailField.input, passwordField.input]) {
      if (invalidInputs.includes(input)) {
        input.setAttribute("aria-invalid", "true");
        input.setAttribute("aria-describedby", errorEl.id);
      } else {
        input.removeAttribute("aria-invalid");
        input.removeAttribute("aria-describedby");
      }
    }
  };

  for (const input of [emailField.input, passwordField.input]) {
    input.addEventListener("input", () => {
      if (input.hasAttribute("aria-invalid")) {
        input.removeAttribute("aria-invalid");
        input.removeAttribute("aria-describedby");
      }
    });
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();
    setFieldErrors([]);

    const email = emailField.input.value.trim();
    const password = passwordField.input.value;
    if (!email || !password) {
      const missing = [];
      if (!email) missing.push(emailField.input);
      if (!password) missing.push(passwordField.input);
      setFieldErrors(missing);
      showError("Enter your studio email and password.");
      missing[0].focus();
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Signing in…";
    let signedInUser = false;
    let redirected = false;

    try {
      const cred = await signInWithEmailAndPassword(auth, email, password);
      signedInUser = true;
      const idToken = await cred.user.getIdToken();

      const response = await fetch("/studio/session", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          "X-CSRFToken": readCsrfToken(),
        },
        body: JSON.stringify({ id_token: idToken }),
      });

      let payload = null;
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }

      if (response.ok) {
        redirected = true;
        window.location.assign(root.dataset.next || "/studio/");
        return;
      }

      await signOut(auth).catch(() => {});
      signedInUser = false;
      const serverMessage = payload && payload.error && payload.error.message;
      const fallback =
        response.status >= 500
          ? "Something went wrong on our side. Please try again."
          : "That account can't use the studio.";
      showError(serverMessage || fallback);
      setFieldErrors([emailField.input, passwordField.input]);
    } catch (err) {
      if (signedInUser) {
        await signOut(auth).catch(() => {});
      }
      showError(mapAuthError(err));
      setFieldErrors([emailField.input, passwordField.input]);
    } finally {
      if (!redirected) {
        submitBtn.disabled = false;
        submitBtn.textContent = "Sign in";
      }
    }
  });

  form.append(emailField.wrap, passwordField.wrap, submitBtn);
  root.append(form);
}

const root = document.getElementById("firebase-login");
if (root) {
  initStudioLogin(root);
}
