/**
 * app.js  –  Tesseract Print Price Manager
 * ─────────────────────────────────────────
 * Full-stack frontend: Login → Admin or Hub dashboard with sidebar panel nav.
 *
 * Rules:
 *  - No credentials in this file.
 *  - Backend enforces ALL permissions; frontend role-check is cosmetic only.
 *  - Token stored in localStorage (persists across app/browser restarts until logout).
 */

// ── Config ──────────────────────────────────────────────────────────────
const API = "https://tesseract-print-calculator.onrender.com";   // Render backend

// ── Default rates (matches backend seed exactly) ────────────────────────
const DEFAULTS = {
  electricity_per_hour:  5,
  material_per_gram:     0.75,
  depreciation_per_hour: 1,
  maintenance_per_hour:  2,
  rent_per_hour:         8.5,
  labour_per_job:        60,
  dealer_multiplier:     1.6,
  retail_multiplier:     1.3,
};

// ── Token/session management (persisted in localStorage) ─────────────────
const TOKEN_KEY    = "tesseract_token";
const ROLE_KEY     = "tesseract_role";
const USERNAME_KEY = "tesseract_username";

const Auth = {
  save(token, role, username) {
    localStorage.setItem(TOKEN_KEY,    token);
    localStorage.setItem(ROLE_KEY,     role);
    localStorage.setItem(USERNAME_KEY, username);
  },
  token()     { return localStorage.getItem(TOKEN_KEY); },
  role()      { return localStorage.getItem(ROLE_KEY); },
  username()  { return localStorage.getItem(USERNAME_KEY); },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(ROLE_KEY);
    localStorage.removeItem(USERNAME_KEY);
  },
  isLoggedIn(){ return !!this.token(); },
};


// ── API helper ───────────────────────────────────────────────────────────
async function api(method, path, body = null) {
  const headers = { "Content-Type": "application/json" };
  if (Auth.token()) headers["Authorization"] = `Bearer ${Auth.token()}`;
  const opts = { method, headers };
  if (body) opts.body = JSON.stringify(body);
  const res  = await fetch(`${API}${path}`, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && path !== "/auth/login") {
      logout(data.detail || "Your session has expired. Please log in again.");
    }
    throw new Error(data.detail || `Error ${res.status}`);
  }
  return data;
}


// ── Formatters ───────────────────────────────────────────────────────────
const fmt = {
  currency(v) {
    if (v === null || v === undefined) return "—";
    return "₹" + Number(v).toLocaleString("en-IN", {
      minimumFractionDigits: 2, maximumFractionDigits: 2,
    });
  },
  date(v) {
    if (!v) return "—";
    try { return new Date(v).toLocaleString("en-IN"); } catch { return v; }
  },
};


// ── XSS prevention ──────────────────────────────────────────────────────
function escHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}


// ── Page switching (login / admin / hub) ─────────────────────────────────
function showPage(pageId) {
  document.querySelectorAll(".page").forEach(p => p.classList.remove("active"));
  document.getElementById(pageId).classList.add("active");
}


// ── Panel switching (within a dashboard) ─────────────────────────────────
function showPanel(panelId, navButtons) {
  navButtons.forEach(btn => {
    const id = btn.dataset.panel;
    const el = document.getElementById(id);
    if (el) el.classList.remove("active");
    btn.classList.remove("active");
  });
  const target = document.getElementById(panelId);
  if (target) target.classList.add("active");
  const btn = document.querySelector(`[data-panel="${panelId}"]`);
  if (btn) btn.classList.add("active");
}


