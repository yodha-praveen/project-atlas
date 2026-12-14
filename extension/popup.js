const DEFAULT_API_BASE = "https://kinetrole.duckdns.org";

const loginView = document.getElementById("loginView");
const appView = document.getElementById("appView");
const logoutBtn = document.getElementById("logoutBtn");
const loginForm = document.getElementById("loginForm");
const apiBaseInput = document.getElementById("apiBaseInput");
const emailInput = document.getElementById("emailInput");
const passwordInput = document.getElementById("passwordInput");
const userLabel = document.getElementById("userLabel");
const tabTitleEl = document.getElementById("tabTitle");
const tabUrlEl = document.getElementById("tabUrl");
const importBtn = document.getElementById("importBtn");
const autofillBtn = document.getElementById("autofillBtn");
const whyUsBtn = document.getElementById("whyUsBtn");
const statusBox = document.getElementById("statusBox");

let currentTab = null;

function showStatus(message, isError = false) {
  statusBox.textContent = message;
  statusBox.classList.remove("hidden", "error");
  if (isError) statusBox.classList.add("error");
}

function clearStatus() {
  statusBox.classList.add("hidden");
}

async function getConfig() {
  const data = await chrome.storage.local.get(["apiBase", "accessToken"]);
  return {
    apiBase: (data.apiBase || DEFAULT_API_BASE).replace(/\/+$/, ""),
    accessToken: data.accessToken || "",
  };
}

async function apiFetch(path, options = {}) {
  const { apiBase, accessToken } = await getConfig();
  const headers = {
    "Content-Type": "application/json",
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
    ...(options.headers || {}),
  };
  const res = await fetch(`${apiBase}${path}`, { ...options, headers });
  const text = await res.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = null;
  }
  if (!res.ok) {
    throw new Error(json?.detail || `Request failed (${res.status})`);
  }
  return json;
}

async function loadActiveTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  currentTab = tab || null;
  tabTitleEl.textContent = tab?.title || "Current page";
  tabUrlEl.textContent = tab?.url || "";
}

async function showAppOrLogin() {
  const { apiBase, accessToken } = await getConfig();
  apiBaseInput.value = apiBase;
  if (!accessToken) {
    loginView.classList.remove("hidden");
    appView.classList.add("hidden");
    logoutBtn.classList.add("hidden");
    return;
  }
  try {
    const user = await apiFetch("/api/v1/users/me");
    userLabel.textContent = `Signed in as ${user.full_name}`;
    loginView.classList.add("hidden");
    appView.classList.remove("hidden");
    logoutBtn.classList.remove("hidden");
  } catch {
    await chrome.storage.local.remove("accessToken");
    loginView.classList.remove("hidden");
    appView.classList.add("hidden");
    logoutBtn.classList.add("hidden");
  }
}

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearStatus();
  const apiBase = apiBaseInput.value.trim().replace(/\/+$/, "");
  await chrome.storage.local.set({ apiBase });
  try {
    const tokens = await apiFetch("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: emailInput.value.trim(),
        password: passwordInput.value,
      }),
    });
    await chrome.storage.local.set({ accessToken: tokens.access_token });
    passwordInput.value = "";
    await showAppOrLogin();
    showStatus("Connected to KinetRole.");
  } catch (err) {
    showStatus(err.message, true);
  }
});

logoutBtn.addEventListener("click", async () => {
  await chrome.storage.local.remove("accessToken");
  clearStatus();
  await showAppOrLogin();
});

importBtn.addEventListener("click", async () => {
  if (!currentTab?.url) {
    showStatus("No active tab URL found.", true);
    return;
  }
  clearStatus();
  importBtn.disabled = true;
  try {
    const [{ result: pageSnippet }] = await chrome.scripting.executeScript({
      target: { tabId: currentTab.id },
      func: () => ({
        title: document.querySelector("h1")?.innerText?.trim() || document.title,
        text: (document.body?.innerText || "").slice(0, 6000),
      }),
    });
    const { apiBase } = await getConfig();
    const res = await apiFetch("/api/v1/opportunities/import-url", {
      method: "POST",
      body: JSON.stringify({
        url: currentTab.url,
        title: pageSnippet?.title || currentTab.title,
        description: pageSnippet?.text || undefined,
      }),
    });
    await chrome.tabs.create({
      url: `${apiBase}/opportunities/${res.opportunity.id}`,
    });
    showStatus("Imported! Opening KinetRole evaluation...");
  } catch (err) {
    showStatus(err.message, true);
  } finally {
    importBtn.disabled = false;
  }
});

