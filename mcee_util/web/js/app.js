/* Application bootstrap, sidebar nav, theme/language, Python event receiver */
window.MCEE = window.MCEE || {};

MCEE.NAV_ITEMS = [
  { key: "home", icon: "\uE80F", label: "ホーム" },
  { key: "skin", icon: "\uE77B", label: "カスタムスキン" },
  { key: "resource", icon: "\uE8B9", label: "リソースパック" },
  { key: "behavior", icon: "\uECAA", label: "ビヘイビアパック" },
  { key: "world", icon: "\uE7C3", label: "ワールド" },
  { key: "mods", icon: "\uE74C", label: "Mod" },
  { key: "settings", icon: "\uE713", label: "設定" },
];

MCEE.applyTheme = function applyTheme(themePayload) {
  MCEE.state.theme = themePayload;
  document.documentElement.setAttribute("data-theme", themePayload.resolved || "light");
};

MCEE.buildSidebar = function buildSidebar() {
  const nav = document.getElementById("sidebar-nav");
  nav.innerHTML = "";
  for (const item of MCEE.NAV_ITEMS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "nav-item" + (MCEE.state.activeTab === item.key ? " active" : "");
    btn.dataset.tab = item.key;
    btn.title = MCEE.tr(item.label);
    btn.innerHTML = `<span class="nav-icon">${item.icon}</span><span class="nav-label">${MCEE.escapeHtml(MCEE.tr(item.label))}</span>`;
    btn.onclick = () => MCEE.showTab(item.key);
    nav.appendChild(btn);
  }
  const launchLabel = document.querySelector("#sidebar-launch-btn .sidebar-launch-label");
  if (launchLabel) launchLabel.textContent = MCEE.tr("Minecraftを起動");
};

MCEE.updateSidebarEdition = function updateSidebarEdition() {
  const el = document.getElementById("sidebar-edition");
  if (el) {
    el.textContent = MCEE.tr("対象: UWP版");
  }
};

