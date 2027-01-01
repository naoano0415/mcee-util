/* Settings tab - Modern 2-column layout with search, status chips, and copy helpers */
window.MCEE = window.MCEE || {};

MCEE.settings = {
  page: "general",
  searchQuery: "",
  storeVersions: [],

  CATEGORIES: [
    { key: "general", icon: "\uE771", label: "一般", keywords: "言語 language テーマ theme ライト ダーク システム 確認 ダイアログ" },
    { key: "edition", icon: "\uE7FC", label: "Minecraft本体", keywords: "uwp aumid mod スタートメニュー タスクバー ピン留め ショートカット" },
    { key: "download", icon: "\uE896", label: "ダウンロード", keywords: "保存先 フォルダ download 参照" },
    { key: "update", icon: "\uE895", label: "アップデート", keywords: "更新 update バージョン github プレリリース" },
    { key: "advanced", icon: "\uE7B8", label: "データ", keywords: "フォルダ パス com.mojang バックアップ backup 復元 restore config 関連付け アプリ情報" },
  ],

  build(container) {
    const tr = MCEE.tr;
    container.innerHTML = `
      <div class="settings-tab">
        <div class="settings-header">
          <div>
            <div class="page-heading">${MCEE.escapeHtml(tr("設定"))}</div>
            <div class="page-sub">${MCEE.escapeHtml(tr("表示、Minecraft本体、ダウンロード、更新、データ管理の設定を変更できます。"))}</div>
          </div>
          <div class="settings-search-wrap">
            <span class="settings-search-icon">&#xE721;</span>
            <input type="text" class="input input-card" id="settings-search" placeholder="${MCEE.escapeHtml(tr("設定を検索..."))}" />
          </div>
        </div>

        <div class="settings-shell">
          <nav class="settings-nav" id="settings-nav">
            ${MCEE.settings.CATEGORIES.map((c) => `
              <button type="button" class="settings-nav-btn" data-cat="${c.key}">
                <span class="settings-nav-icon">${c.icon}</span>
                <span>${MCEE.escapeHtml(tr(c.label))}</span>
              </button>
            `).join("")}
          </nav>
          <div class="settings-scroll" id="settings-body"></div>
        </div>
      </div>
    `;

    container.querySelectorAll("#settings-nav .settings-nav-btn").forEach((btn) => {
      btn.onclick = () => {
        const search = document.getElementById("settings-search");
        if (search && search.value) {
          search.value = "";
          MCEE.settings.searchQuery = "";
        }
        MCEE.settings.showPage(btn.dataset.cat);
      };
    });

    const searchInput = container.querySelector("#settings-search");
    searchInput.addEventListener("input", () => {
      MCEE.settings.searchQuery = searchInput.value.trim().toLowerCase();
      MCEE.settings.applyFilter();
    });

    MCEE.settings.showPage(MCEE.state.settingsPage || "general");
  },

  applyFilter() {
    const q = MCEE.settings.searchQuery;
    const navButtons = document.querySelectorAll("#settings-nav .settings-nav-btn");
    if (!q) {
      navButtons.forEach((b) => { b.style.opacity = "1"; });
      MCEE.settings.showPage(MCEE.settings.page);
      return;
    }
    let firstMatch = null;
    MCEE.settings.CATEGORIES.forEach((c) => {
      const btn = document.querySelector(`#settings-nav .settings-nav-btn[data-cat="${c.key}"]`);
      const matched = (c.label + " " + c.keywords).toLowerCase().includes(q);
      if (btn) btn.style.opacity = matched ? "1" : "0.35";
      if (matched && !firstMatch) firstMatch = c.key;
    });
    if (firstMatch) {
      MCEE.settings.showPage(firstMatch);
    } else {
      const body = document.getElementById("settings-body");
      if (body) {
        body.innerHTML = `<div class="surface settings-section settings-empty">「${MCEE.escapeHtml(q)}」に一致する設定が見つかりませんでした。</div>`;
      }
    }
  },

  showPage(cat) {
    MCEE.settings.page = cat;
    MCEE.state.settingsPage = cat;
    document.querySelectorAll("#settings-nav .settings-nav-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.cat === cat);
    });
    const body = document.getElementById("settings-body");
    if (!body) return;
    if (cat === "general") MCEE.settings.renderGeneral(body);
    else if (cat === "edition") MCEE.settings.renderEdition(body);
    else if (cat === "download") MCEE.settings.renderDownload(body);
    else if (cat === "update") MCEE.settings.renderUpdate(body);
    else if (cat === "advanced") MCEE.settings.renderAdvanced(body);
  },

  renderGeneral(body) {
    const tr = MCEE.tr;
    const cfg = MCEE.state.config || {};
    const lang = cfg.language || "system";
    const theme = cfg.theme || "system";
    const confirm = cfg.confirm_dialogs !== false;

    body.innerHTML = `
      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE771;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("表示"))}</div>
        </div>
        <div class="settings-section-desc">${MCEE.escapeHtml(tr("アプリの表示言語と配色を変更します。"))}</div>
        <div class="setting-row">
          <div class="setting-row-info">
            <div class="setting-row-title">${MCEE.escapeHtml(tr("言語"))}</div>
            <div class="setting-row-desc">${MCEE.escapeHtml(tr("変更するとアプリ画面を再構築します。"))}</div>
          </div>
          <div class="choice-group" id="set-lang-group">
            <button type="button" class="choice-btn ${lang === "system" ? "active" : ""}" data-val="system">システム</button>
            <button type="button" class="choice-btn ${lang === "ja" ? "active" : ""}" data-val="ja">日本語</button>
            <button type="button" class="choice-btn ${lang === "en" ? "active" : ""}" data-val="en">English</button>
          </div>
        </div>
        <div class="setting-row last">
          <div class="setting-row-info">
            <div class="setting-row-title">${MCEE.escapeHtml(tr("テーマ"))}</div>
            <div class="setting-row-desc">${MCEE.escapeHtml(tr("ライト / ダーク / Windowsの設定に合わせる"))}</div>
          </div>
          <div class="choice-group" id="set-theme-group">
            <button type="button" class="choice-btn ${theme === "light" ? "active" : ""}" data-val="light">ライト</button>
            <button type="button" class="choice-btn ${theme === "dark" ? "active" : ""}" data-val="dark">ダーク</button>
            <button type="button" class="choice-btn ${theme === "system" ? "active" : ""}" data-val="system">システム</button>
          </div>
        </div>
      </div>

      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE7BA;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("操作"))}</div>
        </div>
        <div class="settings-section-desc">${MCEE.escapeHtml(tr("確認メッセージなど、アプリの操作方法を設定します。"))}</div>
        <div class="setting-row last">
          <div class="setting-row-info">
            <div class="setting-row-title">${MCEE.escapeHtml(tr("確認ダイアログを表示する"))}</div>
            <div class="setting-row-desc">${MCEE.escapeHtml(tr("削除、復元、インポート前に確認を表示します。"))}</div>
          </div>
          <label class="switch">
            <input type="checkbox" id="set-confirm-toggle" ${confirm ? "checked" : ""} />
            <span class="switch-slider"></span>
          </label>
        </div>
      </div>
    `;

    body.querySelectorAll("#set-lang-group .choice-btn").forEach((b) => {
      b.onclick = () => MCEE.safeCall(() => MCEE.changeLanguage(b.dataset.val));
    });
    body.querySelectorAll("#set-theme-group .choice-btn").forEach((b) => {
      b.onclick = () => MCEE.safeCall(async () => {
        await MCEE.changeTheme(b.dataset.val);
        body.querySelectorAll("#set-theme-group .choice-btn").forEach((x) => x.classList.toggle("active", x.dataset.val === b.dataset.val));
      });
    });
    body.querySelector("#set-confirm-toggle").onchange = (e) => MCEE.safeCall(async () => {
      await MCEE.api("set_confirm_dialogs", e.target.checked);
      MCEE.state.config.confirm_dialogs = e.target.checked;
      MCEE.showToast("設定を保存しました", "info", 1500);
    });
  },

  async renderEdition(body) {
    const tr = MCEE.tr;
    body.innerHTML = `
      <div class="status-chip-grid">
        <div class="status-chip">
          <div class="status-chip-label">対象</div>
          <div class="status-chip-value ok">UWP版</div>
        </div>
        <div class="status-chip">
          <div class="status-chip-label">スタートメニュー (Mod)</div>
          <div class="status-chip-value" id="chip-mod-startmenu">確認中...</div>
        </div>
        <div class="status-chip">
          <div class="status-chip-label">Mod ローダー</div>
          <div class="status-chip-value ok">EducationDLL 互換 / API v3</div>
        </div>
      </div>

      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE7FC;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("UWP版 Minecraft Education"))}</div>
        </div>
        <div class="settings-section-desc">${MCEE.escapeHtml(tr("スキン・パック・ワールド・バックアップ・Mod はすべて UWP版を対象に動作します。"))}</div>
        <div class="status-box" id="set-ed-status">読み込み中...</div>
      </div>

      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE71D;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("Mod入り起動ショートカット / ピン留め"))}</div>
        </div>
        <div class="settings-section-desc">Mod を自動適用して UWP版を起動するショートカットをスタートメニューやデスクトップに追加し、タスクバーへピン留めできます。</div>
        <div class="edition-btn-row">
          <button type="button" class="btn btn-accent" id="set-mod-start-reg">スタートメニューに登録</button>
          <button type="button" class="btn" id="set-mod-start-unreg">登録を解除</button>
          <button type="button" class="btn" id="set-mod-desktop">デスクトップに作成</button>
          <button type="button" class="btn" id="set-mod-pin-guide">タスクバーに固定 (開く)</button>
        </div>
        <div class="status-box" id="set-mod-shortcut-info" style="margin-top:8px;">確認中...</div>
      </div>
    `;

    body.querySelector("#set-mod-start-reg").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("register_mod_start_menu");
      await MCEE.settings.refreshEditionStatus();
      MCEE.showToast("スタートメニューに「Minecraft Education (Mod)」を登録しました");
    });
    body.querySelector("#set-mod-start-unreg").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("unregister_mod_start_menu");
      await MCEE.settings.refreshEditionStatus();
      MCEE.showToast("スタートメニュー登録を解除しました", "info");
    });
    body.querySelector("#set-mod-desktop").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("create_mod_desktop_shortcut");
      await MCEE.settings.refreshEditionStatus();
      MCEE.showToast("デスクトップにショートカットを作成しました");
    });
    body.querySelector("#set-mod-pin-guide").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("open_mod_shortcut_for_pinning");
      await MCEE.settings.refreshEditionStatus();
      await MCEE.showInfo("エクスプローラーで「Minecraft Education (Mod)」ショートカットを表示しました。\n右クリック →「タスクバーにピン留めする」（Windows 11 では「その他のオプションを表示」内）を選択してください。");
    });

    MCEE.settings.refreshEditionStatus();
  },

  async refreshEditionStatus() {
    const statusEl = document.getElementById("set-ed-status");
    const infoEl = document.getElementById("set-mod-shortcut-info");
    if (!statusEl) return;
    const [edSt, modsSt] = await Promise.all([
      MCEE.api("get_edition_status"),
      MCEE.api("get_mods_state"),
    ]);
    statusEl.textContent = `com.mojang: ${edSt.comMojangDir}\nAUMID: ${modsSt.aumid}`;
    const sc = modsSt.shortcuts || {};
    const chipStart = document.getElementById("chip-mod-startmenu");
    if (chipStart) {
      chipStart.textContent = sc.startMenuRegistered ? "登録済み" : "未登録";
      chipStart.className = "status-chip-value " + (sc.startMenuRegistered ? "ok" : "");
    }
    if (infoEl) {
      infoEl.textContent = `スタートメニュー: ${sc.startMenuRegistered ? "登録済み" : "未登録"}  /  デスクトップ: ${sc.desktopExists ? "作成済み" : "未作成"}\nmods フォルダ: ${modsSt.modsDir}`;
    }
  },

  renderDownload(body) {
    const tr = MCEE.tr;
    const dir = MCEE.state.config.download_dir || "downloads";
    body.innerHTML = `
      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE896;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("保存"))}</div>
        </div>
        <div class="settings-section-desc">${MCEE.escapeHtml(tr("ダウンロードファイルの保存先を設定します。"))}</div>
        <div class="setting-row last">
          <div class="setting-row-info">
            <div class="setting-row-title">${MCEE.escapeHtml(tr("保存先"))}</div>
            <div class="setting-row-desc">${MCEE.escapeHtml(tr("相対パスはアプリのフォルダ基準になります。"))}</div>
          </div>
          <div class="setting-row-control">
            <input type="text" class="input" id="set-dl-dir" style="width:240px;" value="${MCEE.escapeHtml(dir)}" />
            <button type="button" class="btn btn-accent" id="set-dl-save">保存</button>
            <button type="button" class="btn" id="set-dl-browse">参照</button>
            <button type="button" class="btn" id="set-dl-open">開く</button>
          </div>
        </div>
        <div class="status-box" id="set-dl-resolved"></div>
      </div>
    `;
    const input = body.querySelector("#set-dl-dir");
    const resolvedEl = body.querySelector("#set-dl-resolved");
    const save = async () => {
      const res = await MCEE.api("set_download_dir", input.value);
      MCEE.state.config.download_dir = res.download_dir;
      if (resolvedEl) resolvedEl.textContent = `現在の保存先: ${res.resolved}`;
      MCEE.showToast("ダウンロード保存先を保存しました", "info", 1500);
    };
    body.querySelector("#set-dl-save").onclick = () => MCEE.safeCall(save);
    input.addEventListener("change", () => MCEE.safeCall(save));
    body.querySelector("#set-dl-browse").onclick = () => MCEE.safeCall(async () => {
      const res = await MCEE.api("browse_download_dir");
      if (res) {
        input.value = res.download_dir;
        MCEE.state.config.download_dir = res.download_dir;
        if (resolvedEl) resolvedEl.textContent = `現在の保存先: ${res.resolved}`;
        MCEE.showToast("ダウンロード保存先を変更しました");
      }
    });
    body.querySelector("#set-dl-open").onclick = () => MCEE.safeCall(() => MCEE.api("open_downloads_folder"));
  },

  renderUpdate(body) {
    const tr = MCEE.tr;
    const cfg = MCEE.state.config || {};
    body.innerHTML = `
      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE895;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("バージョン情報"))}</div>
        </div>
        <div class="settings-section-desc">GitHub Releasesから新しいバージョンを確認します。</div>
        <div class="setting-row last">
          <div class="setting-row-info">
            <div class="setting-row-title">${MCEE.escapeHtml(MCEE.state.appName)}  v${MCEE.escapeHtml(MCEE.state.appVersion)}</div>
            <div class="setting-row-desc">Repository: ${MCEE.escapeHtml(MCEE.state.updateRepo)}</div>
          </div>
          <button type="button" class="btn btn-accent" id="set-check-update">更新を確認</button>
        </div>
      </div>
      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE713;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("更新確認"))}</div>
        </div>
        <div class="settings-section-desc">更新を確認するタイミングと対象を設定します。</div>
        <div class="setting-row">
          <div class="setting-row-info">
            <div class="setting-row-title">起動時に更新を確認する</div>
            <div class="setting-row-desc">アプリ起動時にバックグラウンドで確認します。</div>
          </div>
          <label class="switch">
            <input type="checkbox" id="set-upd-startup" ${cfg.check_updates_on_startup ? "checked" : ""} />
            <span class="switch-slider"></span>
          </label>
        </div>
        <div class="setting-row last">
          <div class="setting-row-info">
            <div class="setting-row-title">プレリリースも対象にする</div>
            <div class="setting-row-desc">正式版より先に試験版を受け取ります。</div>
          </div>
          <label class="switch">
            <input type="checkbox" id="set-upd-pre" ${cfg.include_prerelease_updates ? "checked" : ""} />
            <span class="switch-slider"></span>
          </label>
        </div>
      </div>
    `;
    const save = () => MCEE.safeCall(async () => {
      const s = body.querySelector("#set-upd-startup").checked;
      const p = body.querySelector("#set-upd-pre").checked;
      await MCEE.api("set_update_settings", s, p);
      MCEE.state.config.check_updates_on_startup = s;
      MCEE.state.config.include_prerelease_updates = p;
      MCEE.showToast("更新設定を保存しました", "info", 1500);
    });
    body.querySelector("#set-upd-startup").onchange = save;
    body.querySelector("#set-upd-pre").onchange = save;
    body.querySelector("#set-check-update").onclick = () => MCEE.safeCall(() => MCEE.settings.checkUpdates(false));
  },

  async checkUpdates(silent) {
    if (!silent) MCEE.showProgress("更新確認", "GitHub Releases を確認中...", null);
    try {
      const info = await MCEE.api("check_for_updates", silent);
      if (!silent) MCEE.closeProgress();
      if (!info.isNewer) {
        if (!silent) await MCEE.showInfo(`最新バージョンです (v${info.currentVersion})。`);
        return;
      }
      const msg = `新しいバージョン ${info.latestTag} が利用可能です。\n現在: v${info.currentVersion}\n\n${info.body || ""}`;
      if (info.hasAsset && info.hasUpdater) {
        const go = await MCEE.askYesNo(`${msg}\n\nupdater で自動更新しますか？`, { force: true, title: "アップデート" });
        if (go) await MCEE.api("launch_updater", info.latestTag);
      } else {
        const go = await MCEE.askYesNo(`${msg}\n\nReleasesページを開きますか？`, { force: true, title: "アップデート" });
        if (go) await MCEE.api("open_url", info.htmlUrl);
      }
    } catch (e) {
      if (!silent) {
        MCEE.closeProgress();
        await MCEE.showError(`更新確認に失敗しました。\n\n${e.message || e}`);
      }
    }
  },

  async renderAdvanced(body) {
    const tr = MCEE.tr;
    const rows = await MCEE.api("get_paths_info");
    body.innerHTML = `
      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE8B7;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("Minecraftデータフォルダ"))}</div>
        </div>
        <div class="settings-section-desc">現在使用している保存場所の確認・コピー・エクスプローラー起動ができます。</div>
        ${rows.map((r, i) => `
          <div class="setting-row ${i === rows.length - 1 ? "last" : ""}">
            <div class="setting-row-info"><div class="setting-row-title">${MCEE.escapeHtml(r.label)}</div></div>
            <div class="setting-row-control">
              <input type="text" class="input input-readonly" readonly style="width:280px;" value="${MCEE.escapeHtml(r.path)}" />
              ${r.isPath ? `<button type="button" class="btn copy-path-btn" data-path="${MCEE.escapeHtml(r.path)}">コピー</button>` : ""}
              ${r.isPath ? `<button type="button" class="btn open-path-btn" data-path="${MCEE.escapeHtml(r.path)}">開く</button>` : ""}
            </div>
          </div>
        `).join("")}
      </div>

      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE74E;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("バックアップと復元"))}</div>
        </div>
        <div class="settings-section-desc">パックとワールドをまとめて保護・復元します。</div>
        <div class="setting-row last">
          <div class="setting-row-info">
            <div class="setting-row-title">バックアップ</div>
            <div class="setting-row-desc">復元すると、現在の対象フォルダはバックアップ内容で置き換えられます。</div>
          </div>
          <div class="setting-row-control">
            <button type="button" class="btn btn-accent" id="set-backup-create">バックアップ作成</button>
            <button type="button" class="btn" id="set-backup-restore">バックアップ復元</button>
          </div>
        </div>
      </div>

      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE71B;</span>
          <div class="settings-section-title">ファイル関連付け</div>
        </div>
        <div class="settings-section-desc">.mcpack / .mcaddon / .mcworld をダブルクリックしてこのアプリで直接開けるようにします。</div>
        <div class="setting-row last">
          <div class="setting-row-info">
            <div class="setting-row-title">関連付けを登録</div>
            <div class="setting-row-desc">現在のユーザーにのみ保存され、管理者権限は不要です。</div>
          </div>
          <button type="button" class="btn" id="set-assoc-register">登録する</button>
        </div>
      </div>

      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE946;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("アプリデータ"))}</div>
        </div>
        <div class="setting-row last">
          <div class="setting-row-info"><div class="setting-row-title">フォルダを開く</div></div>
          <div class="setting-row-control">
            <button type="button" class="btn" id="set-open-config">config.json の保存場所</button>
            <button type="button" class="btn" id="set-open-dl">ダウンロード保存先</button>
          </div>
        </div>
      </div>

      <div class="surface settings-section">
        <div class="settings-section-head">
          <span class="settings-section-icon">&#xE946;</span>
          <div class="settings-section-title">${MCEE.escapeHtml(tr("アプリ情報"))}</div>
        </div>
        <div class="status-box">${MCEE.escapeHtml(MCEE.state.appName)}  v${MCEE.escapeHtml(MCEE.state.appVersion)}\nMinecraft Education Edition 専用のランチャー & パック管理ツールです。</div>
      </div>
    `;

    body.querySelectorAll(".copy-path-btn").forEach((b) => {
      b.onclick = () => MCEE.safeCall(async () => {
        await navigator.clipboard.writeText(b.dataset.path);
        MCEE.showToast("パスをコピーしました", "info", 1400);
      });
    });
    body.querySelectorAll(".open-path-btn").forEach((b) => {
      b.onclick = () => MCEE.safeCall(() => MCEE.api("open_folder", b.dataset.path));
    });
    body.querySelector("#set-backup-create").onclick = () => MCEE.safeCall(async () => {
      const res = await MCEE.api("create_backup");
      if (res) await MCEE.showInfo(`バックアップを作成しました。\n${res.dest}`);
    });
    body.querySelector("#set-backup-restore").onclick = () => MCEE.safeCall(async () => {
      const ok = await MCEE.askYesNo("バックアップを復元すると現在のデータが置き換えられます。\n続行しますか？", { force: true });
      if (!ok) return;
      const res = await MCEE.api("restore_backup");
      if (res) await MCEE.showInfo("バックアップを復元しました。");
    });
    body.querySelector("#set-assoc-register").onclick = () => MCEE.safeCall(async () => {
      await MCEE.api("respond_file_association_prompt", true, false);
      MCEE.showToast("ファイル関連付けを登録しました");
    });
    body.querySelector("#set-open-config").onclick = () => MCEE.safeCall(() => MCEE.api("open_config_folder"));
    body.querySelector("#set-open-dl").onclick = () => MCEE.safeCall(() => MCEE.api("open_downloads_folder"));
  },
};