// ── Pull-down mobile navigation helper ───────────────────────────────────
function setupPullDownNav({ pageSelector, toggleId, navId, iconId, labelId, onOpen }) {
  const navBtns   = document.querySelectorAll(`${pageSelector} .nav-item`);
  const toggleBtn = document.getElementById(toggleId);
  const navEl     = document.getElementById(navId);
  const iconEl    = document.getElementById(iconId);
  const labelEl   = document.getElementById(labelId);

  const closeMenu = () => {
    if (navEl) navEl.classList.remove("open");
    if (toggleBtn) {
      toggleBtn.classList.remove("open");
      toggleBtn.setAttribute("aria-expanded", "false");
    }
  };

  if (navEl && !navEl.dataset.wired) {
    navEl.dataset.wired = "true";

    navBtns.forEach(btn => {
      btn.addEventListener("click", () => {
        showPanel(btn.dataset.panel, navBtns);
        if (iconEl) iconEl.innerHTML = btn.querySelector(".nav-icon")?.innerHTML || "";
        if (labelEl) labelEl.textContent = btn.querySelector(".nav-label")?.textContent.trim() || btn.textContent.trim();
        closeMenu();
        if (onOpen) onOpen(btn.dataset.panel);
      });
    });

    if (toggleBtn) {
      toggleBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        const isOpen = navEl.classList.toggle("open");
        toggleBtn.classList.toggle("open", isOpen);
        toggleBtn.setAttribute("aria-expanded", String(isOpen));
      });
    }

    document.addEventListener("click", (e) => {
      const sidebar = navEl.closest(".sidebar");
      if (sidebar && !sidebar.contains(e.target)) {
        closeMenu();
      }
    });
  }
}

function resetNavToDefault(pageSelector, defaultPanelId, toggleId, navId, iconId, labelId) {
  const navBtns   = document.querySelectorAll(`${pageSelector} .nav-item`);
  const toggleBtn = document.getElementById(toggleId);
  const navEl     = document.getElementById(navId);
  const iconEl    = document.getElementById(iconId);
  const labelEl   = document.getElementById(labelId);

  showPanel(defaultPanelId, navBtns);
  const defaultBtn = document.querySelector(`${pageSelector} [data-panel="${defaultPanelId}"]`);
  if (defaultBtn) {
    if (iconEl) iconEl.innerHTML = defaultBtn.querySelector(".nav-icon")?.innerHTML || "";
    if (labelEl) labelEl.textContent = defaultBtn.querySelector(".nav-label")?.textContent.trim() || "Calculator";
  }
  if (navEl) navEl.classList.remove("open");
  if (toggleBtn) {
    toggleBtn.classList.remove("open");
    toggleBtn.setAttribute("aria-expanded", "false");
  }
}


// ── UI helpers ───────────────────────────────────────────────────────────
function showError(id, msg) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
}

function hideError(id) {
  const el = document.getElementById(id);
  if (el) { el.classList.add("hidden"); el.textContent = ""; }
}

function showSuccess(id, msg) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
}


// ══════════════════════════════════════════════════════════════════════════
// LOGIN
// ══════════════════════════════════════════════════════════════════════════
function initLogin() {
  const form = document.getElementById("login-form");
  const btn  = document.getElementById("login-btn");
  const txt  = document.getElementById("login-btn-text");
  const spin = document.getElementById("login-spinner");

  // Eye-toggle for login password
  document.getElementById("toggle-login-pw").addEventListener("click", () => {
    const inp = document.getElementById("login-password");
    const isHidden = inp.type === "password";
    inp.type = isHidden ? "text" : "password";
    document.getElementById("toggle-login-pw").textContent = isHidden ? "🙈" : "👁";
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    hideError("login-error");

    const username = document.getElementById("login-username").value.trim();
    const password = document.getElementById("login-password").value;

    if (!username || !password) {
      showError("login-error", "Please enter username and password.");
      return;
    }

    btn.disabled = true;
    txt.textContent = "Signing in…";
    spin.classList.remove("hidden");

    try {
      const data = await api("POST", "/auth/login", { username, password });
      Auth.save(data.access_token, data.role, data.username || username);

      txt.textContent = "Login";
      spin.classList.add("hidden");
      btn.disabled = false;

      if (data.role === "admin") {
        initAdmin();
        showPage("page-admin");
      } else {
        initHub();
        showPage("page-hub");
      }
    } catch (err) {
      txt.textContent = "Login";
      spin.classList.add("hidden");
      btn.disabled = false;
      showError("login-error",
        err.message.includes("fetch")
          ? "Cannot reach server. Is the backend running?"
          : err.message
      );
    }
  });
}


