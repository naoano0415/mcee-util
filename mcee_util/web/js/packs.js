/* Skin, Resource Pack, Behavior Pack, and Global Resource Manager UI */
window.MCEE = window.MCEE || {};

MCEE.skins = {
  items: [],
  total: 0,
  selected: new Set(),
  lastClickedIndex: -1,
  sortKey: "name",
  sortDir: "asc",
  query: "",

  build(container) {
    const tr = MCEE.tr;
    container.innerHTML = `
      <div class="list-tab">
        <div class="surface toolbar">
          <div class="toolbar-title">
            <div class="page-heading">${MCEE.escapeHtml(tr("カスタムスキン"))}</div>
            <div class="page-sub">${MCEE.escapeHtml(tr("PNGを複数追加し、Ctrl / Shift で選んだスキンに同じマントを設定できます。"))}</div>
          </div>
          <div class="toolbar-actions">
            <button type="button" class="btn btn-accent" id="skin-add-btn">${MCEE.escapeHtml(tr("＋ スキン追加"))}</button>
            <button type="button" class="btn" id="skin-edit-btn" disabled>${MCEE.escapeHtml(tr("名前・腕幅"))}</button>
            <button type="button" class="btn btn-danger gap-before" id="skin-del-btn" disabled>${MCEE.escapeHtml(tr("削除"))}</button>
            <button type="button" class="btn" id="skin-refresh-btn">${MCEE.escapeHtml(tr("更新"))}</button>
            <button type="button" class="btn" id="skin-open-btn">${MCEE.escapeHtml(tr("開く"))}</button>
            <button type="button" class="btn" id="skin-export-btn">${MCEE.escapeHtml(tr("エクスポート"))}</button>
          </div>
        </div>

        <div class="surface search-bar">
          <label>${MCEE.escapeHtml(tr("検索"))}</label>
          <input type="text" class="input" id="skin-search-input" />
          <button type="button" class="btn" id="skin-search-clear">${MCEE.escapeHtml(tr("クリア"))}</button>
          <span class="count-label" id="skin-count">0 / 0 件</span>
        </div>

        <div class="surface bulk-bar">
          <span class="bulk-text" id="skin-selection-label">${MCEE.escapeHtml(tr("スキンを選択してください（Ctrl / Shift で複数選択）"))}</span>
          <button type="button" class="btn btn-accent" id="skin-cape-btn" disabled>${MCEE.escapeHtml(tr("選択したスキンにマントを設定"))}</button>
          <button type="button" class="btn" id="skin-clear-cape-btn" disabled>${MCEE.escapeHtml(tr("マントを解除"))}</button>
          <button type="button" class="btn" id="skin-clear-sel-btn">${MCEE.escapeHtml(tr("選択解除"))}</button>
        </div>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th class="no-sort center" style="width:60px;"></th>
                <th data-sort="name">${MCEE.escapeHtml(tr("スキン名"))}</th>
                <th data-sort="model" class="center" style="width:100px;">${MCEE.escapeHtml(tr("腕幅"))}</th>
                <th data-sort="texture">${MCEE.escapeHtml(tr("テクスチャファイル"))}</th>
                <th data-sort="cape">${MCEE.escapeHtml(tr("マント"))}</th>
              </tr>
            </thead>
            <tbody id="skin-tbody"></tbody>
          </table>
        </div>
      </div>
    `;

    const searchInput = container.querySelector("#skin-search-input");
    searchInput.addEventListener("input", () => {
      MCEE.skins.query = searchInput.value;
      MCEE.skins.refresh();
    });
    container.querySelector("#skin-search-clear").onclick = () => {
      searchInput.value = "";
      MCEE.skins.query = "";
      MCEE.skins.refresh();
    };
    container.querySelector("#skin-add-btn").onclick = () => MCEE.safeCall(MCEE.skins.add);
    container.querySelector("#skin-edit-btn").onclick = () => MCEE.safeCall(MCEE.skins.editSelected);
    container.querySelector("#skin-del-btn").onclick = () => MCEE.safeCall(MCEE.skins.removeSelected);
    container.querySelector("#skin-refresh-btn").onclick = () => MCEE.safeCall(MCEE.skins.refresh);
    container.querySelector("#skin-open-btn").onclick = () => MCEE.safeCall(() => MCEE.api("open_skin_folder"));
    container.querySelector("#skin-export-btn").onclick = () => MCEE.safeCall(MCEE.skins.exportPack);
    container.querySelector("#skin-cape-btn").onclick = () => MCEE.safeCall(MCEE.skins.setCapeBulk);
    container.querySelector("#skin-clear-cape-btn").onclick = () => MCEE.safeCall(MCEE.skins.clearCapeBulk);
    container.querySelector("#skin-clear-sel-btn").onclick = () => {
      MCEE.skins.selected.clear();
      MCEE.skins.render();
    };

    container.querySelectorAll("thead th[data-sort]").forEach((th) => {
      th.onclick = () => {
        const key = th.dataset.sort;
        MCEE.skins.sortDir = (MCEE.skins.sortKey === key && MCEE.skins.sortDir === "asc") ? "desc" : "asc";
        MCEE.skins.sortKey = key;
        MCEE.skins.render();
      };
    });
  },

  async refresh() {
    const res = await MCEE.api("list_skins", MCEE.skins.query);
    MCEE.skins.items = res.items || [];
    MCEE.skins.total = res.total || 0;
    const valid = new Set(MCEE.skins.items.map((it) => it.texture));
    for (const tex of [...MCEE.skins.selected]) {
      if (!valid.has(tex)) MCEE.skins.selected.delete(tex);
    }
    MCEE.skins.render();
  },

  render() {
    const tbody = document.getElementById("skin-tbody");
    const countEl = document.getElementById("skin-count");
    if (!tbody) return;
    countEl.textContent = `${MCEE.skins.items.length} / ${MCEE.skins.total} 件`;

    const sorted = MCEE.sortItems(MCEE.skins.items, MCEE.skins.sortKey, MCEE.skins.sortDir);
    tbody.innerHTML = "";
    if (!sorted.length) {
      const msg = MCEE.skins.query ? "検索条件に一致するスキンはありません" : "まだスキンがありません。［＋ スキン追加］から登録できます";
      tbody.innerHTML = `<tr class="empty-row"><td colspan="5" class="center">${MCEE.escapeHtml(MCEE.tr(msg))}</td></tr>`;
      MCEE.skins.updateSelectionUI();
      return;
    }

    sorted.forEach((skin, idx) => {
      const tr = document.createElement("tr");
      if (MCEE.skins.selected.has(skin.texture)) tr.classList.add("selected");
      const thumbHtml = skin.thumb
        ? `<img class="thumb-img" src="${skin.thumb}" alt="" />`
        : `<div class="thumb-placeholder">&#xE77B;</div>`;
      tr.innerHTML = `
        <td class="thumb-cell">${thumbHtml}</td>
        <td>${MCEE.escapeHtml(skin.name)}</td>
        <td class="center">${MCEE.escapeHtml(skin.model)}</td>
        <td>${MCEE.escapeHtml(skin.texture)}</td>
        <td>${MCEE.escapeHtml(skin.cape || "")}</td>
      `;
      tr.onclick = (e) => {
        if (e.shiftKey && MCEE.skins.lastClickedIndex >= 0) {
          const [start, end] = [Math.min(MCEE.skins.lastClickedIndex, idx), Math.max(MCEE.skins.lastClickedIndex, idx)];
          if (!e.ctrlKey && !e.metaKey) MCEE.skins.selected.clear();
          for (let i = start; i <= end; i++) MCEE.skins.selected.add(sorted[i].texture);
        } else if (e.ctrlKey || e.metaKey) {
          if (MCEE.skins.selected.has(skin.texture)) MCEE.skins.selected.delete(skin.texture);
          else MCEE.skins.selected.add(skin.texture);
        } else {
          MCEE.skins.selected.clear();
          MCEE.skins.selected.add(skin.texture);
        }
        MCEE.skins.lastClickedIndex = idx;
        MCEE.skins.render();
      };
      tr.ondblclick = () => MCEE.safeCall(() => MCEE.skins.editSkin(skin));
      tr.oncontextmenu = (e) => {
        if (!MCEE.skins.selected.has(skin.texture)) {
          MCEE.skins.selected.clear();
          MCEE.skins.selected.add(skin.texture);
          MCEE.skins.render();
        }
        MCEE.showContextMenu(e, [
          { label: "名前・腕幅を編集", onClick: () => MCEE.safeCall(() => MCEE.skins.editSkin(skin)) },
          { label: "マントを設定", onClick: () => MCEE.safeCall(MCEE.skins.setCapeBulk) },
          { label: "マントを解除", onClick: () => MCEE.safeCall(MCEE.skins.clearCapeBulk) },
          { label: "PNGファイルを開く", onClick: () => MCEE.safeCall(() => MCEE.api("open_skin_file", skin.texture)) },
          { separator: true },
          { label: "削除", danger: true, onClick: () => MCEE.safeCall(MCEE.skins.removeSelected) },
        ]);
      };
      tbody.appendChild(tr);
    });
    MCEE.skins.updateSelectionUI();
  },

  updateSelectionUI() {
    const n = MCEE.skins.selected.size;
    const lbl = document.getElementById("skin-selection-label");
    if (lbl) lbl.textContent = n ? `${n} 件選択中。Ctrl / Shift で複数選択できます。` : MCEE.tr("スキンを選択してください（Ctrl / Shift で複数選択）");
    const editBtn = document.getElementById("skin-edit-btn");
    const delBtn = document.getElementById("skin-del-btn");
    const capeBtn = document.getElementById("skin-cape-btn");
    const clearCapeBtn = document.getElementById("skin-clear-cape-btn");
    if (editBtn) editBtn.disabled = n !== 1;
    if (delBtn) delBtn.disabled = n === 0;
    if (capeBtn) capeBtn.disabled = n === 0;
    if (clearCapeBtn) clearCapeBtn.disabled = n === 0;
  },

  async add() {
    const res = await MCEE.api("add_skins");
    if (!res) return;
    await MCEE.skins.refresh();
    MCEE.showToast(`${res.count} 件のスキンを追加しました`);
  },

  async editSelected() {
    if (MCEE.skins.selected.size !== 1) return;
    const tex = [...MCEE.skins.selected][0];
    const skin = MCEE.skins.items.find((it) => it.texture === tex);
    if (skin) await MCEE.skins.editSkin(skin);
  },

  async editSkin(skin) {
    const wrap = document.createElement("div");
    let capePath = "";
    let clearCape = false;
    wrap.innerHTML = `
      <div class="form-field">
        <label>${MCEE.escapeHtml(MCEE.tr("スキン表示名"))}</label>
        <input type="text" class="input input-card" id="edit-skin-name" value="${MCEE.escapeHtml(skin.name)}" />
      </div>
      <div class="form-field">
        <label>${MCEE.escapeHtml(MCEE.tr("腕幅モデル"))}</label>
        <div class="radio-group">
          <label><input type="radio" name="skin-geom" value="geometry.humanoid.custom" ${skin.geometry !== "geometry.humanoid.customSlim" ? "checked" : ""} /> Steve / 標準腕</label>
          <label><input type="radio" name="skin-geom" value="geometry.humanoid.customSlim" ${skin.geometry === "geometry.humanoid.customSlim" ? "checked" : ""} /> Alex / 細腕</label>
        </div>
      </div>
      <div class="form-field">
        <label>${MCEE.escapeHtml(MCEE.tr("マント画像（任意）"))}</label>
        <div class="form-row-inline">
          <input type="text" class="input input-readonly" id="edit-skin-cape" readonly value="${MCEE.escapeHtml(skin.cape || "（なし）")}" />
          <button type="button" class="btn" id="edit-cape-pick">選択</button>
          <button type="button" class="btn" id="edit-cape-clear">解除</button>
        </div>
      </div>
    `;
    wrap.querySelector("#edit-cape-pick").onclick = async () => {
      const p = await MCEE.api("pick_cape_file");
      if (p) {
        capePath = p;
        clearCape = false;
        wrap.querySelector("#edit-skin-cape").value = p;
      }
    };
    wrap.querySelector("#edit-cape-clear").onclick = () => {
      capePath = "";
      clearCape = true;
      wrap.querySelector("#edit-skin-cape").value = "（なし）";
    };

    const ok = await MCEE.openModal({
      title: "スキン編集",
      bodyNode: wrap,
      buttons: [
        { label: "キャンセル", value: false },
        {
          label: "保存",
          kind: "accent",
          onClick: (finish) => {
            const name = wrap.querySelector("#edit-skin-name").value.trim();
            if (!name) {
              MCEE.showToast("スキン名を入力してください", "warning");
              return false;
            }
            const geom = wrap.querySelector("input[name='skin-geom']:checked").value;
            finish({ name, geom, capePath, clearCape });
          },
        },
      ],
    });
    if (!ok) return;
    await MCEE.api("edit_skin", skin.texture, ok.name, ok.geom, ok.capePath, ok.clearCape);
    await MCEE.skins.refresh();
    MCEE.showToast("スキン情報を更新しました");
  },

  async setCapeBulk() {
    const textures = [...MCEE.skins.selected];
    if (!textures.length) return;
    const res = await MCEE.api("set_cape_for_skins", textures);
    if (!res) return;
    await MCEE.skins.refresh();
    MCEE.showToast(`${res.count} 件のスキンにマントを設定しました`);
  },

  async clearCapeBulk() {
    const textures = [...MCEE.skins.selected];
    if (!textures.length) return;
    const res = await MCEE.api("clear_cape_for_skins", textures);
    await MCEE.skins.refresh();
    MCEE.showToast(`${res.count} 件のマントを解除しました`);
  },

  async removeSelected() {
    const textures = [...MCEE.skins.selected];
    if (!textures.length) return;
    const yes = await MCEE.askYesNo(`選択した ${textures.length} 件のスキンを削除しますか？`);
    if (!yes) return;
    await MCEE.api("remove_skins", textures);
    MCEE.skins.selected.clear();
    await MCEE.skins.refresh();
    MCEE.showToast(`${textures.length} 件のスキンを削除しました`);
  },

  async exportPack() {
    const res = await MCEE.api("export_skin_pack");
    if (!res) return;
    await MCEE.showInfo(`.mcpack 出力が完了しました。\n保存先: ${res.dest}`);
  },
};

