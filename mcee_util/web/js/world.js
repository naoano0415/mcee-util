/* World Management UI */
window.MCEE = window.MCEE || {};

MCEE.worlds = {
  items: [],
  total: 0,
  selected: null,
  sortKey: "name",
  sortDir: "asc",
  query: "",

  build(container) {
    const tr = MCEE.tr;
    container.innerHTML = `
      <div class="list-tab">
        <div class="surface toolbar">
          <div class="toolbar-title">
            <div class="page-heading">${MCEE.escapeHtml(tr("ワールド"))}</div>
            <div class="page-sub">${MCEE.escapeHtml(tr("minecraftWorlds のインポート・エクスポート・削除"))}</div>
          </div>
          <div class="toolbar-actions">
            <button type="button" class="btn btn-accent" id="world-import-btn">${MCEE.escapeHtml(tr("＋ 読込"))}</button>
            <button type="button" class="btn" id="world-export-btn" disabled>${MCEE.escapeHtml(tr("エクスポート"))}</button>
            <button type="button" class="btn btn-danger gap-before" id="world-del-btn" disabled>${MCEE.escapeHtml(tr("削除"))}</button>
            <button type="button" class="btn" id="world-refresh-btn">${MCEE.escapeHtml(tr("更新"))}</button>
            <button type="button" class="btn" id="world-folder-btn">${MCEE.escapeHtml(tr("フォルダ"))}</button>
          </div>
        </div>

        <div class="surface search-bar">
          <label>${MCEE.escapeHtml(tr("検索"))}</label>
          <input type="text" class="input" id="world-search" />
          <button type="button" class="btn" id="world-clear">${MCEE.escapeHtml(tr("クリア"))}</button>
          <span class="count-label" id="world-count">0 / 0 件</span>
        </div>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th class="no-sort center" style="width:60px;"></th>
                <th data-sort="name">${MCEE.escapeHtml(tr("ワールド名"))}</th>
                <th data-sort="folderName">${MCEE.escapeHtml(tr("フォルダ"))}</th>
                <th data-sort="modified" class="center" style="width:145px;">${MCEE.escapeHtml(tr("更新日時"))}</th>
                <th data-sort="size" class="center" style="width:100px;">${MCEE.escapeHtml(tr("サイズ"))}</th>
              </tr>
            </thead>
            <tbody id="world-tbody"></tbody>
          </table>
        </div>

        <div class="surface detail-bar" id="world-detail">${MCEE.escapeHtml(tr("ワールドを選択すると詳細を表示します。"))}</div>
      </div>
    `;

    const search = container.querySelector("#world-search");
    search.addEventListener("input", () => {
      MCEE.worlds.query = search.value;
      MCEE.worlds.refresh(false);
    });
    container.querySelector("#world-clear").onclick = () => {
      search.value = "";
      MCEE.worlds.query = "";
      MCEE.worlds.refresh(false);
    };
    container.querySelector("#world-import-btn").onclick = () => MCEE.safeCall(MCEE.worlds.importWorld);
    container.querySelector("#world-export-btn").onclick = () => MCEE.safeCall(MCEE.worlds.exportWorld);
    container.querySelector("#world-del-btn").onclick = () => MCEE.safeCall(MCEE.worlds.removeWorld);
    container.querySelector("#world-refresh-btn").onclick = () => MCEE.safeCall(() => MCEE.worlds.refresh(true));
    container.querySelector("#world-folder-btn").onclick = () => MCEE.safeCall(() => MCEE.api("open_worlds_folder"));

    container.querySelectorAll("thead th[data-sort]").forEach((th) => {
      th.onclick = () => {
        const key = th.dataset.sort;
        MCEE.worlds.sortDir = (MCEE.worlds.sortKey === key && MCEE.worlds.sortDir === "asc") ? "desc" : "asc";
        MCEE.worlds.sortKey = key;
        MCEE.worlds.render();
      };
    });
  },

  async refresh(recalc = false) {
    const res = await MCEE.api("list_worlds", MCEE.worlds.query, recalc);
    MCEE.worlds.items = res.items || [];
    MCEE.worlds.total = res.total || 0;
    if (MCEE.worlds.selected && !MCEE.worlds.items.some((w) => w.folder === MCEE.worlds.selected)) {
      MCEE.worlds.selected = null;
    }
    MCEE.worlds.render();
  },

  applySizeUpdates(updates) {
    if (!updates) return;
    let changed = false;
    for (const w of MCEE.worlds.items) {
      if (updates[w.folder]) {
        w.size = updates[w.folder];
        changed = true;
      }
    }
    if (changed) MCEE.worlds.render();
  },

  render() {
    const tbody = document.getElementById("world-tbody");
    const countEl = document.getElementById("world-count");
    if (!tbody) return;
    countEl.textContent = `${MCEE.worlds.items.length} / ${MCEE.worlds.total} 件`;

    const sortType = MCEE.worlds.sortKey === "size" ? "size" : "text";
    const sorted = MCEE.sortItems(MCEE.worlds.items, MCEE.worlds.sortKey, MCEE.worlds.sortDir, sortType);
    tbody.innerHTML = "";
    if (!sorted.length) {
      const msg = MCEE.worlds.query ? "検索条件に一致するワールドはありません" : "ワールドはありません。［＋ 読込］から追加できます";
      tbody.innerHTML = `<tr class="empty-row"><td colspan="5" class="center">${MCEE.escapeHtml(MCEE.tr(msg))}</td></tr>`;
      MCEE.worlds.updateDetails();
      return;
    }

    for (const w of sorted) {
      const tr = document.createElement("tr");
      if (MCEE.worlds.selected === w.folder) tr.classList.add("selected");
      const thumbHtml = w.thumb
        ? `<img class="thumb-img" src="${w.thumb}" alt="" />`
        : `<div class="thumb-placeholder">&#xE7C3;</div>`;
      tr.innerHTML = `
        <td class="thumb-cell">${thumbHtml}</td>
        <td>${MCEE.escapeHtml(w.name)}</td>
        <td>${MCEE.escapeHtml(w.folderName)}</td>
        <td class="center">${MCEE.escapeHtml(w.modified)}</td>
        <td class="center">${MCEE.escapeHtml(w.size)}</td>
      `;
      tr.onclick = () => {
        MCEE.worlds.selected = w.folder;
        MCEE.worlds.render();
      };
      tr.ondblclick = () => MCEE.safeCall(() => MCEE.api("open_selected_world_folder", w.folder));
      tr.oncontextmenu = (e) => {
        MCEE.worlds.selected = w.folder;
        MCEE.worlds.render();
        MCEE.showContextMenu(e, [
          { label: ".mcworldとして書き出す", onClick: () => MCEE.safeCall(MCEE.worlds.exportWorld) },
          { label: "フォルダを開く", onClick: () => MCEE.safeCall(() => MCEE.api("open_selected_world_folder", w.folder)) },
          { separator: true },
          { label: "削除", danger: true, onClick: () => MCEE.safeCall(MCEE.worlds.removeWorld) },
        ]);
      };
      tbody.appendChild(tr);
    }
    MCEE.worlds.updateDetails();
  },

  updateDetails() {
    const w = MCEE.worlds.items.find((it) => it.folder === MCEE.worlds.selected);
    const has = Boolean(w);
    const expBtn = document.getElementById("world-export-btn");
    const delBtn = document.getElementById("world-del-btn");
    if (expBtn) expBtn.disabled = !has;
    if (delBtn) delBtn.disabled = !has;

    const detail = document.getElementById("world-detail");
    if (!detail) return;
    if (!w) {
      detail.textContent = MCEE.tr("ワールドを選択すると詳細を表示します。");
      return;
    }
    detail.textContent = `名前: ${w.name}    フォルダ: ${w.folderName}\n場所: ${w.folder}`;
  },

  async importWorld() {
    const path = await MCEE.api("pick_world_file");
    if (!path) return;
    const name = path.split(/[\\/]/).pop();
    const ok = await MCEE.askYesNo(`ワールドをインポートしますか？\n${name}`);
    if (!ok) return;
    await MCEE.api("import_world", path);
  },

  async exportWorld() {
    const w = MCEE.worlds.items.find((it) => it.folder === MCEE.worlds.selected);
    if (!w) return;
    const res = await MCEE.api("export_world", w.folder);
    if (!res) return;
    await MCEE.showInfo(`ワールドをエクスポートしました。\n${res.dest}`);
  },

  async removeWorld() {
    const w = MCEE.worlds.items.find((it) => it.folder === MCEE.worlds.selected);
    if (!w) return;
    const ok = await MCEE.askYesNo(`ワールド「${w.name}」を削除します。\nこの操作は取り消せません。よろしいですか？`);
    if (!ok) return;
    await MCEE.api("delete_world", w.folder);
    MCEE.worlds.selected = null;
    await MCEE.worlds.refresh(true);
    if (MCEE.state.initializedTabs.has("home")) MCEE.home.refresh();
    MCEE.showToast(`ワールド「${w.name}」を削除しました`);
  },
};