// ══════════════════════════════════════════════════════════════════════════
// ADMIN DASHBOARD
// ══════════════════════════════════════════════════════════════════════════
function initAdmin() {
  const username = Auth.username() || "admin";
  document.getElementById("admin-username-display").textContent = username;
  const avatarEl = document.getElementById("admin-avatar-letter");
  if (avatarEl) avatarEl.textContent = username.charAt(0).toUpperCase();

  // Wire sidebar / mobile pull-down nav
  setupPullDownNav({
    pageSelector: "#page-admin",
    toggleId: "admin-nav-toggle",
    navId: "admin-sidebar-nav",
    iconId: "admin-nav-toggle-icon",
    labelId: "admin-nav-toggle-label",
    onOpen: onAdminPanelOpen,
  });

  // Wire logout (in Account Settings)
  document.getElementById("admin-logout").onclick = logout;

  if (!document.getElementById("page-admin").dataset.wired) {
    document.getElementById("page-admin").dataset.wired = "true";

    // Wire calculator
    initAdminCalc();

    // Wire member creation
    initMemberCreation();

    // Wire all-history filters
    initAdminHistory();

    // Wire pricing
    initPricing();

    // Wire activity
    initActivity();

    // Wire account settings
    initAdminSettings();
  }
}


function onAdminPanelOpen(panelId) {
  switch (panelId) {
    case "admin-members":  loadMembers();      break;
    case "admin-history":  loadAdminHistory();  break;
    case "admin-pricing":  loadPricing();       break;
    case "admin-activity": loadActivity();      break;
    // admin-settings needs no data load — it's purely a form
  }
}


// ── Admin Calculator ─────────────────────────────────────────────────────
function initAdminCalc() {
  document.getElementById("admin-calc-btn").addEventListener("click", async () => {
    const grams = parseFloat(document.getElementById("admin-grams").value);
    const hours = parseFloat(document.getElementById("admin-hours").value);
    hideError("admin-calc-error");

    if (!grams || grams <= 0 || !hours || hours <= 0) {
      showError("admin-calc-error", "Please enter valid grams and hours (must be > 0).");
      return;
    }

    const btn = document.getElementById("admin-calc-btn");
    btn.disabled = true;
    btn.textContent = "Calculating…";

    try {
      const data = await api("POST", "/calculations/", {
        weight_grams: grams, print_hours: hours,
      });

      // Show result, hide placeholder
      document.getElementById("admin-result-placeholder").classList.add("hidden");
      document.getElementById("admin-result-data").classList.remove("hidden");

      // Cost breakdown table
      const cb = data.cost_breakdown || {};
      const rows = [
        ["Electricity",          cb.electricity],
        ["Material",             cb.material],
        ["Machine depreciation", cb.depreciation],
        ["Machine maintenance",  cb.maintenance],
        ["Rent",                 cb.rent],
      ];
      let tableHtml = "";
      for (const [label, val] of rows) {
        tableHtml += `<tr><td>${escHtml(label)}</td><td>${fmt.currency(val)}</td></tr>`;
      }
      tableHtml += `<tr class="sub"><td>Labour</td><td>${fmt.currency(cb.labour)}</td></tr>`;
      document.getElementById("admin-breakdown-table").innerHTML = tableHtml;

      // Prices
      document.getElementById("res-mine").textContent   = fmt.currency(data.mine_price);
      document.getElementById("res-dealer").textContent  = fmt.currency(data.dealer_price);
      document.getElementById("res-retail").textContent  = fmt.currency(data.retail_price);

    } catch (err) {
      showError("admin-calc-error", err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "CALCULATE";
    }
  });
}


// ── Members management ───────────────────────────────────────────────────
function initMemberCreation() {
  document.getElementById("open-create-member-btn").addEventListener("click", () => {
    document.getElementById("create-member-form").classList.toggle("hidden");
  });

  document.getElementById("cancel-create-member").addEventListener("click", () => {
    document.getElementById("create-member-form").classList.add("hidden");
    hideError("create-member-error");
    hideError("create-member-success");
  });

  document.getElementById("create-member-btn").addEventListener("click", async () => {
    const username = document.getElementById("new-member-username").value.trim();
    const password = document.getElementById("new-member-password").value;
    hideError("create-member-error");
    hideError("create-member-success");

    if (!username) { showError("create-member-error", "Please enter a username."); return; }
    if (password.length < 8) { showError("create-member-error", "Password must be at least 8 characters."); return; }

    const btn = document.getElementById("create-member-btn");
    btn.disabled = true;
    btn.textContent = "Creating…";

    try {
      const data = await api("POST", "/users/", { username, password });
      showSuccess("create-member-success", data.message || `Member "${username}" created.`);
      document.getElementById("new-member-username").value = "";
      document.getElementById("new-member-password").value = "";
      loadMembers();
    } catch (err) {
      showError("create-member-error", err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Create Member";
    }
  });
}


async function loadMembers() {
  const loading = document.getElementById("members-loading");
  const table   = document.getElementById("members-table");
  const tbody   = document.getElementById("members-tbody");
  const empty   = document.getElementById("members-empty");

  loading.classList.remove("hidden");
  table.classList.add("hidden");
  empty.classList.add("hidden");

  try {
    const data = await api("GET", "/users/");
    const members = data.members || [];

    loading.classList.add("hidden");

    if (members.length === 0) {
      empty.classList.remove("hidden");
      return;
    }

    tbody.innerHTML = members.map(m => `
      <tr>
        <td>${escHtml(m.username)}</td>
        <td><span class="${m.is_active ? 'status-active' : 'status-disabled'}">${m.is_active ? '● Active' : '● Disabled'}</span></td>
        <td>${fmt.date(m.created_at)}</td>
        <td>
          <button type="button"
                  class="btn btn-sm btn-logout delete-member-btn"
                  data-user-id="${escHtml(m.user_id)}"
                  data-username="${escHtml(m.username)}">
            Delete Account
          </button>
        </td>
      </tr>
    `).join("");

    tbody.querySelectorAll(".delete-member-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        deleteMember(btn.dataset.userId, btn.dataset.username, btn);
      });
    });

    table.classList.remove("hidden");
  } catch (err) {
    loading.textContent = "Failed to load members: " + err.message;
  }
}