MCEE.showTab = function showTab(key) {
  MCEE.state.activeTab = key;
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${key}`);
  });
  document.querySelectorAll("#sidebar-nav .nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === key);
  });

  if (!MCEE.state.initializedTabs.has(key)) {
    MCEE.state.initializedTabs.add(key);
    const el = document.getElementById(`tab-${key}`);
    if (key === "home") MCEE.home.build(el);
    else if (key === "skin") MCEE.skins.build(el);
    else if (key === "resource" || key === "behavior") MCEE.packs.build(el, key);
    else if (key === "world") MCEE.worlds.build(el);
    else if (key === "mods") MCEE.mods.build(el);
    else if (key === "settings") MCEE.settings.build(el);
  }

  if (key === "home") MCEE.safeCall(() => MCEE.home.refresh());
  else if (key === "skin") MCEE.safeCall(() => MCEE.skins.refresh());
  else if (key === "resource" || key === "behavior") MCEE.safeCall(() => MCEE.packs.refresh(key));
  else if (key === "world") MCEE.safeCall(() => MCEE.worlds.refresh(false));
  else if (key === "mods") MCEE.safeCall(() => MCEE.mods.refresh());
};

MCEE.rebuildUI = function rebuildUI() {
  const currentTab = MCEE.state.activeTab;
  MCEE.state.initializedTabs.clear();
  MCEE.buildSidebar();
  MCEE.updateSidebarEdition();
  MCEE.showTab(currentTab);
};

MCEE.changeLanguage = async function changeLanguage(code) {
  const res = await MCEE.api("set_language", code);
  MCEE.state.language = res.language;
  MCEE.state.config.language = res.setting;
  MCEE.state.translations = res.translations || {};
  MCEE.rebuildUI();
};

MCEE.changeTheme = async function changeTheme(setting) {
  const payload = await MCEE.api("set_theme", setting);
  MCEE.state.config.theme = payload.setting;
  MCEE.applyTheme(payload);
  if (MCEE.state.initializedTabs.has("skin")) MCEE.skins.refresh();
};

MCEE.maybePromptFileAssociation = async function maybePromptFileAssociation() {
  const should = await MCEE.api("should_prompt_file_association");
  if (!should) return;
  const wrap = document.createElement("div");
  wrap.innerHTML = `
    <div class="pre-text">${MCEE.escapeHtml(MCEE.tr("MCEE Util を .mcpack / .mcaddon / .mcworld の既定アプリに設定すると、\nファイルをダブルクリックしたときに、このアプリで直接読み込めます。\n\n設定は現在のユーザーにのみ保存され、管理者権限は不要です。"))}</div>
    <label class="checkbox-row">
      <input type="checkbox" id="assoc-dont-show" />
      <span>${MCEE.escapeHtml(MCEE.tr("このメッセージを二度と表示しない"))}</span>
    </label>
  `;
  const register = await MCEE.openModal({
    title: "ファイル関連付けを設定しますか？",
    bodyNode: wrap,
    buttons: [
      { label: "いいえ", value: false },
      { label: "はい", kind: "accent", value: true },
    ],
  });
  const dontShow = wrap.querySelector("#assoc-dont-show").checked;
  await MCEE.api("respond_file_association_prompt", Boolean(register), Boolean(dontShow));
  if (register) MCEE.showToast("ファイル関連付けを設定しました");
};

/* Global event handler invoked by Python evaluate_js */
window.__mceeEvent = function (evt) {
  if (!evt || !evt.type) return;
  const p = evt.payload || {};
  if (evt.type === "progress") {
    MCEE.showProgress(p.title, p.message, p.percent);
  } else if (evt.type === "progress_close") {
    MCEE.closeProgress();
  } else if (evt.type === "task_error") {
    const prefix = p.code ? `[${p.code}] ` : "";
    MCEE.showError(prefix + (p.error || "エラーが発生しました"));
  } else if (evt.type === "world_sizes_updated") {
    MCEE.worlds.applySizeUpdates(p);
  } else if (evt.type === "world_imported") {
    MCEE.worlds.refresh(true);
    if (MCEE.state.initializedTabs.has("home")) MCEE.home.refresh();
    MCEE.showInfo(`ワールドをインポートしました。\n${p.dest || ""}`);
  } else if (evt.type === "packs_installed") {
    MCEE.packs.refresh(p.kind);
    let ok = 0;
    let skip = 0;
    for (const fileRes of p.results || []) {
      for (const r of fileRes.results || []) {
        if (r.installed) ok++;
        else skip++;
      }
    }
    MCEE.showToast(`インストール完了: 成功 ${ok} 件` + (skip ? ` / スキップ ${skip} 件` : ""));
  } else if (evt.type === "edition_task_done") {
    if (MCEE.state.initializedTabs.has("settings") && MCEE.settings.page === "edition") {
      MCEE.settings.refreshEditionStatus();
    }
    if (MCEE.state.initializedTabs.has("home")) MCEE.home.refresh();
    MCEE.updateSidebarEdition();
    if (p.action === "install") MCEE.showInfo(`インストールが完了しました。${p.version ? "\nバージョン: " + p.version : ""}`);
    else if (p.action === "uninstall") MCEE.showInfo("アンインストールが完了しました。");
    else if (p.action === "sync") MCEE.showInfo("UWP版からのデータコピーが完了しました。");
  }
};

MCEE.bootstrap = async function bootstrap() {
  try {
    const st = await MCEE.api("get_bootstrap_state");
    MCEE.state.appName = st.appName;
    MCEE.state.appVersion = st.appVersion;
    MCEE.state.updateRepo = st.updateRepo;
    MCEE.state.storeProductId = st.storeProductId;
    MCEE.state.defaultMceeVersion = st.defaultMceeVersion;
    MCEE.state.latestMceeOption = st.latestMceeOption;
    MCEE.state.config = st.config || {};
    MCEE.state.language = st.language;
    MCEE.state.translations = st.translations || {};
    MCEE.state.activeEdition = st.activeEdition;

    document.getElementById("sidebar-app-name").textContent = st.appName;
    document.getElementById("sidebar-version").textContent = `v${st.appVersion}`;
    if (st.appIcon) {
      const logo = document.getElementById("sidebar-logo");
      logo.src = st.appIcon;
      logo.style.display = "block";
      document.getElementById("sidebar-logo-fallback").style.display = "none";
    }

    MCEE.applyTheme(st.theme);
    MCEE.buildSidebar();
    MCEE.updateSidebarEdition();

    document.getElementById("sidebar-launch-btn").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("launch_minecraft");
      MCEE.showToast("Minecraft Education を起動しています", "info");
    });

    MCEE.showTab("home");

    if (st.initError) {
      await MCEE.showError(`初期化中にエラーが発生しました。\n${st.initError}`);
    }

    if (st.config && st.config.check_updates_on_startup) {
      setTimeout(() => MCEE.settings.checkUpdates(true), 1500);
    }
    setTimeout(() => MCEE.maybePromptFileAssociation(), 700);
  } catch (err) {
    console.error(err);
    document.body.innerHTML = `<div style="padding:24px;font-family:sans-serif;">初期化エラー: ${MCEE.escapeHtml(err.message || err)}</div>`;
  }
};

window.addEventListener("pywebviewready", MCEE.bootstrap);