MCEE.packs = {
  state: {
    resource: { items: [], total: 0, selected: null, sortKey: "name", sortDir: "asc", query: "" },
    behavior: { items: [], total: 0, selected: null, sortKey: "name", sortDir: "asc", query: "" },
  },

  build(container, kind) {
    const tr = MCEE.tr;
    const title = kind === "resource" ? "リソースパック" : "ビヘイビアパック";
    const globalBtn = kind === "resource"
      ? `<button type="button" class="btn" id="pack-${kind}-global-btn">${MCEE.escapeHtml(tr("グローバル管理"))}</button>`
      : "";
    container.innerHTML = `
      <div class="list-tab">
        <div class="surface toolbar">
          <div class="toolbar-title">
            <div class="page-heading">${MCEE.escapeHtml(tr(title))}</div>
            <div class="page-sub">${MCEE.escapeHtml(tr(".mcpack / .mcaddon の読み込み・削除・検索・編集"))}</div>
          </div>
          <div class="toolbar-actions">
            <button type="button" class="btn btn-accent" id="pack-${kind}-add-btn">${MCEE.escapeHtml(tr("＋ 追加"))}</button>
            <button type="button" class="btn" id="pack-${kind}-rename-btn" disabled>${MCEE.escapeHtml(tr("名前変更"))}</button>
            <button type="button" class="btn" id="pack-${kind}-export-btn" disabled>${MCEE.escapeHtml(tr("エクスポート"))}</button>
            <button type="button" class="btn btn-danger gap-before" id="pack-${kind}-del-btn" disabled>${MCEE.escapeHtml(tr("削除"))}</button>
            ${globalBtn}
            <button type="button" class="btn" id="pack-${kind}-refresh-btn">${MCEE.escapeHtml(tr("更新"))}</button>
            <button type="button" class="btn" id="pack-${kind}-folder-btn">${MCEE.escapeHtml(tr("フォルダ"))}</button>
          </div>
        </div>

        <div class="surface search-bar">
          <label>${MCEE.escapeHtml(tr("検索"))}</label>
          <input type="text" class="input" id="pack-${kind}-search" />
          <button type="button" class="btn" id="pack-${kind}-clear">${MCEE.escapeHtml(tr("クリア"))}</button>
          <span class="count-label" id="pack-${kind}-count">0 / 0 件</span>
        </div>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th class="no-sort center" style="width:60px;"></th>
                <th data-sort="name">${MCEE.escapeHtml(tr("パック名"))}</th>
                <th data-sort="version" class="center" style="width:110px;">${MCEE.escapeHtml(tr("バージョン"))}</th>
              </tr>
            </thead>
            <tbody id="pack-${kind}-tbody"></tbody>
          </table>
        </div>

        <div class="surface detail-bar" id="pack-${kind}-detail">${MCEE.escapeHtml(tr("パックを選択すると詳細を表示します。"))}</div>
      </div>
    `;

    const search = container.querySelector(`#pack-${kind}-search`);
    search.addEventListener("input", () => {
      MCEE.packs.state[kind].query = search.value;
      MCEE.packs.refresh(kind);
    });
    container.querySelector(`#pack-${kind}-clear`).onclick = () => {
      search.value = "";
      MCEE.packs.state[kind].query = "";
      MCEE.packs.refresh(kind);
    };
    container.querySelector(`#pack-${kind}-add-btn`).onclick = () => MCEE.safeCall(() => MCEE.packs.install(kind));
    container.querySelector(`#pack-${kind}-rename-btn`).onclick = () => MCEE.safeCall(() => MCEE.packs.rename(kind));
    container.querySelector(`#pack-${kind}-export-btn`).onclick = () => MCEE.safeCall(() => MCEE.packs.exportPack(kind));
    container.querySelector(`#pack-${kind}-del-btn`).onclick = () => MCEE.safeCall(() => MCEE.packs.remove(kind));
    container.querySelector(`#pack-${kind}-refresh-btn`).onclick = () => MCEE.safeCall(() => MCEE.packs.refresh(kind));
    container.querySelector(`#pack-${kind}-folder-btn`).onclick = () => MCEE.safeCall(() => MCEE.api("open_pack_folder", kind));
    const gBtn = container.querySelector(`#pack-${kind}-global-btn`);
    if (gBtn) gBtn.onclick = () => MCEE.safeCall(MCEE.packs.openGlobalResourceManager);

    container.querySelectorAll("thead th[data-sort]").forEach((th) => {
      th.onclick = () => {
        const st = MCEE.packs.state[kind];
        const key = th.dataset.sort;
        st.sortDir = (st.sortKey === key && st.sortDir === "asc") ? "desc" : "asc";
        st.sortKey = key;
        MCEE.packs.render(kind);
      };
    });
  },

  async refresh(kind) {
    const st = MCEE.packs.state[kind];
    const res = await MCEE.api("list_packs", kind, st.query);
    st.items = res.items || [];
    st.total = res.total || 0;
    if (st.selected && !st.items.some((p) => p.folder === st.selected)) st.selected = null;
    MCEE.packs.render(kind);
  },

  render(kind) {
    const st = MCEE.packs.state[kind];
    const tbody = document.getElementById(`pack-${kind}-tbody`);
    const countEl = document.getElementById(`pack-${kind}-count`);
    if (!tbody) return;
    countEl.textContent = `${st.items.length} / ${st.total} 件`;

    const sortType = st.sortKey === "version" ? "version" : "text";
    const sorted = MCEE.sortItems(st.items, st.sortKey, st.sortDir, sortType);
    tbody.innerHTML = "";
    if (!sorted.length) {
      const msg = st.query ? "検索条件に一致するパックはありません" : "インストール済みのパックはありません";
      tbody.innerHTML = `<tr class="empty-row"><td colspan="3" class="center">${MCEE.escapeHtml(MCEE.tr(msg))}</td></tr>`;
      MCEE.packs.updateDetails(kind);
      return;
    }

    for (const pack of sorted) {
      const tr = document.createElement("tr");
      if (st.selected === pack.folder) tr.classList.add("selected");
      const iconGlyph = kind === "resource" ? "&#xE8B9;" : "&#xECAA;";
      const thumbHtml = pack.thumb
        ? `<img class="thumb-img" src="${pack.thumb}" alt="" />`
        : `<div class="thumb-placeholder">${iconGlyph}</div>`;
      tr.innerHTML = `
        <td class="thumb-cell">${thumbHtml}</td>
        <td>${MCEE.escapeHtml(pack.name)}</td>
        <td class="center">${MCEE.escapeHtml(pack.version)}</td>
      `;
      tr.onclick = () => {
        st.selected = pack.folder;
        MCEE.packs.render(kind);
      };
      tr.ondblclick = () => MCEE.safeCall(() => MCEE.api("open_selected_pack_folder", kind, pack.folder));
      tr.oncontextmenu = (e) => {
        st.selected = pack.folder;
        MCEE.packs.render(kind);
        MCEE.showContextMenu(e, [
          { label: "名前変更", onClick: () => MCEE.safeCall(() => MCEE.packs.rename(kind)) },
          { label: ".mcpackとして書き出す", onClick: () => MCEE.safeCall(() => MCEE.packs.exportPack(kind)) },
          { label: "フォルダを開く", onClick: () => MCEE.safeCall(() => MCEE.api("open_selected_pack_folder", kind, pack.folder)) },
          { separator: true },
          { label: "削除", danger: true, onClick: () => MCEE.safeCall(() => MCEE.packs.remove(kind)) },
        ]);
      };
      tbody.appendChild(tr);
    }
    MCEE.packs.updateDetails(kind);
  },

  updateDetails(kind) {
    const st = MCEE.packs.state[kind];
    const pack = st.items.find((p) => p.folder === st.selected);
    const has = Boolean(pack);
    const renameBtn = document.getElementById(`pack-${kind}-rename-btn`);
    const exportBtn = document.getElementById(`pack-${kind}-export-btn`);
    const delBtn = document.getElementById(`pack-${kind}-del-btn`);
    if (renameBtn) renameBtn.disabled = !has;
    if (exportBtn) exportBtn.disabled = !has;
    if (delBtn) delBtn.disabled = !has;

    const detail = document.getElementById(`pack-${kind}-detail`);
    if (!detail) return;
    if (!pack) {
      detail.textContent = MCEE.tr("パックを選択すると詳細を表示します。");
      return;
    }
    detail.textContent = `名前: ${pack.name}    バージョン: ${pack.version}    UUID: ${pack.uuid}\n場所: ${pack.folder}` + (pack.description ? `\n説明: ${pack.description}` : "");
  },

  async install(kind) {
    const preview = await MCEE.api("pick_and_preview_packs", kind);
    if (!preview || !preview.files.length) return;
    const lines = ["以下のパックをインストールしますか？", ""];
    for (const f of preview.files) {
      lines.push(`ファイル: ${f.filename}`);
      for (const it of f.items) {
        const k = it.module_type === "resources" ? "リソース" : it.module_type === "data" ? "ビヘイビア" : it.module_type;
        lines.push(`  - [${k}] ${it.name}  v${it.version}`);
      }
    }
    const ok = await MCEE.askYesNo(lines.join("\n"));
    if (!ok) return;
    await MCEE.api("install_packs", kind, preview.files.map((f) => f.path));
  },

  async rename(kind) {
    const st = MCEE.packs.state[kind];
    const pack = st.items.find((p) => p.folder === st.selected);
    if (!pack) return;
    const newName = await MCEE.askText("パック名の変更", "新しい表示名", pack.name);
    if (!newName || !newName.trim()) return;
    await MCEE.api("rename_pack", kind, pack.folder, newName.trim());
    await MCEE.packs.refresh(kind);
    MCEE.showToast("パック名を変更しました");
  },

  async exportPack(kind) {
    const st = MCEE.packs.state[kind];
    const pack = st.items.find((p) => p.folder === st.selected);
    if (!pack) return;
    const res = await MCEE.api("export_pack", kind, pack.folder);
    if (!res) return;
    await MCEE.showInfo(`.mcpack 出力が完了しました。\n保存先: ${res.dest}`);
  },

  async remove(kind) {
    const st = MCEE.packs.state[kind];
    const pack = st.items.find((p) => p.folder === st.selected);
    if (!pack) return;
    const ok = await MCEE.askYesNo(`パック「${pack.name}」を削除します。\nこの操作は取り消せません。よろしいですか？`);
    if (!ok) return;
    await MCEE.api("delete_pack", kind, pack.folder);
    st.selected = null;
    await MCEE.packs.refresh(kind);
    MCEE.showToast(`「${pack.name}」を削除しました`);
  },

  async openGlobalResourceManager() {
    const data = await MCEE.api("get_global_resources");
    let active = [...data.active];
    let inactive = [...data.inactive];
    let selActive = -1;
    let selInactive = -1;

    const wrap = document.createElement("div");
    wrap.style.display = "flex";
    wrap.style.flexDirection = "column";
    wrap.style.gap = "8px";
    wrap.style.height = "100%";
    wrap.innerHTML = `
      <div class="page-sub">${MCEE.escapeHtml(data.path)}</div>
      <div class="dual-pane" style="flex:1;">
        <div class="pane">
          <div class="pane-header">有効 (<span id="gr-active-count">0</span>)</div>
          <div class="pane-list" id="gr-active-list"></div>
        </div>
        <div class="pane-controls">
          <button type="button" class="btn btn-accent" id="gr-add" title="有効に追加">&lt; 追加</button>
          <button type="button" class="btn" id="gr-rem" title="無効に戻す">外す &gt;</button>
          <button type="button" class="btn" id="gr-up">↑ 上へ</button>
          <button type="button" class="btn" id="gr-down">↓ 下へ</button>
        </div>
        <div class="pane">
          <div class="pane-header">利用可能 (<span id="gr-inactive-count">0</span>)</div>
          <div class="pane-list" id="gr-inactive-list"></div>
        </div>
      </div>
    `;

    const renderPanes = () => {
      const aList = wrap.querySelector("#gr-active-list");
      const iList = wrap.querySelector("#gr-inactive-list");
      wrap.querySelector("#gr-active-count").textContent = active.length;
      wrap.querySelector("#gr-inactive-count").textContent = inactive.length;
      aList.innerHTML = "";
      iList.innerHTML = "";

      active.forEach((it, idx) => {
        const div = document.createElement("div");
        div.className = "pane-item" + (selActive === idx ? " selected" : "") + (it.missing ? " missing" : "");
        div.innerHTML = `<span>${MCEE.escapeHtml(it.name)}${it.missing ? " (未検出)" : ""}</span><span style="color:var(--sub-fg);">${MCEE.escapeHtml(it.version)}</span>`;
        div.onclick = () => { selActive = idx; selInactive = -1; renderPanes(); };
        aList.appendChild(div);
      });
      inactive.forEach((it, idx) => {
        const div = document.createElement("div");
        div.className = "pane-item" + (selInactive === idx ? " selected" : "");
        div.innerHTML = `<span>${MCEE.escapeHtml(it.name)}</span><span style="color:var(--sub-fg);">${MCEE.escapeHtml(it.version)}</span>`;
        div.onclick = () => { selInactive = idx; selActive = -1; renderPanes(); };
        iList.appendChild(div);
      });
    };

    wrap.querySelector("#gr-add").onclick = () => {
      if (selInactive < 0) return;
      const [item] = inactive.splice(selInactive, 1);
      active.unshift(item);
      selInactive = -1;
      selActive = 0;
      renderPanes();
    };
    wrap.querySelector("#gr-rem").onclick = () => {
      if (selActive < 0) return;
      const [item] = active.splice(selActive, 1);
      if (!item.missing) inactive.push(item);
      selActive = -1;
      renderPanes();
    };
    wrap.querySelector("#gr-up").onclick = () => {
      if (selActive <= 0) return;
      [active[selActive - 1], active[selActive]] = [active[selActive], active[selActive - 1]];
      selActive--;
      renderPanes();
    };
    wrap.querySelector("#gr-down").onclick = () => {
      if (selActive < 0 || selActive >= active.length - 1) return;
      [active[selActive + 1], active[selActive]] = [active[selActive], active[selActive + 1]];
      selActive++;
      renderPanes();
    };

    renderPanes();
    const save = await MCEE.openModal({
      title: "グローバルリソース管理",
      bodyNode: wrap,
      wide: true,
      buttons: [
        { label: "キャンセル", value: false },
        { label: "保存", kind: "accent", value: true },
      ],
    });
    if (!save) return;
    await MCEE.api("save_global_resources", active.map((it) => it.entry));
    MCEE.showToast("グローバルリソース設定を保存しました");
  },
};