async function deleteMember(userId, username, btn) {
  if (!confirm(`Delete hub member "${username}"? This cannot be undone.`)) return;

  if (btn) {
    btn.disabled = true;
    btn.textContent = "Deleting…";
  }

  try {
    await api("DELETE", `/users/${userId}`);
    loadMembers();
  } catch (err) {
    alert("Failed to delete member: " + err.message);
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Delete Account";
    }
  }
}


// ── Admin History ────────────────────────────────────────────────────────
let _allAdminHistory = [];


function initAdminHistory() {
  document.getElementById("history-filter-apply-btn").addEventListener("click", () => {
    applyAdminHistoryFilters();
  });

  document.getElementById("history-filter-clear-btn").addEventListener("click", () => {
    document.getElementById("history-filter-member").value = "";
    document.getElementById("history-filter-date").value = "";
    renderAdminHistoryTable(_allAdminHistory);
  });

  document.getElementById("history-filter-member").addEventListener("change", () => {
    applyAdminHistoryFilters();
  });

  document.getElementById("history-filter-date").addEventListener("change", () => {
    applyAdminHistoryFilters();
  });
}


function _toLocalYMD(ts) {
  if (!ts) return "";
  const d = new Date(ts);
  if (isNaN(d.getTime())) return "";
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}


function applyAdminHistoryFilters() {
  const memberFilter = document.getElementById("history-filter-member").value;
  const dateFilter   = document.getElementById("history-filter-date").value;

  let filtered = _allAdminHistory;

  if (memberFilter) {
    filtered = filtered.filter(c => (c.username || c.user_id || "") === memberFilter);
  }

  if (dateFilter) {
    filtered = filtered.filter(c => _toLocalYMD(c.timestamp) === dateFilter);
  }

  renderAdminHistoryTable(filtered);
}


