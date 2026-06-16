(function () {
  const BROWSE_COOKIE = "maliburoad_studio_browse";
  const SEGMENT_LABELS = { 1: "Prelude", 2: "Noir", 3: "Climax" };
  const ERA_LABELS = { 1: "1960", 2: "1972", 3: "Present Day" };
  const COL_HEADERS = ["Prelude", "Noir", "Climax"];

  let ctx = null;
  let state = defaultState();
  let counts = {};
  let scenes = [];
  let searchTimer = null;
  let renderGen = 0;
  let refreshGen = 0;
  let countsCache = null;
  let resizeTimer = null;

  function defaultState() {
    return {
      act: 1,
      segment: 1,
      query: "",
      filters: { pinned: false, durationShort: false },
    };
  }

  function isDesktop() {
    return window.matchMedia("(min-width: 641px)").matches;
  }

  function actSegmentKey(act, segment) {
    return `A${act}.${segment}`;
  }

  function saveBrowseState() {
    const payload = JSON.stringify(state);
    try {
      localStorage.setItem(BROWSE_COOKIE, payload);
    } catch {
      /* ignore */
    }
    document.cookie = `${BROWSE_COOKIE}=${encodeURIComponent(payload)}; max-age=31536000; path=/; samesite=lax`;
  }

  function loadBrowseState() {
    try {
      const raw = localStorage.getItem(BROWSE_COOKIE);
      if (raw) return { ...defaultState(), ...JSON.parse(raw) };
    } catch {
      /* ignore */
    }
    const match = document.cookie.match(new RegExp(`${BROWSE_COOKIE}=([^;]+)`));
    if (match) {
      try {
        return { ...defaultState(), ...JSON.parse(decodeURIComponent(match[1])) };
      } catch {
        /* ignore */
      }
    }
    return defaultState();
  }

  function matchesQuery(scene, q) {
    if (!q) return true;
    const hay = [
      scene.title,
      scene.metadata?.suggested_title,
      scene.metadata?.decode_blurb,
      scene.browse?.act_segment,
      scene.browse?.era_label,
      scene.browse?.segment_label,
      ...(scene.metadata?.characters || []),
      ...(scene.metadata?.locations || []),
      ...(scene.metadata?.mood_tags || []),
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    return hay.includes(q.toLowerCase());
  }

  function passesFilters(scene) {
    if (state.filters.pinned && !(scene.ops && scene.ops.pinned_as_preset_scene)) return false;
    if (state.filters.durationShort && !(scene.duration_sec < 15)) return false;
    return true;
  }

  function scenesForCell(act, segment) {
    const key = actSegmentKey(act, segment);
    return scenes.filter((s) => !s.virtual && (s.browse?.act_segment || "") === key);
  }

  function ensureReachableCell() {
    if (state.query.trim() || state.filters.pinned || state.filters.durationShort) return;
    if (scenesForCell(state.act, state.segment).length) return;
    for (let act = 1; act <= 3; act += 1) {
      for (let segment = 1; segment <= 3; segment += 1) {
        if (scenesForCell(act, segment).length) {
          state.act = act;
          state.segment = segment;
          saveBrowseState();
          return;
        }
      }
    }
  }

  function filteredScenes() {
    const q = state.query.trim();
    let list = scenes.filter((s) => !s.virtual);
    if (q) {
      list = list.filter((s) => matchesQuery(s, q));
    } else {
      const key = actSegmentKey(state.act, state.segment);
      list = list.filter((s) => (s.browse?.act_segment || "") === key);
    }
    list = list.filter(passesFilters);
    const film = scenes.find((s) => s.virtual && s.source_type === "film");
    if (film && ctx?.decoderUnlocked?.()) {
      return [film, ...list];
    }
    return list;
  }

  async function fetchCounts() {
    if (countsCache) {
      counts = countsCache;
      return;
    }
    if (!ctx.apiBase) return;
    try {
      const res = await fetch(`${ctx.apiBase}/fan/browse/summary`, ctx.fetchOpts());
      if (!res.ok) return;
      const data = await res.json();
      counts = data.counts || {};
      countsCache = counts;
    } catch {
      counts = {};
    }
  }

  function buildMatrix() {
    const matrix = ctx.els.matrix;
    if (!matrix) return;
    matrix.innerHTML = "";
    const corner = document.createElement("div");
    corner.className = "movie-browse-matrix__corner";
    corner.setAttribute("aria-hidden", "true");
    matrix.appendChild(corner);
    COL_HEADERS.forEach((label) => {
      const head = document.createElement("div");
      head.className = "movie-browse-matrix__colhead";
      head.textContent = label;
      matrix.appendChild(head);
    });
    for (let act = 1; act <= 3; act += 1) {
      const rowHead = document.createElement("div");
      rowHead.className = "movie-browse-matrix__rowhead";
      rowHead.textContent = ERA_LABELS[act];
      matrix.appendChild(rowHead);
      for (let segment = 1; segment <= 3; segment += 1) {
        const key = actSegmentKey(act, segment);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "movie-browse-matrix__cell";
        btn.dataset.act = String(act);
        btn.dataset.segment = String(segment);
        btn.setAttribute("aria-label", `${ERA_LABELS[act]} ${SEGMENT_LABELS[segment]} ${key}`);
        btn.textContent = key;
        const badge = counts[key];
        if (badge) {
          const span = document.createElement("span");
          span.className = "movie-browse-matrix__badge";
          span.textContent = String(badge);
          btn.appendChild(span);
        }
        if (state.act === act && state.segment === segment && !state.query) {
          btn.classList.add("active");
        }
        btn.addEventListener("click", () => setCell(act, segment));
        matrix.appendChild(btn);
      }
    }
  }

  function syncMobileNav() {
    ctx.els.actTabs?.forEach((tab) => {
      const active = Number(tab.dataset.act) === state.act;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    ctx.els.segChips?.forEach((chip) => {
      const active = Number(chip.dataset.segment) === state.segment;
      chip.classList.toggle("active", active);
    });
    if (ctx.els.mobile) {
      ctx.els.mobile.hidden = isDesktop();
    }
  }

  function updateContext(count, total) {
    const key = actSegmentKey(state.act, state.segment);
    const era = ERA_LABELS[state.act];
    const seg = SEGMENT_LABELS[state.segment];
    if (ctx.els.label) {
      ctx.els.label.textContent = state.query
        ? `Search · ${state.query}`
        : `${era} · ${seg} · ${key}`;
    }
    if (ctx.els.count) {
      ctx.els.count.textContent = state.query
        ? `Showing ${count} matches`
        : `Showing ${count} of ${total}`;
    }
  }

  function selectFirstInGallery(gallery, list) {
    const firstAsset = list[0];
    const firstCard = gallery.querySelector(".asset-card");
    if (!firstAsset || !firstCard) return;
    if (firstCard.classList.contains("active")) return;
    ctx.onSelectAsset(firstAsset, firstCard);
  }

  function applyThumb(img, url) {
    if (!img || !url) return;
    img.addEventListener(
      "error",
      () => {
        img.removeAttribute("src");
        img.classList.add("asset-thumb--placeholder");
        img.closest(".asset-card")?.classList.add("asset-card--text");
      },
      { once: true }
    );
    img.src = url;
    img.classList.remove("asset-thumb--placeholder");
    img.closest(".asset-card")?.classList.remove("asset-card--text");
  }

  async function hydrateThumbs(cardRows, gen) {
    const list = cardRows.map((row) => row.asset);
    const thumbUrls = ctx.thumbUrlsForAssets
      ? await ctx.thumbUrlsForAssets(list)
      : await Promise.all(
          list.map((asset) => (asset.virtual ? Promise.resolve(null) : ctx.thumbUrl(asset.id)))
        );
    if (gen !== renderGen) return;
    cardRows.forEach((row, index) => {
      if (row.asset.virtual) return;
      applyThumb(row.img, thumbUrls[index]);
    });
  }

  async function renderSceneGrid() {
    if (!ctx) return;
    const gen = ++renderGen;
    const list = filteredScenes();
    const gallery = ctx.els.assetGallery;
    if (!gallery) return;
    const total = scenes.filter((s) => !s.virtual).length;

    if (!list.length) {
      if (gen !== renderGen) return;
      const msg = state.query
        ? `No scenes match "${state.query}".`
        : state.filters.pinned || state.filters.durationShort
          ? "No matches — clear filters."
          : "No scenes in this cell — try an adjacent segment or search.";
      gallery.replaceChildren();
      const empty = document.createElement("p");
      empty.className = "gallery-empty";
      empty.textContent = msg;
      gallery.appendChild(empty);
      updateContext(0, total);
      return;
    }

    gallery.innerHTML = "";
    updateContext(list.length, total);
    const cardRows = [];
    list.forEach((asset) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "asset-card";
      btn.dataset.assetId = asset.id;
      btn.setAttribute("aria-label", ctx.assetLabel(asset));

      const img = document.createElement("img");
      img.alt = "";
      img.loading = "eager";
      img.decoding = "async";
      img.className = "asset-thumb";
      if (asset.virtual) {
        btn.classList.add("asset-card--film", "asset-card--text");
        img.classList.add("asset-thumb--placeholder");
      } else {
        img.classList.add("asset-thumb--placeholder");
        btn.classList.add("asset-card--text");
      }

      const caption = document.createElement("span");
      caption.className = "asset-caption";
      let label = ctx.assetLabel(asset);
      if (asset.browse && state.query) {
        label += ` · ${asset.browse.act_segment}`;
      }
      caption.textContent = label;
      if (asset.duration_sec) {
        caption.textContent += ` · ${Math.round(asset.duration_sec)}s`;
      }
      if (asset.is_spoiler) {
        const badge = document.createElement("span");
        badge.className = "spoiler-badge";
        badge.textContent = "Spoiler";
        caption.appendChild(badge);
      }

      btn.appendChild(img);
      btn.appendChild(caption);
      btn.addEventListener("click", () => ctx.onSelectAsset(asset, btn));
      gallery.appendChild(btn);
      cardRows.push({ btn, img, asset });
    });

    selectFirstInGallery(gallery, list);
    await hydrateThumbs(cardRows, gen);
  }

  function setCell(act, segment, { skipSave } = {}) {
    if (!ctx) return;
    state.act = act;
    state.segment = segment;
    if (!skipSave) saveBrowseState();
    buildMatrix();
    syncMobileNav();
    ctx.els.filterChips?.forEach((chip) => {
      const key = chip.dataset.filter;
      const on =
        (key === "pinned" && state.filters.pinned) ||
        (key === "duration-short" && state.filters.durationShort);
      chip.classList.toggle("active", on);
    });
    renderSceneGrid();
  }

  function bindEvents() {
    ctx.els.actTabs?.forEach((tab) => {
      tab.addEventListener("click", () => setCell(Number(tab.dataset.act), state.segment));
    });
    ctx.els.segChips?.forEach((chip) => {
      chip.addEventListener("click", () => setCell(state.act, Number(chip.dataset.segment)));
    });
    ctx.els.search?.addEventListener("input", () => {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        state.query = ctx.els.search.value.trim();
        saveBrowseState();
        renderSceneGrid();
      }, 200);
    });
    ctx.els.filterChips?.forEach((chip) => {
      chip.addEventListener("click", () => {
        const key = chip.dataset.filter;
        if (key === "pinned") state.filters.pinned = !state.filters.pinned;
        if (key === "duration-short") state.filters.durationShort = !state.filters.durationShort;
        const on =
          (key === "pinned" && state.filters.pinned) ||
          (key === "duration-short" && state.filters.durationShort);
        chip.classList.toggle("active", on);
        saveBrowseState();
        renderSceneGrid();
      });
    });
    window.addEventListener("resize", () => {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(syncMobileNav, 150);
    });
  }

  function show(active) {
    if (!ctx) return;
    if (ctx.els.root) ctx.els.root.hidden = !active;
    if (ctx.els.galleryNav) ctx.els.galleryNav.hidden = active;
  }

  async function refresh(sceneList) {
    if (!ctx) return;
    const gen = ++refreshGen;
    const nextScenes = sceneList || [];
    if (nextScenes.length !== scenes.length) countsCache = null;
    scenes = nextScenes;
    ensureReachableCell();
    await fetchCounts();
    if (gen !== refreshGen) return;
    buildMatrix();
    syncMobileNav();
    if (ctx.els.search) ctx.els.search.value = state.query;
    await renderSceneGrid();
  }

  function init(options) {
    ctx = options;
    state = loadBrowseState();
    bindEvents();
    show(false);
  }

  function onResize() {
    syncMobileNav();
  }

  window.MalibuStudioBrowse = { init, refresh, show, setCell, onResize };
})();