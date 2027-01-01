/* Mod tab - Fabric ModMenu-inspired UI + ModMenu API v3 dynamic renderer */
window.MCEE = window.MCEE || {};

MCEE.mods = {
  subTab: "installed",
  mods: [],
  catalog: [],
  catalogSource: "",
  catalogIsRemote: false,
  selectedFileName: null,
  activeMenu: null,
  activeValues: {},
  activeTabId: null,
  detailView: "info", // "info" | "config"
  dirty: false,
  searchQuery: "",
  filterMode: "all",
  sortMode: "name-asc", // "name-asc" | "name-desc" | "enabled"
  catalogQuery: "",
  aumid: "",
  manifestUrl: "",
  shortcuts: {},
  modsDir: "",
  keysBound: false,

  _iconPalette: [
    ["#3B82F6", "#1D4ED8"],
    ["#10B981", "#047857"],
    ["#8B5CF6", "#5B21B6"],
    ["#F59E0B", "#B45309"],
    ["#EC4899", "#BE185D"],
    ["#06B6D4", "#0E7490"],
    ["#EF4444", "#B91C1C"],
    ["#6366F1", "#3730A3"],
    ["#84CC16", "#4D7C0F"],
    ["#14B8A6", "#0F766E"],
  ],

  _getIconStyle(seed) {
    const s = String(seed || "mod");
    let hash = 0;
    for (let i = 0; i < s.length; i++) {
      hash = (hash * 31 + s.charCodeAt(i)) >>> 0;
    }
    const pair = MCEE.mods._iconPalette[hash % MCEE.mods._iconPalette.length];
    return `background: linear-gradient(135deg, ${pair[0]}, ${pair[1]});`;
  },

  _getIconText(name) {
    const raw = String(name || "M").replace(/\.dll$/i, "").trim();
    if (!raw) return "M";
    const parts = raw.split(/[\s._-]+/).filter(Boolean);
    if (parts.length >= 2) {
      return (parts[0][0] + parts[1][0]).toUpperCase();
    }
    return raw.slice(0, 2).toUpperCase();
  },

  _hasConfigControls(menu) {
    if (!menu) return false;
    if (menu.schema && Array.isArray(menu.schema.tabs) && menu.schema.tabs.some((t) => (t.controls || []).length > 0)) {
      return true;
    }
    if (menu.schema && Array.isArray(menu.schema.controls) && menu.schema.controls.length > 0) {
      return true;
    }
    if (Array.isArray(menu.controls) && menu.controls.length > 0) {
      return true;
    }
    const caps = (menu.info && menu.info.capabilities) || {};
    return Boolean(caps.saveConfig || caps.resetConfig || caps.exportConfig || caps.importConfig);
  },

  build(container) {
    container.innerHTML = `
      <div class="mods-tab modmenu-shell">
        <div class="modmenu-topbar">
          <div class="modmenu-topbar-left">
            <div class="modmenu-page-title">
              Mods <span class="modmenu-count-badge" id="mods-count-badge">0 / 0</span>
            </div>
            <span id="mods-dirty-pill" class="mods-dirty-pill" style="display:none;">未保存の変更あり</span>
          </div>

          <div class="modmenu-topbar-center">
            <div class="choice-group mods-subtab-bar">
              <button type="button" class="choice-btn active" data-sub="installed">インストール済み</button>
              <button type="button" class="choice-btn" data-sub="catalog">Mod を探す / DL</button>
            </div>
          </div>

          <div class="modmenu-topbar-right">
            <button type="button" class="btn btn-sm-h" id="mods-pin-btn" title="スタートメニュー / タスクバーに固定">ピン留め</button>
            <button type="button" class="btn btn-sm-h" id="mods-settings-btn" title="Mod ローダー設定">ローダー設定</button>
            <button type="button" class="btn btn-accent btn-sm-h" id="mods-launch-btn">&#9654; Mod入り起動</button>
          </div>
        </div>

        <div class="mods-panel" id="mods-panel-installed">
          <div class="modmenu-search-row">
            <div class="modmenu-search-wrap">
              <span class="modmenu-search-icon">&#xE721;</span>
              <input type="text" class="input modmenu-search-input" id="mods-search" placeholder="Modを検索... (Ctrl+F)" />
            </div>
            <select class="input" id="mods-filter" style="width:124px;" title="絞り込み">
              <option value="all">すべて</option>
              <option value="enabled">有効のみ</option>
              <option value="disabled">無効のみ</option>
              <option value="api">API対応</option>
              <option value="update">更新あり</option>
            </select>
            <button type="button" class="btn modmenu-sort-btn" id="mods-sort-btn" title="並び替えを切替">A-Z</button>
            <button type="button" class="btn modmenu-icon-btn" id="mods-refresh-btn" title="一覧を更新 (F5)">&#xE72C;</button>
          </div>

          <div class="mods-split modmenu-split">
            <div class="mods-left modmenu-list-pane surface-flush">
              <div class="mods-list modmenu-list" id="mods-list"></div>
            </div>
            <div class="mods-right modmenu-detail-pane surface-flush" id="mods-detail"></div>
          </div>
        </div>

        <div class="mods-panel" id="mods-panel-catalog" style="display:none;">
          <div class="modmenu-search-row">
            <div class="modmenu-search-wrap">
              <span class="modmenu-search-icon">&#xE721;</span>
              <input type="text" class="input modmenu-search-input" id="mods-cat-search" placeholder="カタログを検索..." />
            </div>
            <button type="button" class="btn" id="mods-cat-refresh">更新 (F5)</button>
            <button type="button" class="btn btn-accent" id="mods-cat-url-dl">URLから直接DL...</button>
          </div>
          <div class="mods-catalog-meta" id="mods-cat-meta"></div>
          <div class="mods-catalog-grid" id="mods-cat-grid"></div>
        </div>

        <div class="modmenu-bottom-bar">
          <div class="modmenu-bottom-left">
            <button type="button" class="btn" id="mods-folder-btn">Mods フォルダを開く</button>
            <button type="button" class="btn" id="mods-add-btn">+ DLL追加</button>
          </div>
          <div class="modmenu-bottom-right">
            <span class="modmenu-bottom-hint" id="mods-sub-info">UWP版 Minecraft Education · ModMenu API v3</span>
          </div>
        </div>
      </div>
    `;

    container.querySelectorAll(".mods-subtab-bar .choice-btn").forEach((btn) => {
      btn.onclick = () => MCEE.mods.switchSubTab(btn.dataset.sub);
    });

    container.querySelector("#mods-add-btn").onclick = () => MCEE.safeCall(async () => {
      const added = await MCEE.api("add_mod_dll_dialog");
      if (added && added.length) {
        MCEE.showToast(`${added.length} 件の DLL を追加しました`);
        await MCEE.mods.refresh();
      }
    });
    container.querySelector("#mods-folder-btn").onclick = () => MCEE.safeCall(() => MCEE.api("open_mods_folder"));
    container.querySelector("#mods-pin-btn").onclick = () => MCEE.mods.openPinDialog();
    container.querySelector("#mods-settings-btn").onclick = () => MCEE.mods.openSettingsDialog();
    container.querySelector("#mods-launch-btn").onclick = () => MCEE.mods.launchWithMods();
    container.querySelector("#mods-refresh-btn").onclick = () => MCEE.safeCall(() => MCEE.mods.refresh());

    const sortBtn = container.querySelector("#mods-sort-btn");
    const sortLabels = { "name-asc": "A-Z", "name-desc": "Z-A", "enabled": "有効順" };
    const sortOrder = ["name-asc", "name-desc", "enabled"];
    sortBtn.onclick = () => {
      const next = sortOrder[(sortOrder.indexOf(MCEE.mods.sortMode) + 1) % sortOrder.length];
      MCEE.mods.sortMode = next;
      sortBtn.textContent = sortLabels[next];
      MCEE.mods.renderList();
    };

    const search = container.querySelector("#mods-search");
    search.addEventListener("input", () => {
      MCEE.mods.searchQuery = search.value.trim().toLowerCase();
      MCEE.mods.renderList();
    });
    container.querySelector("#mods-filter").addEventListener("change", (e) => {
      MCEE.mods.filterMode = e.target.value;
      MCEE.mods.renderList();
    });

    const catSearch = container.querySelector("#mods-cat-search");
    catSearch.addEventListener("input", () => {
      MCEE.mods.catalogQuery = catSearch.value.trim().toLowerCase();
      MCEE.mods.renderCatalog();
    });
    container.querySelector("#mods-cat-refresh").onclick = () => MCEE.safeCall(() => MCEE.mods.loadCatalog(true));
    container.querySelector("#mods-cat-url-dl").onclick = () => MCEE.mods.openDirectUrlDialog();

    if (!MCEE.mods.keysBound) {
      MCEE.mods.keysBound = true;
      document.addEventListener("keydown", (e) => {
        if (MCEE.state.activeTab !== "mods") return;
        if (e.ctrlKey && e.key.toLowerCase() === "s") {
          e.preventDefault();
          MCEE.mods.saveActiveConfig();
        } else if (e.ctrlKey && e.key.toLowerCase() === "f") {
          e.preventDefault();
          const el = document.getElementById(MCEE.mods.subTab === "catalog" ? "mods-cat-search" : "mods-search");
          if (el) el.focus();
        } else if (e.key === "F5") {
          e.preventDefault();
          if (MCEE.mods.subTab === "catalog") MCEE.mods.loadCatalog(true);
          else MCEE.mods.refresh();
        }
      });
    }

    MCEE.mods.renderEmptyDetail();
  },

  switchSubTab(sub) {
    MCEE.mods.subTab = sub;
    document.querySelectorAll(".mods-subtab-bar .choice-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.sub === sub);
    });
    const inst = document.getElementById("mods-panel-installed");
    const cat = document.getElementById("mods-panel-catalog");
    if (inst) inst.style.display = sub === "installed" ? "flex" : "none";
    if (cat) cat.style.display = sub === "catalog" ? "flex" : "none";
    if (sub === "catalog" && !MCEE.mods.catalog.length) {
      MCEE.safeCall(() => MCEE.mods.loadCatalog(true));
    }
  },

  async refresh() {
    const st = await MCEE.api("get_mods_state");
    MCEE.mods.mods = st.mods || [];
    MCEE.mods.modsDir = st.modsDir || "";
    MCEE.mods.aumid = st.aumid || "";
    MCEE.mods.manifestUrl = st.manifestUrl || "";
    MCEE.mods.shortcuts = st.shortcuts || {};

    const enabledCount = MCEE.mods.mods.filter((m) => m.enabled).length;
    const badge = document.getElementById("mods-count-badge");
    if (badge) badge.textContent = `${enabledCount} / ${MCEE.mods.mods.length}`;

    MCEE.mods.renderList();
    if (MCEE.mods.selectedFileName) {
      const still = MCEE.mods.mods.find((m) => m.fileName === MCEE.mods.selectedFileName);
      if (!still) {
        MCEE.mods.selectedFileName = null;
        MCEE.mods.activeMenu = null;
        MCEE.mods.renderEmptyDetail();
      } else if (MCEE.mods.activeMenu && MCEE.mods.detailView === "info") {
        MCEE.mods.renderDetail();
      }
    }
    if (MCEE.mods.catalog.length) MCEE.mods.renderCatalog();
  },

  _findCatalogMatch(mod) {
    const fn = (mod.fileName || "").toLowerCase();
    return MCEE.mods.catalog.find((c) => (c.fileName || "").toLowerCase() === fn);
  },

  _hasUpdate(mod) {
    const cat = MCEE.mods._findCatalogMatch(mod);
    if (!cat || !cat.version || !mod.installedVersion) return false;
    return MCEE.compareVersions(cat.version, mod.installedVersion) > 0;
  },

  renderList() {
    const listEl = document.getElementById("mods-list");
    if (!listEl) return;
    const q = MCEE.mods.searchQuery;
    const fm = MCEE.mods.filterMode;

    const filtered = MCEE.mods.mods.filter((m) => {
      if (fm === "enabled" && !m.enabled) return false;
      if (fm === "disabled" && m.enabled) return false;
      if (fm === "api" && !m.hasModMenu) return false;
      if (fm === "update" && !MCEE.mods._hasUpdate(m)) return false;
      if (q) {
        const hay = `${m.fileName} ${m.displayName} ${m.author} ${m.description}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    filtered.sort((a, b) => {
      const na = (a.displayName || a.fileName || "").toLowerCase();
      const nb = (b.displayName || b.fileName || "").toLowerCase();
      if (MCEE.mods.sortMode === "name-desc") return nb.localeCompare(na);
      if (MCEE.mods.sortMode === "enabled") {
        if (a.enabled !== b.enabled) return a.enabled ? -1 : 1;
        return na.localeCompare(nb);
      }
      return na.localeCompare(nb);
    });

    if (!filtered.length) {
      listEl.innerHTML = `<div class="mods-list-empty">Mod DLL がありません。<br/>下の「+ DLL追加」または「Mod を探す / DL」から導入してください。</div>`;
      return;
    }

    listEl.innerHTML = "";
    for (const m of filtered) {
      const row = document.createElement("div");
      const isSelected = m.fileName === MCEE.mods.selectedFileName;
      row.className = "modmenu-list-item" + (isSelected ? " selected" : "") + (m.enabled ? "" : " disabled");
      const updateAvail = MCEE.mods._hasUpdate(m);
      const displayName = m.displayName || m.fileName;
      const iconStyle = MCEE.mods._getIconStyle(displayName || m.fileName);
      const iconText = MCEE.mods._getIconText(displayName || m.fileName);
      const subText = m.author ? `${m.author}` : m.fileName;

      row.innerHTML = `
        <div class="modmenu-icon modmenu-icon-sm" style="${iconStyle}">${MCEE.escapeHtml(iconText)}</div>
        <div class="mod-list-info">
          <div class="modmenu-list-title-row">
            <span class="mod-list-name">${MCEE.escapeHtml(displayName)}</span>
            ${m.installedVersion ? `<span class="modmenu-ver-inline">v${MCEE.escapeHtml(m.installedVersion)}</span>` : ""}
          </div>
          <div class="mod-list-meta">
            <span class="modmenu-list-sub">${MCEE.escapeHtml(subText)}</span>
            ${m.hasModMenu ? `<span class="mod-chip accent">API v${m.apiVersion || 1}</span>` : ""}
            ${updateAvail ? `<span class="mod-chip warn">更新</span>` : ""}
            ${!m.enabled ? `<span class="mod-chip">無効</span>` : ""}
          </div>
        </div>
        <label class="switch switch-sm" title="有効 / 無効" onclick="event.stopPropagation();">
          <input type="checkbox" ${m.enabled ? "checked" : ""} />
          <span class="switch-slider"></span>
        </label>
      `;
      row.querySelector("input[type=checkbox]").onchange = (e) => MCEE.safeCall(async () => {
        await MCEE.api("set_mod_enabled", m.fileName, e.target.checked);
        m.enabled = e.target.checked;
        MCEE.showToast(`${m.fileName} を${m.enabled ? "有効" : "無効"}にしました`, "info", 1500);
        await MCEE.mods.refresh();
      });
      row.onclick = () => MCEE.mods.selectMod(m.fileName);
      row.oncontextmenu = (ev) => MCEE.showContextMenu(ev, [
        {
          label: m.enabled ? "無効にする" : "有効にする",
          onClick: () => MCEE.safeCall(async () => {
            await MCEE.api("set_mod_enabled", m.fileName, !m.enabled);
            await MCEE.mods.refresh();
          }),
        },
        ...(m.hasModMenu ? [{
          label: "設定を開く",
          onClick: async () => {
            await MCEE.mods.selectMod(m.fileName, "config");
          },
        }] : []),
        { label: "エクスプローラーで表示", onClick: () => MCEE.safeCall(() => MCEE.api("reveal_mod_in_explorer", m.fileName)) },
        ...(m.hasIni ? [{ label: ".ini を開く", onClick: () => MCEE.safeCall(() => MCEE.api("open_mod_ini", m.fileName)) }] : []),
        { separator: true },
        {
          label: "削除",
          danger: true,
          onClick: () => MCEE.safeCall(async () => {
            const ok = await MCEE.askYesNo(`${m.fileName} を削除しますか？`, { force: true });
            if (ok) {
              await MCEE.api("delete_mod", m.fileName);
              MCEE.showToast(`${m.fileName} を削除しました`, "info");
              await MCEE.mods.refresh();
            }
          }),
        },
      ]);
      listEl.appendChild(row);
    }
  },

  setDirty(flag) {
    MCEE.mods.dirty = Boolean(flag);
    const pill = document.getElementById("mods-dirty-pill");
    if (pill) pill.style.display = MCEE.mods.dirty ? "inline-flex" : "none";
    const saveBtn = document.getElementById("modmenu-save-btn");
    if (saveBtn) saveBtn.disabled = !MCEE.mods.dirty;
  },

  renderEmptyDetail() {
    const el = document.getElementById("mods-detail");
    if (!el) return;
    el.innerHTML = `
      <div class="modmenu-empty-state">
        <div class="modmenu-empty-icon">&#xE74C;</div>
        <div class="modmenu-empty-title">Mod を選択してください</div>
        <div class="modmenu-empty-sub">左の一覧から Mod を選ぶと、概要・リンク・ModMenu 設定が表示されます。</div>
      </div>
    `;
    MCEE.mods.setDirty(false);
  },

  async selectMod(fileName, preferredView = null) {
    if (MCEE.mods.dirty && MCEE.mods.selectedFileName && MCEE.mods.selectedFileName !== fileName) {
      const ok = await MCEE.askYesNo("未保存の変更があります。破棄して切り替えますか？", { force: true });
      if (!ok) return;
    }
    const isSame = MCEE.mods.selectedFileName === fileName;
    MCEE.mods.selectedFileName = fileName;
    MCEE.mods.setDirty(false);
    MCEE.mods.renderList();

    const detail = document.getElementById("mods-detail");
    if (detail) {
      detail.innerHTML = `<div class="mods-detail-empty">ModMenu 情報を読み込み中...</div>`;
    }

    try {
      const res = await MCEE.api("inspect_mod_menu", fileName, true);
      if (!res || res.ok === false) {
        throw new Error((res && res.error) || "ModMenu ホストの実行に失敗しました");
      }
      MCEE.mods.activeMenu = res;
      MCEE.mods.activeValues = {};
      MCEE.mods.activeTabId = null;
      MCEE.mods._seedValuesFromMenu(res);

      if (preferredView) {
        MCEE.mods.detailView = preferredView;
      } else if (!isSame) {
        MCEE.mods.detailView = "info";
      }

      MCEE.mods.renderDetail();
      // Refresh list quietly to reflect updated API/version cache
      const st = await MCEE.api("get_mods_state");
      MCEE.mods.mods = st.mods || [];
      MCEE.mods.renderList();
    } catch (err) {
      if (detail) {
        detail.innerHTML = `<div class="mods-detail-empty">読み込みに失敗しました:<br/>${MCEE.escapeHtml(err.message || err)}</div>`;
      }
    }
  },

  _seedValuesFromMenu(res) {
    const collect = (controls) => {
      for (const c of controls || []) {
        if (c && c.key && "value" in c) {
          MCEE.mods.activeValues[c.key] = c.value;
        }
        if (c && Array.isArray(c.controls)) collect(c.controls);
      }
    };
    if (res.schema && Array.isArray(res.schema.tabs)) {
      for (const t of res.schema.tabs) collect(t.controls || []);
    } else if (res.schema && Array.isArray(res.schema.controls)) {
      collect(res.schema.controls);
    }
    collect(res.controls || []);
  },

  _evalVisibleWhen(expr) {
    if (!expr || !String(expr).trim()) return true;
    try {
      const vals = MCEE.mods.activeValues;
      const fn = new Function("v", `with (v) { return Boolean(${expr}); }`);
      return Boolean(fn(vals));
    } catch (_e) {
      return true;
    }
  },

  renderDetail() {
    const detail = document.getElementById("mods-detail");
    const menu = MCEE.mods.activeMenu;
    if (!detail || !menu) return;

    const mod = MCEE.mods.mods.find((m) => m.fileName === MCEE.mods.selectedFileName) || {};
    const info = menu.info || {};
    const caps = info.capabilities || {};
    const presets = Array.isArray(menu.presets) ? menu.presets : [];
    const hasConfig = MCEE.mods._hasConfigControls(menu);
    const updateAvail = MCEE.mods._hasUpdate(mod);
    const catMatch = MCEE.mods._findCatalogMatch(mod);

    const displayName = info.name || mod.displayName || MCEE.mods.selectedFileName;
    const version = info.version || mod.installedVersion || "";
    const author = info.author || mod.author || "";
    const description = info.description || mod.description || "";
    const homepage = info.homepage || mod.homepage || (catMatch && catMatch.homepage) || "";
    const iconStyle = MCEE.mods._getIconStyle(displayName || MCEE.mods.selectedFileName);
    const iconText = MCEE.mods._getIconText(displayName || MCEE.mods.selectedFileName);

    const view = MCEE.mods.detailView === "config" && hasConfig ? "config" : "info";
    MCEE.mods.detailView = view;

    const hasSchemaTabs = menu.schema && Array.isArray(menu.schema.tabs) && menu.schema.tabs.length > 0;
    const controls = hasSchemaTabs
      ? ((menu.schema.tabs.find((t) => t.id === MCEE.mods.activeTabId) || menu.schema.tabs[0]).controls || [])
      : (menu.schema && Array.isArray(menu.schema.controls) ? menu.schema.controls : (menu.controls || []));
    if (hasSchemaTabs && !MCEE.mods.activeTabId) {
      MCEE.mods.activeTabId = menu.schema.tabs[0].id;
    }

    detail.innerHTML = `
      <div class="modmenu-hero">
        <div class="modmenu-icon modmenu-icon-lg" style="${iconStyle}">${MCEE.escapeHtml(iconText)}</div>
        <div class="modmenu-hero-body">
          <div class="modmenu-hero-title-row">
            <div class="modmenu-hero-title">${MCEE.escapeHtml(displayName)}</div>
            ${version ? `<span class="modmenu-hero-version">v${MCEE.escapeHtml(version)}</span>` : ""}
          </div>
          <div class="modmenu-hero-author">
            ${author ? `作者: ${MCEE.escapeHtml(author)}` : `ファイル: ${MCEE.escapeHtml(MCEE.mods.selectedFileName)}`}
          </div>
          <div class="modmenu-badges">
            <span class="mod-chip ${mod.enabled ? "success" : ""}">${mod.enabled ? "有効" : "無効"}</span>
            ${info.hasModMenu ? `<span class="mod-chip accent">ModMenu API v${info.apiVersion || 1}</span>` : `<span class="mod-chip">標準 DLL</span>`}
            ${updateAvail && catMatch ? `<span class="mod-chip warn">更新あり (v${MCEE.escapeHtml(catMatch.version)})</span>` : ""}
            ${mod.sizeText ? `<span class="mod-chip">${MCEE.escapeHtml(mod.sizeText)}</span>` : ""}
          </div>
        </div>
        <div class="modmenu-hero-actions">
          <label class="switch" title="この Mod を有効 / 無効">
            <input type="checkbox" id="modmenu-detail-toggle" ${mod.enabled ? "checked" : ""} />
            <span class="switch-slider"></span>
          </label>
          ${hasConfig ? `<button type="button" class="btn modmenu-cfg-btn ${view === "config" ? "btn-accent" : ""}" id="modmenu-gear-btn" title="設定を開く">&#xE713;</button>` : ""}
        </div>
      </div>

      ${(hasConfig || caps.openConfigWindow) ? `
        <div class="modmenu-view-tabs">
          <button type="button" class="modmenu-tab-btn ${view === "info" ? "active" : ""}" data-view="info">概要</button>
          ${hasConfig ? `<button type="button" class="modmenu-tab-btn ${view === "config" ? "active" : ""}" data-view="config">設定</button>` : ""}
          ${caps.openConfigWindow ? `<button type="button" class="btn btn-sm-h modmenu-open-custom" id="modmenu-custom-win-btn">独自UIを開く</button>` : ""}
        </div>
      ` : ""}

      <div class="modmenu-view-content" id="modmenu-view-content"></div>
    `;

    // Toggle enable/disable directly from hero
    const detailToggle = detail.querySelector("#modmenu-detail-toggle");
    if (detailToggle) {
      detailToggle.onchange = (e) => MCEE.safeCall(async () => {
        const next = e.target.checked;
        await MCEE.api("set_mod_enabled", MCEE.mods.selectedFileName, next);
        MCEE.showToast(`${MCEE.mods.selectedFileName} を${next ? "有効" : "無効"}にしました`, "info", 1500);
        await MCEE.mods.refresh();
      });
    }

    const gearBtn = detail.querySelector("#modmenu-gear-btn");
    if (gearBtn) {
      gearBtn.onclick = () => {
        MCEE.mods.detailView = MCEE.mods.detailView === "config" ? "info" : "config";
        MCEE.mods.renderDetail();
      };
    }

    const winBtn = detail.querySelector("#modmenu-custom-win-btn");
    if (winBtn) {
      winBtn.onclick = () => MCEE.safeCall(() => MCEE.api("open_mod_custom_window", MCEE.mods.selectedFileName));
    }

    detail.querySelectorAll("[data-view]").forEach((b) => {
      b.onclick = () => {
        MCEE.mods.detailView = b.dataset.view;
        MCEE.mods.renderDetail();
      };
    });

    const contentEl = detail.querySelector("#modmenu-view-content");

    if (view === "info") {
      contentEl.innerHTML = `
        <div class="modmenu-info-pane">
          <div class="modmenu-links-row">
            ${homepage ? `<button type="button" class="btn" id="modmenu-home-btn">Webサイト</button>` : ""}
            ${hasConfig ? `<button type="button" class="btn btn-accent" id="modmenu-open-cfg-btn">設定を開く</button>` : ""}
            ${mod.hasIni ? `<button type="button" class="btn" id="modmenu-ini-btn">.ini を開く</button>` : ""}
            <button type="button" class="btn" id="modmenu-reveal-btn">フォルダで表示</button>
            <span class="modmenu-links-spacer"></span>
            <button type="button" class="btn btn-danger" id="modmenu-delete-btn">削除</button>
          </div>

          <div class="modmenu-desc-card">
            <div class="modmenu-section-label">説明</div>
            <div class="modmenu-desc-text">${description ? MCEE.escapeHtml(description) : `<span class="modmenu-muted">説明文は登録されていません。</span>`}</div>
          </div>

          <div class="modmenu-meta-grid">
            <div class="modmenu-meta-item">
              <div class="modmenu-meta-label">ファイル名</div>
              <div class="modmenu-meta-value mono">${MCEE.escapeHtml(MCEE.mods.selectedFileName)}</div>
            </div>
            <div class="modmenu-meta-item">
              <div class="modmenu-meta-label">バージョン</div>
              <div class="modmenu-meta-value">${version ? `v${MCEE.escapeHtml(version)}` : "不明"}</div>
            </div>
            <div class="modmenu-meta-item">
              <div class="modmenu-meta-label">作者</div>
              <div class="modmenu-meta-value">${author ? MCEE.escapeHtml(author) : "不明"}</div>
            </div>
            <div class="modmenu-meta-item">
              <div class="modmenu-meta-label">サイズ</div>
              <div class="modmenu-meta-value">${MCEE.escapeHtml(mod.sizeText || "—")}</div>
            </div>
            ${info.id ? `
              <div class="modmenu-meta-item">
                <div class="modmenu-meta-label">Mod ID</div>
                <div class="modmenu-meta-value mono">${MCEE.escapeHtml(info.id)}</div>
              </div>
            ` : ""}
            <div class="modmenu-meta-item">
              <div class="modmenu-meta-label">ModMenu API</div>
              <div class="modmenu-meta-value">${info.hasModMenu ? `対応 (v${info.apiVersion || 1})` : "非対応 (標準 DLL)"}</div>
            </div>
          </div>

          ${updateAvail && catMatch ? `
            <div class="modmenu-update-banner">
              <div>
                <strong>新しいバージョンがあります (v${MCEE.escapeHtml(catMatch.version)})</strong>
                <div class="modmenu-muted">現在: v${MCEE.escapeHtml(mod.installedVersion || "?")}</div>
              </div>
              <button type="button" class="btn btn-accent" id="modmenu-update-btn">最新版に更新</button>
            </div>
          ` : ""}
        </div>
      `;

      const homeBtn = contentEl.querySelector("#modmenu-home-btn");
      if (homeBtn) homeBtn.onclick = () => MCEE.safeCall(() => MCEE.api("open_url", homepage));
      const openCfgBtn = contentEl.querySelector("#modmenu-open-cfg-btn");
      if (openCfgBtn) {
        openCfgBtn.onclick = () => {
          MCEE.mods.detailView = "config";
          MCEE.mods.renderDetail();
        };
      }
      const iniBtn = contentEl.querySelector("#modmenu-ini-btn");
      if (iniBtn) iniBtn.onclick = () => MCEE.safeCall(() => MCEE.api("open_mod_ini", MCEE.mods.selectedFileName));
      contentEl.querySelector("#modmenu-reveal-btn").onclick = () => MCEE.safeCall(() => MCEE.api("reveal_mod_in_explorer", MCEE.mods.selectedFileName));
      contentEl.querySelector("#modmenu-delete-btn").onclick = () => MCEE.safeCall(async () => {
        const ok = await MCEE.askYesNo(`${MCEE.mods.selectedFileName} を削除しますか？`, { force: true });
        if (ok) {
          await MCEE.api("delete_mod", MCEE.mods.selectedFileName);
          MCEE.showToast(`${MCEE.mods.selectedFileName} を削除しました`, "info");
          await MCEE.mods.refresh();
        }
      });
      const updBtn = contentEl.querySelector("#modmenu-update-btn");
      if (updBtn && catMatch) {
        updBtn.onclick = () => MCEE.safeCall(async () => {
          if (!catMatch.downloadUrl) throw new Error("ダウンロード URL が設定されていません。");
          await MCEE.api("download_mod_from_url", catMatch.downloadUrl, catMatch.fileName, catMatch.sha256 || "", {
            id: catMatch.id, name: catMatch.name, version: catMatch.version, author: catMatch.author,
            description: catMatch.description, homepage: catMatch.homepage, repo: catMatch.repo,
          });
          MCEE.showToast(`${catMatch.name || catMatch.fileName} を更新しました`);
          await MCEE.mods.refresh();
          await MCEE.mods.selectMod(MCEE.mods.selectedFileName, "info");
        });
      }
      return;
    }

    // Config View
    contentEl.innerHTML = `
      ${presets.length ? `
        <div class="modmenu-presets">
          <span>プリセット:</span>
          ${presets.map((p) => `<button type="button" class="btn" data-preset="${MCEE.escapeHtml(p.id || p.name)}">${MCEE.escapeHtml(p.name || p.id)}</button>`).join("")}
        </div>
      ` : ""}

      ${hasSchemaTabs ? `
        <div class="modmenu-tabs">
          ${menu.schema.tabs.map((t) => `<button type="button" class="modmenu-tab-btn ${t.id === MCEE.mods.activeTabId ? "active" : ""}" data-tab-id="${MCEE.escapeHtml(t.id)}">${MCEE.escapeHtml(t.title || t.id)}</button>`).join("")}
        </div>
      ` : ""}

      <div class="modmenu-body" id="modmenu-controls"></div>

      ${(caps.saveConfig || caps.resetConfig || caps.exportConfig || caps.importConfig) ? `
        <div class="modmenu-footer">
          <div class="modmenu-footer-left">
            ${caps.exportConfig ? `<button type="button" class="btn" id="modmenu-export-btn">エクスポート</button>` : ""}
            ${caps.importConfig ? `<button type="button" class="btn" id="modmenu-import-btn">インポート</button>` : ""}
            ${caps.resetConfig ? `<button type="button" class="btn btn-danger" id="modmenu-reset-btn">初期値に戻す</button>` : ""}
          </div>
          ${caps.saveConfig ? `<button type="button" class="btn btn-accent" id="modmenu-save-btn" ${MCEE.mods.dirty ? "" : "disabled"}>保存 (Ctrl+S)</button>` : ""}
        </div>
      ` : ""}
    `;

    contentEl.querySelectorAll("[data-preset]").forEach((b) => {
      b.onclick = () => MCEE.safeCall(async () => {
        const res = await MCEE.api("apply_mod_menu_preset", MCEE.mods.selectedFileName, b.dataset.preset);
        if (!res.ok) throw new Error(res.error || "プリセット適用に失敗しました");
        MCEE.showToast(res.message || "プリセットを適用しました");
        await MCEE.mods.selectMod(MCEE.mods.selectedFileName, "config");
      });
    });

    contentEl.querySelectorAll("[data-tab-id]").forEach((b) => {
      b.onclick = () => {
        MCEE.mods.activeTabId = b.dataset.tabId;
        MCEE.mods.renderDetail();
      };
    });

    const saveBtn = contentEl.querySelector("#modmenu-save-btn");
    if (saveBtn) saveBtn.onclick = () => MCEE.mods.saveActiveConfig();

    const resetBtn = contentEl.querySelector("#modmenu-reset-btn");
    if (resetBtn) {
      resetBtn.onclick = () => MCEE.safeCall(async () => {
        const ok = await MCEE.askYesNo("この Mod の設定を初期値に戻しますか？", { force: true });
        if (!ok) return;
        const res = await MCEE.api("reset_mod_menu_config", MCEE.mods.selectedFileName);
        if (!res.ok) throw new Error(res.error || "リセットに失敗しました");
        MCEE.mods.setDirty(false);
        MCEE.showToast(res.message || "初期値に戻しました");
        await MCEE.mods.selectMod(MCEE.mods.selectedFileName, "config");
      });
    }

    const expBtn = contentEl.querySelector("#modmenu-export-btn");
    if (expBtn) {
      expBtn.onclick = () => MCEE.safeCall(async () => {
        const res = await MCEE.api("export_mod_menu_config", MCEE.mods.selectedFileName);
        if (!res.ok) throw new Error(res.error || "エクスポート失敗");
        await navigator.clipboard.writeText(res.json || "{}");
        MCEE.showToast("設定 JSON をクリップボードにコピーしました");
      });
    }

    const impBtn = contentEl.querySelector("#modmenu-import-btn");
    if (impBtn) {
      impBtn.onclick = () => MCEE.safeCall(async () => {
        const raw = await MCEE.askText("設定をインポート", "JSON 文字列を貼り付けてください:", "");
        if (raw == null || !raw.trim()) return;
        const res = await MCEE.api("import_mod_menu_config", MCEE.mods.selectedFileName, raw);
        if (!res.ok) throw new Error(res.error || "インポート失敗");
        MCEE.showToast("設定をインポートしました");
        await MCEE.mods.selectMod(MCEE.mods.selectedFileName, "config");
      });
    }

    const bodyEl = contentEl.querySelector("#modmenu-controls");
    if (!controls.length) {
      bodyEl.innerHTML = `<div class="mods-detail-empty" style="padding:28px;">この Mod は宣言的な設定項目を公開していません。${caps.openConfigWindow ? "<br/>上の「独自UIを開く」から設定できます。" : ""}</div>`;
      return;
    }

    MCEE.mods._renderControlsInto(bodyEl, controls);
  },

  _renderControlsInto(container, controls) {
    let targetStack = [container];
    const currentTarget = () => targetStack[targetStack.length - 1];

    for (const c of controls) {
      if (c.type === "collapsibleStart") {
        const details = document.createElement("details");
        details.className = "modmenu-collapsible";
        details.open = c.defaultOpen !== false;
        const sum = document.createElement("summary");
        sum.textContent = c.title || "セクション";
        const inner = document.createElement("div");
        inner.className = "modmenu-collapsible-body";
        details.append(sum, inner);
        currentTarget().appendChild(details);
        targetStack.push(inner);
        continue;
      }
      if (c.type === "collapsibleEnd") {
        if (targetStack.length > 1) targetStack.pop();
        continue;
      }
      const node = MCEE.mods._buildControlNode(c);
      if (node) {
        if (c.visibleWhen) {
          node.dataset.visibleWhen = c.visibleWhen;
          node.style.display = MCEE.mods._evalVisibleWhen(c.visibleWhen) ? "" : "none";
        }
        currentTarget().appendChild(node);
      }
    }
  },

  _updateVisibility() {
    document.querySelectorAll("#modmenu-controls [data-visible-when]").forEach((el) => {
      el.style.display = MCEE.mods._evalVisibleWhen(el.dataset.visibleWhen) ? "" : "none";
    });
  },

  _setValue(key, val) {
    MCEE.mods.activeValues[key] = val;
    MCEE.mods.setDirty(true);
    MCEE.mods._updateVisibility();
  },

  _buildControlNode(c) {
    const meta = c.meta || {};
    const unit = meta.unit ? ` ${meta.unit}` : "";

    if (c.type === "category") {
      const h = document.createElement("div");
      h.className = "modmenu-category";
      h.textContent = c.title || "";
      return h;
    }
    if (c.type === "separator") {
      const hr = document.createElement("hr");
      hr.className = "modmenu-sep";
      return hr;
    }
    if (c.type === "infoText") {
      const box = document.createElement("div");
      const sty = ["note", "tip", "warning", "error"][c.style || 0] || "note";
      box.className = `modmenu-info modmenu-info-${sty}`;
      box.innerHTML = `${c.title ? `<strong>${MCEE.escapeHtml(c.title)}</strong><br/>` : ""}${MCEE.escapeHtml(c.text || "")}`;
      return box;
    }
    if (c.type === "progressBar") {
      const box = document.createElement("div");
      box.className = "modmenu-row";
      const pct = Math.max(0, Math.min(100, Number(c.percent || 0)));
      box.innerHTML = `
        <div class="modmenu-row-info"><div class="modmenu-row-label">${MCEE.escapeHtml(c.label || "")}</div><div class="modmenu-row-desc">${MCEE.escapeHtml(c.statusText || "")}</div></div>
        <div style="width:180px;"><div class="progress-track" style="margin:0;"><div class="progress-fill" style="width:${pct}%;"></div></div></div>
      `;
      return box;
    }
    if (c.type === "badge") {
      const box = document.createElement("div");
      box.className = "modmenu-row";
      const cls = ["", "accent", "success", "warn", "danger"][c.style || 0] || "";
      box.innerHTML = `
        <div class="modmenu-row-info"><div class="modmenu-row-label">${MCEE.escapeHtml(c.label || "")}</div></div>
        <span class="mod-chip ${cls}">${MCEE.escapeHtml(c.badgeText || "")}</span>
      `;
      return box;
    }
    if (c.type === "customHtml") {
      const frame = document.createElement("iframe");
      frame.className = "modmenu-custom-frame";
      frame.setAttribute("sandbox", "allow-scripts");
      if (c.heightPx > 0) frame.style.height = `${c.heightPx}px`;
      frame.srcdoc = c.html || "";
      return frame;
    }

    const row = document.createElement("div");
    row.className = "modmenu-row";
    const info = document.createElement("div");
    info.className = "modmenu-row-info";
    info.innerHTML = `<div class="modmenu-row-label">${MCEE.escapeHtml(c.label || c.key || "")}</div>` +
      (c.description ? `<div class="modmenu-row-desc">${MCEE.escapeHtml(c.description)}</div>` : "");
    const ctrl = document.createElement("div");
    ctrl.className = "modmenu-row-control";
    row.append(info, ctrl);

    const cur = MCEE.mods.activeValues[c.key] !== undefined ? MCEE.mods.activeValues[c.key] : c.value;

    if (c.type === "bool" || c.type === "toggle") {
      ctrl.innerHTML = `<label class="switch"><input type="checkbox" ${cur ? "checked" : ""} /><span class="switch-slider"></span></label>`;
      ctrl.querySelector("input").onchange = (e) => MCEE.mods._setValue(c.key, e.target.checked);
    } else if (c.type === "int" || c.type === "float") {
      const inp = document.createElement("input");
      inp.type = "number";
      inp.className = "input";
      inp.style.width = "120px";
      inp.value = cur ?? 0;
      if (c.min !== undefined) inp.min = c.min;
      if (c.max !== undefined) inp.max = c.max;
      if (c.step !== undefined) inp.step = c.step;
      inp.oninput = () => MCEE.mods._setValue(c.key, c.type === "int" ? parseInt(inp.value || "0", 10) : parseFloat(inp.value || "0"));
      ctrl.appendChild(inp);
      if (unit) ctrl.insertAdjacentHTML("beforeend", `<span class="modmenu-unit">${MCEE.escapeHtml(unit)}</span>`);
    } else if (c.type === "intSlider" || c.type === "floatSlider") {
      const slider = document.createElement("input");
      slider.type = "range";
      slider.min = c.min ?? 0;
      slider.max = c.max ?? 100;
      slider.step = c.step ?? (c.type === "intSlider" ? 1 : 0.1);
      slider.value = cur ?? 0;
      const valLbl = document.createElement("span");
      valLbl.className = "modmenu-slider-val";
      valLbl.textContent = `${slider.value}${unit}`;
      slider.oninput = () => {
        valLbl.textContent = `${slider.value}${unit}`;
        MCEE.mods._setValue(c.key, c.type === "intSlider" ? parseInt(slider.value, 10) : parseFloat(slider.value));
      };
      ctrl.append(slider, valLbl);
    } else if (c.type === "string" || c.type === "password") {
      const inp = document.createElement("input");
      inp.type = c.type === "password" ? "password" : "text";
      inp.className = "input";
      inp.style.width = "220px";
      inp.value = cur ?? "";
      if (meta.placeholder) inp.placeholder = meta.placeholder;
      inp.oninput = () => MCEE.mods._setValue(c.key, inp.value);
      ctrl.appendChild(inp);
    } else if (c.type === "multiline" || c.type === "jsonEditor") {
      row.classList.add("modmenu-row-stack");
      const ta = document.createElement("textarea");
      ta.className = "input modmenu-textarea" + (c.type === "jsonEditor" ? " mono" : "");
      ta.rows = c.heightLines || (c.type === "jsonEditor" ? 6 : 4);
      ta.value = typeof cur === "string" ? cur : JSON.stringify(cur ?? {}, null, 2);
      ta.oninput = () => MCEE.mods._setValue(c.key, ta.value);
      ctrl.appendChild(ta);
    } else if (c.type === "choice") {
      const sel = document.createElement("select");
      sel.className = "input";
      (c.options || []).forEach((opt, i) => {
        const o = document.createElement("option");
        o.value = String(i);
        o.textContent = opt;
        if (i === Number(cur)) o.selected = true;
        sel.appendChild(o);
      });
      sel.onchange = () => MCEE.mods._setValue(c.key, parseInt(sel.value, 10));
      ctrl.appendChild(sel);
    } else if (c.type === "segmented") {
      const grp = document.createElement("div");
      grp.className = "choice-group";
      (c.options || []).forEach((opt, i) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "choice-btn" + (i === Number(cur) ? " active" : "");
        b.textContent = opt;
        b.onclick = () => {
          grp.querySelectorAll(".choice-btn").forEach((x) => x.classList.remove("active"));
          b.classList.add("active");
          MCEE.mods._setValue(c.key, i);
        };
        grp.appendChild(b);
      });
      ctrl.appendChild(grp);
    } else if (c.type === "color") {
      const num = Number(cur ?? 0xFFFFFF);
      const hex = "#" + (num & 0xFFFFFF).toString(16).padStart(6, "0");
      const inp = document.createElement("input");
      inp.type = "color";
      inp.value = hex;
      const lbl = document.createElement("span");
      lbl.className = "modmenu-unit";
      lbl.textContent = hex.toUpperCase();
      inp.oninput = () => {
        lbl.textContent = inp.value.toUpperCase();
        MCEE.mods._setValue(c.key, parseInt(inp.value.slice(1), 16));
      };
      ctrl.append(inp, lbl);
    } else if (c.type === "filepath" || c.type === "imagePicker") {
      const inp = document.createElement("input");
      inp.type = "text";
      inp.className = "input";
      inp.style.width = "190px";
      inp.value = cur ?? "";
      inp.oninput = () => MCEE.mods._setValue(c.key, inp.value);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn";
      btn.textContent = "参照";
      btn.onclick = () => MCEE.safeCall(async () => {
        const chosen = await MCEE.api("browse_mod_file_path", Boolean(c.isFolder), c.type === "imagePicker" ? "Images (*.png;*.jpg;*.ico;*.bmp)" : (c.filter || ""));
        if (chosen) {
          inp.value = chosen;
          MCEE.mods._setValue(c.key, chosen);
        }
      });
      ctrl.append(inp, btn);
    } else if (c.type === "keybind") {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn";
      btn.textContent = cur ? `VK 0x${Number(cur).toString(16).toUpperCase()}` : "未設定";
      btn.onclick = () => {
        btn.textContent = "キーを入力...";
        const onKey = (ev) => {
          ev.preventDefault();
          window.removeEventListener("keydown", onKey, true);
          const vk = ev.key === "Escape" ? 0 : ev.keyCode;
          btn.textContent = vk ? `VK 0x${vk.toString(16).toUpperCase()}` : "未設定";
          MCEE.mods._setValue(c.key, vk);
        };
        window.addEventListener("keydown", onKey, true);
      };
      ctrl.appendChild(btn);
    } else if (c.type === "button") {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-accent";
      btn.textContent = c.buttonText || "実行";
      btn.onclick = () => MCEE.safeCall(async () => {
        const res = await MCEE.api("run_mod_menu_action", MCEE.mods.selectedFileName, c.actionKey);
        if (!res.ok) throw new Error(res.error || "アクション失敗");
        MCEE.showToast(res.message || "実行しました");
      });
      ctrl.appendChild(btn);
    } else if (c.type === "stringList") {
      row.classList.add("modmenu-row-stack");
      const items = Array.isArray(cur) ? [...cur] : [];
      const wrap = document.createElement("div");
      wrap.className = "modmenu-list-editor";
      const renderItems = () => {
        wrap.innerHTML = "";
        items.forEach((it, idx) => {
          const line = document.createElement("div");
          line.className = "modmenu-list-line";
          line.innerHTML = `<input type="text" class="input" style="flex:1;" value="${MCEE.escapeHtml(it)}" /><button type="button" class="btn btn-danger">削除</button>`;
          line.querySelector("input").oninput = (e) => { items[idx] = e.target.value; MCEE.mods._setValue(c.key, [...items]); };
          line.querySelector("button").onclick = () => { items.splice(idx, 1); MCEE.mods._setValue(c.key, [...items]); renderItems(); };
          wrap.appendChild(line);
        });
        const addBtn = document.createElement("button");
        addBtn.type = "button";
        addBtn.className = "btn";
        addBtn.textContent = "+ 項目を追加";
        addBtn.onclick = () => { items.push(""); MCEE.mods._setValue(c.key, [...items]); renderItems(); };
        wrap.appendChild(addBtn);
      };
      renderItems();
      ctrl.appendChild(wrap);
    } else if (c.type === "keyValueMap") {
      row.classList.add("modmenu-row-stack");
      const obj = cur && typeof cur === "object" ? { ...cur } : {};
      const ta = document.createElement("textarea");
      ta.className = "input modmenu-textarea mono";
      ta.rows = 4;
      ta.value = JSON.stringify(obj, null, 2);
      ta.oninput = () => {
        try {
          MCEE.mods._setValue(c.key, JSON.parse(ta.value));
        } catch (_e) {
          MCEE.mods.setDirty(true);
        }
      };
      ctrl.appendChild(ta);
    }

    return row;
  },

  async saveActiveConfig() {
    if (!MCEE.mods.selectedFileName || !MCEE.mods.activeMenu) return;
    await MCEE.safeCall(async () => {
      const res = await MCEE.api("save_mod_menu_config", MCEE.mods.selectedFileName, MCEE.mods.activeValues);
      if (!res.ok) throw new Error(res.error || "保存に失敗しました");
      MCEE.mods.setDirty(false);
      MCEE.showToast(res.message || "Mod 設定を保存しました");
    });
  },

  async loadCatalog(resolveReleases = true) {
    const metaEl = document.getElementById("mods-cat-meta");
    if (metaEl) metaEl.textContent = "カタログを取得中...";
    const man = await MCEE.api("load_mod_catalog", resolveReleases);
    MCEE.mods.catalog = man.mods || [];
    MCEE.mods.catalogSource = man.source || "";
    MCEE.mods.catalogIsRemote = Boolean(man.isRemote);
    if (metaEl) {
      metaEl.textContent = `${man.name || "Catalog"} (${man.isRemote ? "リモート" : "ローカル"}) — ${MCEE.mods.catalog.length} 件`;
    }
    MCEE.mods.renderCatalog();
    MCEE.mods.renderList();
  },

  renderCatalog() {
    const grid = document.getElementById("mods-cat-grid");
    if (!grid) return;
    const q = MCEE.mods.catalogQuery;
    const items = MCEE.mods.catalog.filter((c) => {
      if (!q) return true;
      return `${c.name} ${c.author} ${c.description} ${c.category} ${(c.tags || []).join(" ")}`.toLowerCase().includes(q);
    });
    if (!items.length) {
      grid.innerHTML = `<div class="mods-detail-empty">一致する Mod が見つかりませんでした。</div>`;
      return;
    }
    grid.innerHTML = "";
    for (const c of items) {
      const installed = MCEE.mods.mods.find((m) => m.fileName.toLowerCase() === (c.fileName || "").toLowerCase());
      const hasUpdate = installed && c.version && installed.installedVersion && MCEE.compareVersions(c.version, installed.installedVersion) > 0;
      const title = c.name || c.fileName;
      const iconStyle = MCEE.mods._getIconStyle(title);
      const iconText = MCEE.mods._getIconText(title);
      const card = document.createElement("div");
      card.className = "surface mod-cat-card";
      card.innerHTML = `
        <div class="mod-cat-head">
          <div class="modmenu-icon modmenu-icon-sm" style="${iconStyle}">${MCEE.escapeHtml(iconText)}</div>
          <div class="mod-cat-head-info">
            <div class="mod-cat-title">${MCEE.escapeHtml(title)}</div>
            <div class="mod-cat-meta">${MCEE.escapeHtml(c.category || "")}${c.author ? ` · ${MCEE.escapeHtml(c.author)}` : ""}</div>
          </div>
          ${c.version ? `<span class="mod-chip">v${MCEE.escapeHtml(c.version)}</span>` : ""}
        </div>
        <div class="mod-cat-desc">${MCEE.escapeHtml(c.description || "")}</div>
        <div class="mod-cat-actions">
          <button type="button" class="btn ${hasUpdate ? "btn-accent" : installed ? "" : "btn-accent"}" data-dl>${hasUpdate ? "最新版に更新" : installed ? "再インストール" : "インストール"}</button>
          ${c.homepage ? `<button type="button" class="btn" data-home>詳細</button>` : ""}
        </div>
      `;
      card.querySelector("[data-dl]").onclick = () => MCEE.safeCall(async () => {
        if (!c.downloadUrl) throw new Error("ダウンロード URL が設定されていません。");
        await MCEE.api("download_mod_from_url", c.downloadUrl, c.fileName, c.sha256 || "", {
          id: c.id, name: c.name, version: c.version, author: c.author, description: c.description, homepage: c.homepage, repo: c.repo,
        });
        MCEE.showToast(`${c.name || c.fileName} をインストールしました`);
        await MCEE.mods.refresh();
      });
      const homeBtn = card.querySelector("[data-home]");
      if (homeBtn) homeBtn.onclick = () => MCEE.safeCall(() => MCEE.api("open_url", c.homepage));
      grid.appendChild(card);
    }
  },

  async launchWithMods() {
    const btn = document.getElementById("mods-launch-btn");
    if (btn) btn.disabled = true;
    try {
      await MCEE.safeCall(async () => {
        const res = await MCEE.api("launch_minecraft_with_mods", true);
        const loaded = (res.loaded || []).length;
        const errs = res.errors || [];
        if (errs.length) {
          await MCEE.showError(`一部の DLL の読み込みに失敗しました:\n\n` + errs.map((e) => `- ${e.fileName}: ${e.error}`).join("\n"));
        } else {
          MCEE.showToast(`UWP版を Mod 入りで起動しました (${loaded} DLL)`, "success");
        }
      });
    } finally {
      setTimeout(() => { if (btn) btn.disabled = false; }, 1200);
    }
  },

  async openDirectUrlDialog() {
    const url = await MCEE.askText("URL から直接ダウンロード", "HTTP/HTTPS の .dll URL を入力してください:", "");
    if (!url || !url.trim()) return;
    await MCEE.safeCall(async () => {
      const res = await MCEE.api("download_mod_from_url", url.trim(), "", "", null);
      MCEE.showToast(`${res.fileName} をインストールしました`);
      await MCEE.mods.refresh();
    });
  },

  async openSettingsDialog() {
    const wrap = document.createElement("div");
    wrap.className = "mods-dialog-form";
    wrap.innerHTML = `
      <label class="form-field"><span>UWP AUMID</span><input type="text" class="input input-card" id="mod-cfg-aumid" value="${MCEE.escapeHtml(MCEE.mods.aumid)}" /></label>
      <label class="form-field"><span>リモート マニフェスト URL (空欄でローカル使用)</span><input type="text" class="input input-card" id="mod-cfg-url" value="${MCEE.escapeHtml(MCEE.mods.manifestUrl)}" placeholder="https://example.com/mods_manifest.json" /></label>
    `;
    const ok = await MCEE.openModal({
      title: "Mod ローダー設定",
      bodyNode: wrap,
      buttons: [
        { label: "キャンセル", value: false },
        { label: "保存", kind: "accent", value: true },
      ],
    });
    if (!ok) return;
    await MCEE.safeCall(async () => {
      const res = await MCEE.api("save_mod_settings", wrap.querySelector("#mod-cfg-aumid").value, wrap.querySelector("#mod-cfg-url").value);
      MCEE.mods.aumid = res.aumid;
      MCEE.mods.manifestUrl = res.manifestUrl;
      MCEE.showToast("Mod 設定を保存しました");
    });
  },

  async openPinDialog() {
    await MCEE.mods.refresh();
    const sc = MCEE.mods.shortcuts || {};
    const wrap = document.createElement("div");
    wrap.className = "mods-dialog-form";
    wrap.innerHTML = `
      <div class="pre-text">Mod を適用して UWP版 Minecraft Education を直接起動するショートカットを登録できます。</div>
      <div class="status-box" id="pin-status-box">スタートメニュー: ${sc.startMenuRegistered ? "登録済み" : "未登録"}\nデスクトップ: ${sc.desktopExists ? "作成済み" : "未作成"}</div>
      <div class="edition-btn-row">
        <button type="button" class="btn btn-accent" id="pin-reg-start">スタートメニューに登録</button>
        <button type="button" class="btn" id="pin-unreg-start">スタートメニュー解除</button>
        <button type="button" class="btn" id="pin-desktop">デスクトップに作成</button>
        <button type="button" class="btn" id="pin-taskbar">タスクバー固定用に開く</button>
      </div>
      <div class="modmenu-info modmenu-info-tip" style="margin-top:6px;">
        <strong>タスクバーにピン留めする方法:</strong><br/>
        「タスクバー固定用に開く」を押すとエクスプローラーでショートカットが選択されます。右クリック →「タスクバーにピン留めする」（Windows 11 は「その他のオプションを表示」内）を選んでください。
      </div>
    `;
    const refreshStatus = async () => {
      const st = await MCEE.api("get_mods_state");
      const s = st.shortcuts || {};
      wrap.querySelector("#pin-status-box").textContent = `スタートメニュー: ${s.startMenuRegistered ? "登録済み" : "未登録"}\nデスクトップ: ${s.desktopExists ? "作成済み" : "未作成"}`;
    };
    wrap.querySelector("#pin-reg-start").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("register_mod_start_menu");
      await refreshStatus();
      MCEE.showToast("スタートメニューに登録しました");
    });
    wrap.querySelector("#pin-unreg-start").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("unregister_mod_start_menu");
      await refreshStatus();
      MCEE.showToast("スタートメニュー登録を解除しました", "info");
    });
    wrap.querySelector("#pin-desktop").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("create_mod_desktop_shortcut");
      await refreshStatus();
      MCEE.showToast("デスクトップにショートカットを作成しました");
    });
    wrap.querySelector("#pin-taskbar").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("open_mod_shortcut_for_pinning");
      await refreshStatus();
    });
    await MCEE.openModal({
      title: "スタートメニュー / タスクバーに固定",
      bodyNode: wrap,
      buttons: [{ label: "閉じる", kind: "accent", value: true }],
    });
  },
};