async function loadAdminHistory() {
  const loading = document.getElementById("history-loading");
  const table   = document.getElementById("history-table");
  const empty   = document.getElementById("history-empty");

  loading.classList.remove("hidden");
  table.classList.add("hidden");
  empty.classList.add("hidden");

  try {
    const data = await api("GET", "/calculations/");
    _allAdminHistory = data.calculations || [];

    loading.classList.add("hidden");

    // Populate Member dropdown with unique usernames from loaded history
    const memberSelect = document.getElementById("history-filter-member");
    const uniqueMembers = [...new Set(
      _allAdminHistory
        .map(c => c.username || c.user_id)
        .filter(Boolean)
    )].sort((a, b) => a.localeCompare(b));

    memberSelect.innerHTML = `<option value="">All Members</option>` +
      uniqueMembers.map(u => `<option value="${escHtml(u)}">${escHtml(u)}</option>`).join("");
    document.getElementById("history-filter-date").value = "";

    renderAdminHistoryTable(_allAdminHistory);
  } catch (err) {
    loading.textContent = "Failed to load history: " + err.message;
  }
}


function renderAdminHistoryTable(calcs) {
  const table = document.getElementById("history-table");
  const tbody = document.getElementById("history-tbody");
  const empty = document.getElementById("history-empty");

  if (calcs.length === 0) {
    table.classList.add("hidden");
    empty.textContent = _allAdminHistory.length > 0
      ? "No calculations match the selected filters."
      : "No calculations recorded yet.";
    empty.classList.remove("hidden");
    return;
  }

  empty.classList.add("hidden");

  tbody.innerHTML = calcs.map(c => `
    <tr>
      <td>${escHtml(c.username || c.user_id || "—")}</td>
      <td>${fmt.date(c.timestamp)}</td>
      <td>${c.weight_grams}</td>
      <td>${c.print_hours}</td>
      <td>${fmt.currency(c.mine_price)}</td>
      <td>${fmt.currency(c.dealer_price)}</td>
      <td>${fmt.currency(c.retail_price)}</td>
    </tr>
  `).join("");

  table.classList.remove("hidden");
}


// ── Pricing Rates ────────────────────────────────────────────────────────
const RATE_FIELDS = [
  ["rate-electricity",  "electricity_per_hour"],
  ["rate-material",     "material_per_gram"],
  ["rate-depreciation", "depreciation_per_hour"],
  ["rate-maintenance",  "maintenance_per_hour"],
  ["rate-rent",         "rent_per_hour"],
  ["rate-labour",       "labour_per_job"],
  ["rate-dealer-mult",  "dealer_multiplier"],
  ["rate-retail-mult",  "retail_multiplier"],
];


function initPricing() {
  document.getElementById("pricing-save-btn").addEventListener("click", savePricing);
  document.getElementById("pricing-reset-btn").addEventListener("click", () => {
    hideError("pricing-error");
    hideError("pricing-success");
    for (const [inputId, field] of RATE_FIELDS) {
      const el = document.getElementById(inputId);
      if (el) el.value = DEFAULTS[field];
    }
  });
}


async function loadPricing() {
  const loading = document.getElementById("pricing-loading");
  const form    = document.getElementById("pricing-form");

  loading.classList.remove("hidden");
  form.classList.add("hidden");

  try {
    const data = await api("GET", "/pricing/");
    for (const [inputId, field] of RATE_FIELDS) {
      const el = document.getElementById(inputId);
      if (el && data[field] !== undefined) el.value = data[field];
    }
    loading.classList.add("hidden");
    form.classList.remove("hidden");
  } catch (err) {
    loading.textContent = "Failed to load rates: " + err.message;
  }
}


