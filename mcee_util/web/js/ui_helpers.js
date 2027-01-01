/* Shared UI helpers, API wrapper, modals, progress, toast, context menu, sorting */
window.MCEE = window.MCEE || {};

MCEE.state = {
  appName: "MCEE Util",
  appVersion: "2.0.0",
  updateRepo: "",
  storeProductId: "",
  defaultMceeVersion: "26.32",
  latestMceeOption: "最新",
  config: {},
  language: "ja",
  translations: {},
  theme: { setting: "system", resolved: "light", colors: {} },
  activeEdition: "uwp",
  activeTab: "home",
  settingsPage: "general",
  initializedTabs: new Set(),
};

MCEE.tr = function tr(text, vars) {
  if (text == null) return "";
  const str = String(text);
  let out = MCEE.state.translations[str] || str;
  if (vars && typeof vars === "object") {
    for (const [k, v] of Object.entries(vars)) {
      out = out.replaceAll(`{${k}}`, String(v));
    }
  }
  return out;
};

MCEE.escapeHtml = function escapeHtml(str) {
  return String(str == null ? "" : str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
};

MCEE.api = async function api(method, ...args) {
  const res = await window.pywebview.api[method](...args);
  if (!res || res.ok === false) {
    const code = res && res.code ? `[${res.code}] ` : "";
    throw new Error(code + ((res && res.error) || "Unknown error"));
  }
  return res.data;
};

MCEE.safeCall = async function safeCall(fn, errorTitle = "エラーが発生しました") {
  try {
    return await fn();
  } catch (err) {
    console.error(err);
    await MCEE.showError(`${MCEE.tr(errorTitle)}\n\n${err.message || err}`);
    return undefined;
  }
};

/* Toast */
MCEE.showToast = function showToast(message, kind = "success", duration = 2600) {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = MCEE.tr(message);
  container.appendChild(el);
  setTimeout(() => {
    el.style.transition = "opacity 0.2s ease";
    el.style.opacity = "0";
    setTimeout(() => el.remove(), 220);
  }, duration);
};

/* Progress modal */
MCEE.showProgress = function showProgress(title = "処理中", message = "読み込み中...", percent = null) {
  const backdrop = document.getElementById("progress-backdrop");
  document.getElementById("progress-title").textContent = MCEE.tr(title);
  document.getElementById("progress-message").textContent = MCEE.tr(message);
  const fill = document.getElementById("progress-fill");
  if (percent == null || Number.isNaN(Number(percent))) {
    fill.classList.add("indeterminate");
    fill.style.width = "35%";
  } else {
    fill.classList.remove("indeterminate");
    fill.style.width = `${Math.max(0, Math.min(100, Number(percent)))}%`;
  }
  backdrop.classList.add("open");
};

MCEE.closeProgress = function closeProgress() {
  document.getElementById("progress-backdrop").classList.remove("open");
};

/* Generic Modal */
MCEE.openModal = function openModal({ title, bodyNode, buttons = [], wide = false }) {
  return new Promise((resolve) => {
    const backdrop = document.getElementById("modal-backdrop");
    const box = document.getElementById("modal-box");
    const titleEl = document.getElementById("modal-title");
    const bodyEl = document.getElementById("modal-body");
    const footerEl = document.getElementById("modal-footer");

    box.className = wide ? "modal modal-wide" : "modal";
    titleEl.textContent = MCEE.tr(title || MCEE.state.appName);
    bodyEl.innerHTML = "";
    if (typeof bodyNode === "string") {
      const div = document.createElement("div");
      div.className = "pre-text";
      div.textContent = bodyNode;
      bodyEl.appendChild(div);
    } else if (bodyNode) {
      bodyEl.appendChild(bodyNode);
    }

    footerEl.innerHTML = "";
    let closed = false;
    const finish = (val) => {
      if (closed) return;
      closed = true;
      backdrop.classList.remove("open");
      resolve(val);
    };

    for (const def of buttons) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn" + (def.kind === "accent" ? " btn-accent" : def.kind === "danger" ? " btn-danger" : "");
      btn.textContent = MCEE.tr(def.label);
      btn.onclick = async () => {
        if (def.onClick) {
          const ret = await def.onClick(finish);
          if (ret === false) return;
        } else {
          finish(def.value);
        }
      };
      footerEl.appendChild(btn);
    }
    backdrop.classList.add("open");
  });
};