autofillBtn.addEventListener("click", async () => {
  if (!currentTab?.id) return;
  clearStatus();
  autofillBtn.disabled = true;
  try {
    const [user, profile] = await Promise.all([
      apiFetch("/api/v1/users/me"),
      apiFetch("/api/v1/profiles/me"),
    ]);
    const fullName = user.full_name || "";
    const parts = fullName.trim().split(/\s+/);
    const fillPayload = {
      fullName,
      firstName: parts[0] || "",
      lastName: parts.slice(1).join(" "),
      email: user.email || "",
      location: profile.location || "",
      githubUrl: profile.github_username
        ? `https://github.com/${profile.github_username}`
        : "",
      portfolioUrl: profile.portfolio_url || "",
      headline: profile.headline || "",
    };

    const [{ result: filledCount }] = await chrome.scripting.executeScript({
      target: { tabId: currentTab.id },
      args: [fillPayload],
      func: (data) => {
        const setVal = (el, val) => {
          if (!val || el.value) return false;
          const proto =
            el.tagName === "TEXTAREA"
              ? HTMLTextAreaElement.prototype
              : HTMLInputElement.prototype;
          const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
          if (setter) setter.call(el, val);
          else el.value = val;
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
          return true;
        };
        const labelText = (el) => {
          const id = el.id;
          const lbl = id ? document.querySelector(`label[for="${CSS.escape(id)}"]`) : null;
          const parentLbl = el.closest("label");
          return [
            el.name,
            el.id,
            el.placeholder,
            el.getAttribute("aria-label"),
            lbl?.innerText,
            parentLbl?.innerText,
          ]
            .filter(Boolean)
            .join(" ")
            .toLowerCase();
        };

        let count = 0;
        const fields = document.querySelectorAll(
          'input:not([type="hidden"]):not([type="file"]):not([type="submit"]):not([type="button"]):not([type="checkbox"]):not([type="radio"]), textarea',
        );
        for (const el of fields) {
          const hint = labelText(el);
          if (/first.?name/.test(hint) && setVal(el, data.firstName)) count++;
          else if (/last.?name/.test(hint) && setVal(el, data.lastName)) count++;
          else if (/full.?name|\bname\b/.test(hint) && !/company/.test(hint) && setVal(el, data.fullName)) count++;
          else if ((el.type === "email" || /email/.test(hint)) && setVal(el, data.email)) count++;
          else if (/github/.test(hint) && setVal(el, data.githubUrl)) count++;
          else if (/portfolio|website|linkedin|url/.test(hint) && setVal(el, data.portfolioUrl || data.githubUrl)) count++;
          else if (/location|city/.test(hint) && setVal(el, data.location)) count++;
        }
        return count;
      },
    });
    showStatus(`Auto-filled ${filledCount} field(s). Review before submitting.`);
  } catch (err) {
    showStatus(err.message, true);
  } finally {
    autofillBtn.disabled = false;
  }
});

whyUsBtn.addEventListener("click", async () => {
  if (!currentTab?.url || !currentTab?.id) return;
  clearStatus();
  whyUsBtn.disabled = true;
  try {
    const [{ result: pageSnippet }] = await chrome.scripting.executeScript({
      target: { tabId: currentTab.id },
      func: () => ({
        title: document.querySelector("h1")?.innerText?.trim() || document.title,
        text: (document.body?.innerText || "").slice(0, 6000),
      }),
    });
    const imported = await apiFetch("/api/v1/opportunities/import-url", {
      method: "POST",
      body: JSON.stringify({
        url: currentTab.url,
        title: pageSnippet?.title || currentTab.title,
        description: pageSnippet?.text || undefined,
      }),
    });
    const cover = await apiFetch(
      `/api/v1/opportunities/${imported.opportunity.id}/cover-letter`,
      { method: "POST", body: JSON.stringify({ tone: "concise" }) },
    );
    await navigator.clipboard?.writeText(cover.why_us_answer);
    const [{ result: inserted }] = await chrome.scripting.executeScript({
      target: { tabId: currentTab.id },
      args: [cover.why_us_answer],
      func: (answer) => {
        const textareas = document.querySelectorAll("textarea");
        for (const ta of textareas) {
          const hint = [
            ta.name,
            ta.id,
            ta.placeholder,
            ta.getAttribute("aria-label"),
            ta.closest("label")?.innerText,
          ]
            .filter(Boolean)
            .join(" ")
            .toLowerCase();
          if (/why|cover|note|about|interest|additional/.test(hint) && !ta.value) {
            const setter = Object.getOwnPropertyDescriptor(
              HTMLTextAreaElement.prototype,
              "value",
            )?.set;
            if (setter) setter.call(ta, answer);
            else ta.value = answer;
            ta.dispatchEvent(new Event("input", { bubbles: true }));
            ta.dispatchEvent(new Event("change", { bubbles: true }));
            return true;
          }
        }
        return false;
      },
    });
    showStatus(
      inserted
        ? "Filled 'Why Us?' textarea & copied to clipboard."
        : "Copied 'Why Us?' answer to clipboard (paste into form).",
    );
  } catch (err) {
    showStatus(err.message, true);
  } finally {
    whyUsBtn.disabled = false;
  }
});

loadActiveTab().then(showAppOrLogin);