async function savePricing() {
  hideError("pricing-error");
  hideError("pricing-success");

  const payload = {};
  for (const [inputId, field] of RATE_FIELDS) {
    const el = document.getElementById(inputId);
    const v  = parseFloat(el?.value);
    if (isNaN(v) || v <= 0) {
      showError("pricing-error", `Invalid value for ${field}. All rates must be numbers > 0.`);
      return;
    }
    payload[field] = v;
  }

  const btn = document.getElementById("pricing-save-btn");
  btn.disabled = true;
  btn.textContent = "Saving…";

  try {
    const data = await api("PUT", "/pricing/", payload);
    showSuccess("pricing-success", data.message || "Rates saved successfully.");
  } catch (err) {
    showError("pricing-error", err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Save Rates";
  }
}


// ── Activity Logs ────────────────────────────────────────────────────────
// Store all loaded activity logs for client-side filtering
let _allActivityLogs = [];


function initActivity() {
  // Filter buttons
  document.getElementById("filter-apply-btn").addEventListener("click", () => {
    applyActivityFilters();
  });

  document.getElementById("filter-clear-btn").addEventListener("click", () => {
    document.getElementById("filter-action").value = "";
    document.getElementById("filter-search").value = "";
    renderActivityTable(_allActivityLogs);
  });

  // Apply filter on Enter key in search box
  document.getElementById("filter-search").addEventListener("keydown", (e) => {
    if (e.key === "Enter") applyActivityFilters();
  });
}


function applyActivityFilters() {
  const actionFilter = document.getElementById("filter-action").value;
  const searchText   = document.getElementById("filter-search").value.trim().toLowerCase();

  let filtered = _allActivityLogs;

  if (actionFilter) {
    filtered = filtered.filter(l => l.action === actionFilter);
  }

  if (searchText) {
    filtered = filtered.filter(l =>
      (l.username  || "").toLowerCase().includes(searchText) ||
      (l.user_id   || "").toLowerCase().includes(searchText) ||
      (l.action    || "").toLowerCase().includes(searchText) ||
      (l.detail    || "").toLowerCase().includes(searchText) ||
      (l.performed_by || "").toLowerCase().includes(searchText)
    );
  }

  renderActivityTable(filtered);
}


async function loadActivity() {
  const loading = document.getElementById("activity-loading");
  const table   = document.getElementById("activity-table");
  const empty   = document.getElementById("activity-empty");

  loading.classList.remove("hidden");
  table.classList.add("hidden");
  empty.classList.add("hidden");

  try {
    const data = await api("GET", "/admin/activity");
    _allActivityLogs = data.activity || [];

    loading.classList.add("hidden");

    document.getElementById("filter-action").value = "";
    document.getElementById("filter-search").value = "";

    renderActivityTable(_allActivityLogs);
  } catch (err) {
    loading.textContent = "Failed to load activity: " + err.message;
  }
}


function renderActivityTable(logs) {
  const table = document.getElementById("activity-table");
  const tbody = document.getElementById("activity-tbody");
  const empty = document.getElementById("activity-empty");

  if (logs.length === 0) {
    table.classList.add("hidden");
    empty.classList.remove("hidden");
    return;
  }

  empty.classList.add("hidden");

  tbody.innerHTML = logs.map(l => `
    <tr>
      <td>${fmt.date(l.timestamp)}</td>
      <td>${escHtml(l.username || l.user_id || "—")}</td>
      <td>${escHtml(l.action || "—")}</td>
      <td>${escHtml((l.detail || "—").substring(0, 80))}</td>
    </tr>
  `).join("");

  table.classList.remove("hidden");
}


// ══════════════════════════════════════════════════════════════════════════
// HUB MEMBER DASHBOARD
// ══════════════════════════════════════════════════════════════════════════
function initHub() {
  const username = Auth.username() || "member";
  document.getElementById("hub-username-display").textContent = username;
  const avatarEl = document.getElementById("hub-avatar-letter");
  if (avatarEl) avatarEl.textContent = username.charAt(0).toUpperCase();

  // Wire sidebar / mobile pull-down nav
  setupPullDownNav({
    pageSelector: "#page-hub",
    toggleId: "hub-nav-toggle",
    navId: "hub-sidebar-nav",
    iconId: "hub-nav-toggle-icon",
    labelId: "hub-nav-toggle-label",
    onOpen: onHubPanelOpen,
  });

  // Wire logout (in My Profile)
  document.getElementById("hub-logout").onclick = logout;

  if (!document.getElementById("page-hub").dataset.wired) {
    document.getElementById("page-hub").dataset.wired = "true";
    // Wire calculator
    initHubCalc();
  }
}


function onHubPanelOpen(panelId) {
  switch (panelId) {
    case "hub-history": loadHubHistory(); break;
    case "hub-profile": loadProfile();    break;
  }
}


// ── Hub Calculator ───────────────────────────────────────────────────────
function initHubCalc() {
  document.getElementById("hub-calc-btn").addEventListener("click", async () => {
    const grams = parseFloat(document.getElementById("hub-grams").value);
    const hours = parseFloat(document.getElementById("hub-hours").value);
    hideError("hub-calc-error");

    if (!grams || grams <= 0 || !hours || hours <= 0) {
      showError("hub-calc-error", "Please enter valid grams and hours (must be > 0).");
      return;
    }

    const btn = document.getElementById("hub-calc-btn");
    btn.disabled = true;
    btn.textContent = "Calculating…";

    try {
      const data = await api("POST", "/calculations/", {
        weight_grams: grams, print_hours: hours,
      });

      document.getElementById("hub-result-placeholder").classList.add("hidden");
      document.getElementById("hub-result-data").classList.remove("hidden");

      document.getElementById("hub-res-dealer").textContent = fmt.currency(data.dealer_price);
      document.getElementById("hub-res-retail").textContent = fmt.currency(data.retail_price);

    } catch (err) {
      showError("hub-calc-error", err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "CALCULATE";
    }
  });
}


// ── Hub History ──────────────────────────────────────────────────────────
async function loadHubHistory() {
  const loading = document.getElementById("hub-history-loading");
  const table   = document.getElementById("hub-history-table");
  const tbody   = document.getElementById("hub-history-tbody");
  const empty   = document.getElementById("hub-history-empty");

  loading.classList.remove("hidden");
  table.classList.add("hidden");
  empty.classList.add("hidden");

  try {
    const data = await api("GET", "/calculations/");
    const calcs = data.calculations || [];

    loading.classList.add("hidden");

    if (calcs.length === 0) {
      empty.classList.remove("hidden");
      return;
    }

    tbody.innerHTML = calcs.map(c => `
      <tr>
        <td>${fmt.date(c.timestamp)}</td>
        <td>${c.weight_grams}</td>
        <td>${c.print_hours}</td>
        <td>${fmt.currency(c.dealer_price)}</td>
        <td>${fmt.currency(c.retail_price)}</td>
      </tr>
    `).join("");

    table.classList.remove("hidden");
  } catch (err) {
    loading.textContent = "Failed to load history: " + err.message;
  }
}


// ── Hub Profile ──────────────────────────────────────────────────────────
async function loadProfile() {
  document.getElementById("profile-loading").classList.remove("hidden");
  document.getElementById("profile-data").classList.add("hidden");

  try {
    const data = await api("GET", "/auth/me");
    document.getElementById("profile-username").textContent = data.username;
    document.getElementById("profile-role").textContent     = data.role === "hub_member" ? "Hub Member" : data.role;
    document.getElementById("profile-status").textContent   = data.is_active ? "Active" : "Disabled";
    document.getElementById("profile-created").textContent  = fmt.date(data.created_at);
    document.getElementById("profile-loading").classList.add("hidden");
    document.getElementById("profile-data").classList.remove("hidden");
  } catch (err) {
    document.getElementById("profile-loading").textContent = "Failed to load profile.";
  }
}


// ══════════════════════════════════════════════════════════════════════════
// LOGOUT
// ══════════════════════════════════════════════════════════════════════════
function logout(noticeMsg = "") {
  Auth.clear();
  // Reset active dashboards back to calculator and close pull-down menus
  resetNavToDefault("#page-admin", "admin-calculator", "admin-nav-toggle", "admin-sidebar-nav", "admin-nav-toggle-icon", "admin-nav-toggle-label");
  resetNavToDefault("#page-hub", "hub-calculator", "hub-nav-toggle", "hub-sidebar-nav", "hub-nav-toggle-icon", "hub-nav-toggle-label");
  // Reset login form
  document.getElementById("login-username").value = "";
  document.getElementById("login-password").value = "";
  if (typeof noticeMsg === "string" && noticeMsg) {
    showError("login-error", noticeMsg);
  } else {
    hideError("login-error");
  }
  showPage("page-login");
}


// ══════════════════════════════════════════════════════════════════════════
// ADMIN ACCOUNT SETTINGS
// ══════════════════════════════════════════════════════════════════════════
function initAdminSettings() {
  // Wire all eye-toggle buttons inside the settings panel (data-target attr)
  document.querySelectorAll("#admin-settings .eye-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const inp = document.getElementById(btn.dataset.target);
      if (!inp) return;
      const isHidden = inp.type === "password";
      inp.type = isHidden ? "text" : "password";
      btn.textContent = isHidden ? "🙈" : "👁";
    });
  });

  // ── Save Username ──────────────────────────────────────────────────────
  document.getElementById("save-username-btn").addEventListener("click", async () => {
    hideError("settings-username-error");
    hideSuccess("settings-username-success");

    const newUsername  = document.getElementById("settings-new-username").value.trim();
    const confirmPw    = document.getElementById("settings-confirm-pw-username").value;

    if (!newUsername) {
      showError("settings-username-error", "Please enter a new username."); return;
    }
    if (newUsername.length < 3) {
      showError("settings-username-error", "Username must be at least 3 characters."); return;
    }
    if (!confirmPw) {
      showError("settings-username-error", "Please enter your current password to confirm."); return;
    }

    const btn = document.getElementById("save-username-btn");
    btn.disabled = true;
    btn.textContent = "Saving…";

    try {
      const res = await api("PATCH", "/auth/me", {
        new_username: newUsername,
        current_password: confirmPw,
      });
      showSuccess("settings-username-success", res.message + " Logging you out…");
      document.getElementById("settings-new-username").value = "";
      document.getElementById("settings-confirm-pw-username").value = "";
      setTimeout(() => logout(), 2000);
    } catch (err) {
      showError("settings-username-error", err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Save Username";
    }
  });

  // ── Save Password ──────────────────────────────────────────────────────
  document.getElementById("save-password-btn").addEventListener("click", async () => {
    hideError("settings-password-error");
    hideSuccess("settings-password-success");

    const currentPw = document.getElementById("settings-current-pw").value;
    const newPw     = document.getElementById("settings-new-pw").value;
    const confirmPw = document.getElementById("settings-confirm-pw").value;

    if (!currentPw) {
      showError("settings-password-error", "Please enter your current password."); return;
    }
    if (!newPw || newPw.length < 8) {
      showError("settings-password-error", "New password must be at least 8 characters."); return;
    }
    if (newPw !== confirmPw) {
      showError("settings-password-error", "New passwords do not match."); return;
    }
    if (newPw === currentPw) {
      showError("settings-password-error", "New password must be different from current password."); return;
    }

    const btn = document.getElementById("save-password-btn");
    btn.disabled = true;
    btn.textContent = "Saving…";

    try {
      const res = await api("PATCH", "/auth/me", {
        current_password: currentPw,
        new_password: newPw,
      });
      showSuccess("settings-password-success", res.message + " Logging you out…");
      document.getElementById("settings-current-pw").value = "";
      document.getElementById("settings-new-pw").value = "";
      document.getElementById("settings-confirm-pw").value = "";
      setTimeout(() => logout(), 2000);
    } catch (err) {
      showError("settings-password-error", err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Save Password";
    }
  });
}

function hideSuccess(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add("hidden");
}


// ══════════════════════════════════════════════════════════════════════════
// BOOT  –  runs immediately on page load
// ══════════════════════════════════════════════════════════════════════════
(function boot() {
  initLogin();

  // If token exists in localStorage (persisted across app closes / refreshes)
  if (Auth.isLoggedIn()) {
    if (Auth.role() === "admin") {
      initAdmin();
      showPage("page-admin");
    } else {
      initHub();
      showPage("page-hub");
    }

    // Silently verify session is still valid/active in background
    api("GET", "/auth/me").then((me) => {
      if (me && me.is_active === false) {
        logout("This account has been disabled. Contact the admin.");
      }
    }).catch((err) => {
      if (err && /not found|disabled/i.test(err.message)) {
        logout(err.message);
      }
    });
  }
})();