MCEE.showInfo = function showInfo(message, title = MCEE.state.appName) {
  return MCEE.openModal({
    title,
    bodyNode: MCEE.tr(message),
    buttons: [{ label: "OK", kind: "accent", value: true }],
  });
};

MCEE.showError = function showError(message, title = MCEE.state.appName) {
  return MCEE.openModal({
    title,
    bodyNode: MCEE.tr(message),
    buttons: [{ label: "閉じる", kind: "accent", value: true }],
  });
};

MCEE.askYesNo = function askYesNo(message, { force = false, title = MCEE.state.appName } = {}) {
  if (!force && MCEE.state.config && MCEE.state.config.confirm_dialogs === false) {
    return Promise.resolve(true);
  }
  return MCEE.openModal({
    title,
    bodyNode: MCEE.tr(message),
    buttons: [
      { label: "いいえ", value: false },
      { label: "はい", kind: "accent", value: true },
    ],
  });
};

MCEE.askText = function askText(title, labelText, initialValue = "") {
  const wrap = document.createElement("div");
  wrap.className = "form-field";
  const lbl = document.createElement("label");
  lbl.textContent = MCEE.tr(labelText);
  const input = document.createElement("input");
  input.type = "text";
  input.className = "input input-card";
  input.value = initialValue;
  wrap.append(lbl, input);
  setTimeout(() => { input.focus(); input.select(); }, 30);

  return MCEE.openModal({
    title,
    bodyNode: wrap,
    buttons: [
      { label: "キャンセル", value: null },
      {
        label: "OK",
        kind: "accent",
        onClick: (finish) => {
          finish(input.value);
        },
      },
    ],
  });
};

/* Context menu */
MCEE.showContextMenu = function showContextMenu(event, items) {
  event.preventDefault();
  event.stopPropagation();
  const menu = document.getElementById("context-menu");
  menu.innerHTML = "";
  for (const item of items) {
    if (item.separator) {
      const sep = document.createElement("div");
      sep.className = "context-menu-sep";
      menu.appendChild(sep);
      continue;
    }
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "context-menu-item" + (item.danger ? " danger" : "");
    btn.textContent = MCEE.tr(item.label);
    btn.onclick = () => {
      MCEE.hideContextMenu();
      item.onClick();
    };
    menu.appendChild(btn);
  }
  menu.classList.add("open");
  const rect = menu.getBoundingClientRect();
  const x = Math.min(event.clientX, window.innerWidth - rect.width - 8);
  const y = Math.min(event.clientY, window.innerHeight - rect.height - 8);
  menu.style.left = `${Math.max(4, x)}px`;
  menu.style.top = `${Math.max(4, y)}px`;
};

MCEE.hideContextMenu = function hideContextMenu() {
  document.getElementById("context-menu").classList.remove("open");
};

document.addEventListener("click", () => MCEE.hideContextMenu());
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") MCEE.hideContextMenu();
});

/* Sorting helpers */
MCEE.parseSize = function parseSize(str) {
  const m = String(str || "").match(/([\d.]+)\s*(B|KB|MB|GB|TB)?/i);
  if (!m) return -1;
  const units = { B: 0, KB: 1, MB: 2, GB: 3, TB: 4 };
  return parseFloat(m[1]) * Math.pow(1024, units[(m[2] || "B").toUpperCase()] || 0);
};

MCEE.parseVersion = function parseVersion(str) {
  return String(str || "").split(".").map((p) => {
    const n = parseInt(p, 10);
    return Number.isNaN(n) ? 0 : n;
  });
};

MCEE.compareVersions = function compareVersions(a, b) {
  const va = MCEE.parseVersion(a);
  const vb = MCEE.parseVersion(b);
  const len = Math.max(va.length, vb.length);
  for (let i = 0; i < len; i++) {
    const diff = (va[i] || 0) - (vb[i] || 0);
    if (diff !== 0) return diff;
  }
  return 0;
};

MCEE.sortItems = function sortItems(items, key, dir, type = "text") {
  const factor = dir === "desc" ? -1 : 1;
  return [...items].sort((a, b) => {
    const va = a[key];
    const vb = b[key];
    if (type === "size") return (MCEE.parseSize(va) - MCEE.parseSize(vb)) * factor;
    if (type === "version") return MCEE.compareVersions(va, vb) * factor;
    return String(va || "").localeCompare(String(vb || ""), undefined, { sensitivity: "base", numeric: true }) * factor;
  });
};
