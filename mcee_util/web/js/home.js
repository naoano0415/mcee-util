/* Home tab - Modern Full-Bleed Hero Launcher with Bento Stats & Recent Worlds Strip */
window.MCEE = window.MCEE || {};

MCEE.home = {
  worlds: [],
  stats: { skins: 0, resourcePacks: 0, behaviorPacks: 0, worlds: 0 },
  index: 0,
  timer: null,
  editionSetting: "auto",

  build(container) {
    const tr = MCEE.tr;
    container.innerHTML = `
      <div class="home-container">
        <div class="home-topbar">
          <div style="min-width:0;">
            <div class="home-brand-line">
              <h1 class="home-title">Minecraft Education</h1>
              <span class="home-status-pill" id="home-status">UWP版</span>
            </div>
            <div class="home-path" id="home-path"></div>
          </div>
          <div class="home-topbar-actions">
            <button type="button" class="btn btn-accent" id="home-play-mods-btn">&#9654; ${MCEE.escapeHtml(tr("Mod入り起動"))}</button>
          </div>
        </div>

        <div class="home-hero">
          <img class="home-hero-bg" id="home-artwork-img" alt="" style="opacity:0;" />
          <div class="home-hero-scrim"></div>
          <div class="home-hero-placeholder" id="home-artwork-placeholder">${MCEE.escapeHtml(tr("最近のワールドはありません"))}</div>

          <div class="home-hero-top">
            <div class="home-glass-pill">&#9733; ${MCEE.escapeHtml(tr("最近プレイ"))}</div>
            <div class="home-hero-nav">
              <button type="button" class="home-hero-arrow" id="home-prev-btn" title="${MCEE.escapeHtml(tr("前へ"))}">&#8249;</button>
              <span class="home-slide-pos" id="home-slide-pos">0 / 0</span>
              <button type="button" class="home-hero-arrow" id="home-next-btn" title="${MCEE.escapeHtml(tr("次へ"))}">&#8250;</button>
            </div>
          </div>

          <div class="home-hero-bottom">
            <div class="home-world-meta">
              <div class="home-world-name" id="home-world-name">—</div>
              <div class="home-world-modified" id="home-world-modified"></div>
            </div>
            <div class="home-hero-actions-bar">
              <div class="home-hero-cta">
                <button type="button" class="btn-play-hero" id="home-play-btn">&#9654;  ${MCEE.escapeHtml(tr("プレイ"))}</button>
                <button type="button" class="btn-glass" id="home-folder-btn">${MCEE.escapeHtml(tr("フォルダ"))}</button>
                <button type="button" class="btn-glass" id="home-bypass-btn">${MCEE.escapeHtml(tr("突破"))}</button>
              </div>
              <div class="home-dots" id="home-dots"></div>
            </div>
          </div>
        </div>

        <div class="home-stats">
          <button type="button" class="stat-card" data-jump="skin">
            <div class="stat-icon">&#xE77B;</div>
            <div class="stat-body">
              <div class="stat-label">${MCEE.escapeHtml(tr("カスタムスキン"))}</div>
              <div class="stat-value" id="stat-skins">—</div>
            </div>
          </button>
          <button type="button" class="stat-card" data-jump="resource">
            <div class="stat-icon">&#xE8B9;</div>
            <div class="stat-body">
              <div class="stat-label">${MCEE.escapeHtml(tr("リソースパック"))}</div>
              <div class="stat-value" id="stat-resource">—</div>
            </div>
          </button>
          <button type="button" class="stat-card" data-jump="world">
            <div class="stat-icon">&#xE7C3;</div>
            <div class="stat-body">
              <div class="stat-label">${MCEE.escapeHtml(tr("ワールド"))}</div>
              <div class="stat-value" id="stat-worlds">—</div>
            </div>
          </button>
        </div>

        <div class="home-strip">
          <div class="home-strip-header">
            <div class="home-strip-title">${MCEE.escapeHtml(tr("最近のワールド"))}</div>
            <button type="button" class="home-strip-link" id="home-all-worlds-btn">${MCEE.escapeHtml(tr("すべて表示"))} &rarr;</button>
          </div>
          <div class="home-world-strip" id="home-world-strip"></div>
        </div>
      </div>
    `;

    const playModsBtn = container.querySelector("#home-play-mods-btn");
    if (playModsBtn) {
      playModsBtn.onclick = () => MCEE.safeCall(async () => {
        playModsBtn.disabled = true;
        try {
          const res = await MCEE.api("launch_minecraft_with_mods", true);
          if (res.errors && res.errors.length) {
            MCEE.showToast(`一部Mod読込失敗: ${res.errors.length}件`, "warning", 3500);
          } else {
            MCEE.showToast(`Mod入りで起動しました (${(res.loaded || []).length} DLL)`, "success");
          }
        } finally {
          setTimeout(() => { playModsBtn.disabled = false; }, 1200);
        }
      });
    }

    container.querySelectorAll(".stat-card[data-jump]").forEach((card) => {
      card.onclick = () => MCEE.showTab(card.dataset.jump);
    });

    container.querySelector("#home-prev-btn").onclick = () => MCEE.home.step(-1);
    container.querySelector("#home-next-btn").onclick = () => MCEE.home.step(1);
    container.querySelector("#home-folder-btn").onclick = () => MCEE.safeCall(async () => {
      const w = MCEE.home.worlds[MCEE.home.index];
      if (w && w.folder) {
        await MCEE.api("open_selected_world_folder", w.folder);
      } else {
        await MCEE.api("open_worlds_folder");
      }
    });
    container.querySelector("#home-bypass-btn").onclick = () => MCEE.safeCall(() => MCEE.api("open_mcee_play"));
    container.querySelector("#home-all-worlds-btn").onclick = () => MCEE.showTab("world");
    container.querySelector("#home-play-btn").onclick = () => MCEE.safeCall(async () => {
      const btn = document.getElementById("home-play-btn");
      btn.disabled = true;
      btn.textContent = MCEE.tr("起動中...");
      try {
        await MCEE.api("launch_minecraft");
        MCEE.showToast("Minecraft Education を起動しています", "info");
      } finally {
        setTimeout(() => {
          btn.disabled = false;
          btn.innerHTML = `&#9654;  ${MCEE.escapeHtml(MCEE.tr("プレイ"))}`;
        }, 1200);
      }
    });
  },

  async refresh() {
    const data = await MCEE.api("get_home_state", true);
    MCEE.state.activeEdition = data.activeEdition;
    MCEE.home.editionSetting = data.editionSetting;
    MCEE.updateSidebarEdition();

    const statusEl = document.getElementById("home-status");
    const pathEl = document.getElementById("home-path");
    if (statusEl) statusEl.textContent = MCEE.tr("UWP版");
    if (pathEl) {
      pathEl.textContent = data.comMojangDir || "";
      pathEl.title = data.comMojangDir || "";
    }

    if (data.stats) {
      MCEE.home.stats = data.stats;
      const s = document.getElementById("stat-skins");
      const r = document.getElementById("stat-resource");
      const w = document.getElementById("stat-worlds");
      if (s) s.textContent = `${data.stats.skins}`;
      if (r) r.textContent = `${data.stats.resourcePacks}`;
      if (w) w.textContent = `${data.stats.worlds}`;
    }

    MCEE.home.worlds = data.recentWorlds || [];
    if (MCEE.home.index >= MCEE.home.worlds.length) MCEE.home.index = 0;
    MCEE.home.renderSlide(false);
    MCEE.home.renderStrip();
    MCEE.home.startTimer();
  },

  step(offset) {
    if (!MCEE.home.worlds.length) return;
    MCEE.home.index = (MCEE.home.index + offset + MCEE.home.worlds.length) % MCEE.home.worlds.length;
    MCEE.home.renderSlide(true);
    MCEE.home.renderStrip();
    MCEE.home.startTimer();
  },

  selectIndex(idx) {
    if (idx < 0 || idx >= MCEE.home.worlds.length) return;
    MCEE.home.index = idx;
    MCEE.home.renderSlide(true);
    MCEE.home.renderStrip();
    MCEE.home.startTimer();
  },

  renderStrip() {
    const strip = document.getElementById("home-world-strip");
    if (!strip) return;
    strip.innerHTML = "";
    MCEE.home.worlds.forEach((w, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "world-mini-card" + (idx === MCEE.home.index ? " active" : "");
      btn.title = w.name || w.folder_name || "";
      btn.innerHTML = (w.icon ? `<img src="${w.icon}" alt="" />` : "") +
        `<span class="world-mini-name">${MCEE.escapeHtml(w.name || w.folder_name || "—")}</span>`;
      btn.onclick = () => MCEE.home.selectIndex(idx);
      strip.appendChild(btn);
    });
  },

  renderSlide(animate) {
    const nameEl = document.getElementById("home-world-name");
    const modEl = document.getElementById("home-world-modified");
    const posEl = document.getElementById("home-slide-pos");
    const imgEl = document.getElementById("home-artwork-img");
    const phEl = document.getElementById("home-artwork-placeholder");
    if (!nameEl) return;

    const worlds = MCEE.home.worlds;
    if (!worlds.length) {
      nameEl.textContent = MCEE.tr("ワールドがありません");
      modEl.textContent = "";
      posEl.textContent = "0 / 0";
      imgEl.style.opacity = "0";
      phEl.style.display = "flex";
      return;
    }

    const w = worlds[MCEE.home.index];
    nameEl.textContent = w.name || w.folder_name || "—";
    modEl.textContent = w.modified ? `${MCEE.tr("更新日時")}: ${w.modified}` : "";
    posEl.textContent = `${MCEE.home.index + 1} / ${worlds.length}`;

    const dotsEl = document.getElementById("home-dots");
    if (dotsEl) {
      dotsEl.innerHTML = "";
      if (worlds.length > 1) {
        worlds.forEach((_, idx) => {
          const dot = document.createElement("button");
          dot.type = "button";
          dot.className = "home-dot" + (idx === MCEE.home.index ? " active" : "");
          dot.title = `${idx + 1}`;
          dot.onclick = () => MCEE.home.selectIndex(idx);
          dotsEl.appendChild(dot);
        });
      }
    }

    if (w.icon) {
      phEl.style.display = "none";
      const applyImg = () => {
        imgEl.classList.remove("ken-burns");
        imgEl.src = w.icon;
        void imgEl.offsetWidth;
        imgEl.style.opacity = "1";
        imgEl.classList.add("ken-burns");
      };
      if (animate) {
        imgEl.style.opacity = "0.2";
        setTimeout(applyImg, 120);
      } else {
        applyImg();
      }
    } else {
      imgEl.style.opacity = "0";
      imgEl.classList.remove("ken-burns");
      phEl.textContent = w.name || MCEE.tr("サムネイルなし");
      phEl.style.display = "flex";
    }
  },

  startTimer() {
    if (MCEE.home.timer) clearInterval(MCEE.home.timer);
    if (MCEE.home.worlds.length <= 1) return;
    MCEE.home.timer = setInterval(() => {
      if (MCEE.state.activeTab === "home") {
        MCEE.home.index = (MCEE.home.index + 1) % MCEE.home.worlds.length;
        MCEE.home.renderSlide(true);
        MCEE.home.renderStrip();
      }
    }, 6000);
  },
};
