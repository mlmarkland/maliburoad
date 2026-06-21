(function () {
  const BROWSE_COOKIE = "maliburoad_studio_browse";
  const SEGMENT_LABELS = { 1: "Prelude", 2: "Noir", 3: "Climax" };
  const ERA_LABELS = { 1: "1960", 2: "1972", 3: "Present Day" };
  const COL_HEADERS = ["Prelude", "Noir", "Climax"];
  const SEGMENT_MOOD_STUBS = {
    1: ["meditative", "establishing", "dreamy"],
    2: ["noir", "tense", "mysterious"],
    3: ["psychedelic", "violent", "climax"],
  };
  const ERA_LOCATION_STUBS = {
    1: ["Malibu", "Pacific Coast Highway", "1960s coastline"],
    2: ["The Albatross Hotel", "Lost Hills", "1972 noir streets"],
    3: ["The Lasko House", "Present-day Malibu", "Desert highway"],
  };
  const CHARACTER_STUBS = ["Alex", "Morgan", "The Director"];

  let ctx = null;
  let state = defaultState();
  let counts = {};
  let scenes = [];
  let facets = { moods: [], locations: [], characters: [], facets_mode: "stub" };
  let searchTimer = null;
  let renderGen = 0;
  let refreshGen = 0;
  let countsCache = null;
  let facetsCache = null;
  let resizeTimer = null;
  let renderSceneGridQueue = Promise.resolve();
  const THUMB_BATCH_SIZE = 24;
  const filterSheet = {
    btn: null,
    sheet: null,
    backdrop: null,
    close: null,
    anchor: null,
    open: false,
  };

  function defaultState() {
    return {
      act: 1,
      segment: 1,
      query: "",
      filters: {
        pinned: false,
        durationShort: false,
        mood: null,
        location: null,
        character: null,
      },
    };
  }

  function facetsMode() {
    return facets.facets_mode || "stub";
  }

  function effectiveMoods(scene) {
    const meta = scene.metadata || {};
    const live = (meta.mood_tags || []).filter(Boolean);
    const mode = facetsMode();
    if (live.length && (mode === "live" || meta.enrichment_source === "ops_manual")) return live;
    if (live.length && scene.ops && scene.ops.hero_scene) return live;
    const segment = Number((scene.browse || {}).segment || 1);
    return SEGMENT_MOOD_STUBS[segment] || SEGMENT_MOOD_STUBS[2];
  }

  function effectiveLocations(scene) {
    const meta = scene.metadata || {};
    const live = (meta.locations || []).filter(Boolean);
    const mode = facetsMode();
    if (live.length && (mode === "live" || meta.enrichment_source === "ops_manual")) return live;
    if (live.length && scene.ops && scene.ops.hero_scene) return live;
    const act = Number((scene.browse || {}).act || 1);
    return ERA_LOCATION_STUBS[act] || ERA_LOCATION_STUBS[1];
  }

  function effectiveCharacters(scene) {
    const meta = scene.metadata || {};
    const live = (meta.characters || []).filter(Boolean);
    if (live.length) return live;
    if (facetsMode() === "stub") {
      const idx =
        [...(scene.id || "")].reduce((sum, ch) => sum + ch.charCodeAt(0), 0) %
        CHARACTER_STUBS.length;
      return [CHARACTER_STUBS[idx]];
    }
    return [];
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
    if (state.filters.mood) {
      const moods = effectiveMoods(scene).map((m) => m.toLowerCase());
      if (!moods.includes(state.filters.mood.toLowerCase())) return false;
    }
    if (state.filters.location) {
      const locs = effectiveLocations(scene).map((l) => l.toLowerCase());
      if (!locs.includes(state.filters.location.toLowerCase())) return false;
    }
    if (state.filters.character) {
      const chars = effectiveCharacters(scene).map((c) => c.toLowerCase());
      if (!chars.includes(state.filters.character.toLowerCase())) return false;
    }
    return true;
  }

  function hasFacetFilters() {
    return !!(state.filters.mood || state.filters.location || state.filters.character);
  }

  function scenesForCell(act, segment) {
    const key = actSegmentKey(act, segment);
    return scenes.filter((s) => !s.virtual && (s.browse?.act_segment || "") === key);
  }

  function ensureReachableCell() {
    if (state.query.trim() || state.filters.pinned || state.filters.durationShort || hasFacetFilters()) {
      return;
    }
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
    const globalBrowse = !!q || hasFacetFilters();
    let list = scenes.filter((s) => !s.virtual);
    if (globalBrowse) {
      if (q) list = list.filter((s) => matchesQuery(s, q));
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

  async function fetchFacets() {
    if (facetsCache) {
      facets = facetsCache;
      return;
    }
    if (!ctx.apiBase) return;
    try {
      const res = await fetch(`${ctx.apiBase}/fan/browse/facets`, ctx.fetchOpts());
      if (!res.ok) return;
      facets = await res.json();
      facetsCache = facets;
    } catch {
      facets = { moods: [], locations: [], characters: [], facets_mode: "stub" };
    }
  }

  function facetValueFromId(id) {
    if (!id) return null;
    const parts = String(id).split(":");
    return parts.length > 1 ? parts.slice(1).join(":") : id;
  }

  function renderFacetChipRow(container, items, activeValue, facetKey) {
    if (!container) return;
    container.innerHTML = "";
    (items || []).slice(0, 8).forEach((item) => {
      const value = facetValueFromId(item.id) || item.label;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "movie-browse-chip movie-browse-chip--facet";
      if (facetsMode() === "stub") btn.classList.add("movie-browse-chip--stub");
      btn.dataset.facet = facetKey;
      btn.dataset.value = value;
      btn.textContent = `${item.label} (${item.count})`;
      if (activeValue && activeValue.toLowerCase() === String(value).toLowerCase()) {
        btn.classList.add("active");
      }
      btn.addEventListener("click", () => toggleFacetFilter(facetKey, value));
      container.appendChild(btn);
    });
  }

  function toggleFacetFilter(facetKey, value) {
    const current = state.filters[facetKey];
    state.filters[facetKey] =
      current && current.toLowerCase() === String(value).toLowerCase() ? null : value;
    saveBrowseState();
    renderFacetUI();
    void renderSceneGrid();
  }

  function renderFacetUI() {
    const root = document.getElementById("movie-browse-facets");
    const note = document.getElementById("movie-browse-facet-note");
    const moodRow = document.getElementById("movie-browse-mood-row");
    const locationRow = document.getElementById("movie-browse-location-row");
    const characterRow = document.getElementById("movie-browse-character-row");
    const hasRows =
      (facets.moods || []).length ||
      (facets.locations || []).length ||
      (facets.characters || []).length;
    if (root) root.hidden = !hasRows;
    if (note) {
      if (facets.stub_note && facetsMode() === "stub") {
        note.hidden = false;
        note.textContent = facets.stub_note;
      } else {
        note.hidden = true;
        note.textContent = "";
      }
    }
    if (moodRow) moodRow.hidden = !(facets.moods || []).length;
    if (locationRow) locationRow.hidden = !(facets.locations || []).length;
    if (characterRow) characterRow.hidden = !(facets.characters || []).length;
    renderFacetChipRow(
      document.getElementById("movie-browse-mood-chips"),
      facets.moods,
      state.filters.mood,
      "mood"
    );
    renderFacetChipRow(
      document.getElementById("movie-browse-location-chips"),
      facets.locations,
      state.filters.location,
      "location"
    );
    renderFacetChipRow(
      document.getElementById("movie-browse-character-chips"),
      facets.characters,
      state.filters.character,
      "character"
    );
  }

  // Act × segment navigation (3×3 product grid). Cell counts come from API browse
  // summary; act boundaries derive from film.mezzanine.duration_sec — not from HLS
  // ladder layout, so new mezzanine encodes do not require matrix markup changes.
  function filterNodes() {
    return [
      document.getElementById("movie-browse-chips"),
      document.getElementById("movie-browse-facet-note"),
      document.getElementById("movie-browse-facets"),
    ].filter(Boolean);
  }

  function restoreFilterNodes() {
    const anchor = filterSheet.anchor;
    if (!anchor) return;
    let insertAfter = anchor;
    filterNodes().forEach((node) => {
      insertAfter.insertAdjacentElement("afterend", node);
      insertAfter = node;
    });
  }

  function mountFiltersInSheet() {
    if (!filterSheet.sheet) return;
    filterNodes().forEach((node) => filterSheet.sheet.appendChild(node));
  }

  function openFilterSheet() {
    if (isDesktop() || filterSheet.open) return;
    filterSheet.open = true;
    mountFiltersInSheet();
    if (filterSheet.backdrop) filterSheet.backdrop.hidden = false;
    if (filterSheet.sheet) {
      filterSheet.sheet.hidden = false;
      requestAnimationFrame(() => filterSheet.sheet.classList.add("open"));
    }
    document.body.classList.add("movie-browse-filter-open");
  }

  function closeFilterSheet() {
    if (!filterSheet.open) return;
    filterSheet.open = false;
    filterSheet.sheet?.classList.remove("open");
    restoreFilterNodes();
    if (filterSheet.sheet) filterSheet.sheet.hidden = true;
    if (filterSheet.backdrop) filterSheet.backdrop.hidden = true;
    document.body.classList.remove("movie-browse-filter-open");
  }

  function renderMobileChapterList() {
    if (isDesktop() || !ctx) return;
    const host = document.getElementById("movie-browse-chapters");
    if (!host) return;
    host.hidden = false;
    host.replaceChildren();
    for (let act = 1; act <= 3; act += 1) {
      for (let segment = 1; segment <= 3; segment += 1) {
        const key = actSegmentKey(act, segment);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "chapter-row";
        btn.dataset.act = String(act);
        btn.dataset.segment = String(segment);
        const count = counts[key] || scenesForCell(act, segment).length;
        btn.innerHTML = `<span class="chapter-row-label">${ERA_LABELS[act]} · ${SEGMENT_LABELS[segment]}</span><span class="chapter-key">${key}</span><span class="chapter-badge">${count}</span>`;
        btn.addEventListener("click", () => void setCell(act, segment));
        if (state.act === act && state.segment === segment && !state.query) {
          btn.classList.add("active");
        }
        host.appendChild(btn);
      }
    }
  }

  function syncMobileBrowseChrome() {
    const chapters = document.getElementById("movie-browse-chapters");
    const desktop = isDesktop();

    if (ctx?.els?.matrix) {
      ctx.els.matrix.hidden = !desktop;
    }
    if (chapters) {
      chapters.hidden = desktop;
    }
    if (ctx?.els?.mobile) {
      ctx.els.mobile.hidden = true;
    }
    if (filterSheet.btn) {
      filterSheet.btn.hidden = desktop;
    }
    if (desktop) {
      closeFilterSheet();
    } else {
      renderMobileChapterList();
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
        btn.addEventListener("click", () => {
          void setCell(act, segment);
        });
        matrix.appendChild(btn);
      }
    }
    if (!isDesktop()) renderMobileChapterList();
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
    syncMobileBrowseChrome();
  }

  function updateContext(count, total) {
    const key = actSegmentKey(state.act, state.segment);
    const era = ERA_LABELS[state.act];
    const seg = SEGMENT_LABELS[state.segment];
    if (ctx.els.label) {
      if (state.query) {
        ctx.els.label.textContent = `Search · ${state.query}`;
      } else if (hasFacetFilters()) {
        const bits = [];
        if (state.filters.mood) bits.push(`mood:${state.filters.mood}`);
        if (state.filters.location) bits.push(`loc:${state.filters.location}`);
        if (state.filters.character) bits.push(`char:${state.filters.character}`);
        ctx.els.label.textContent = `Facets · ${bits.join(" · ")}`;
      } else {
        ctx.els.label.textContent = `${era} · ${seg} · ${key}`;
      }
    }
    if (ctx.els.count) {
      ctx.els.count.textContent =
        state.query || hasFacetFilters()
          ? `Showing ${count} matches`
          : `Showing ${count} of ${total}`;
    }
  }

  function selectFirstInGallery(gallery, list) {
    const selectedId = ctx.getSelectedAssetId?.() || null;
    const keep = selectedId ? list.find((asset) => asset.id === selectedId) : null;
    if (keep) {
      const keepCard = gallery.querySelector(`[data-asset-id="${keep.id}"]`);
      if (keepCard) {
        ctx.onSelectAsset(keep, keepCard);
        return;
      }
    }

    const firstAsset = list[0];
    const firstCard = gallery.querySelector(".asset-card");
    if (!firstAsset || !firstCard) return;
    const activeCard = gallery.querySelector(".asset-card.active");
    if (activeCard?.dataset.assetId === firstAsset.id) return;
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
    const rows = cardRows.filter((row) => !row.asset.virtual);
    for (let offset = 0; offset < rows.length; offset += THUMB_BATCH_SIZE) {
      if (gen !== renderGen) return;
      const chunk = rows.slice(offset, offset + THUMB_BATCH_SIZE);
      const ids = chunk.map((row) => row.asset.id);
      try {
        if (ctx.prefetchThumbUrls) {
          await ctx.prefetchThumbUrls(ids);
        } else if (ctx.thumbUrlsForAssets) {
          await ctx.thumbUrlsForAssets(chunk.map((row) => row.asset));
        } else {
          await Promise.all(chunk.map((row) => ctx.thumbUrl(row.asset.id)));
        }
      } catch {
        /* partial thumbs still apply below */
      }
      if (gen !== renderGen) return;
      chunk.forEach((row) => {
        const url = ctx.getThumbFromCache
          ? ctx.getThumbFromCache(row.asset.id)
          : null;
        if (url) applyThumb(row.img, url);
      });
    }
  }

  async function renderSceneGridBody(gen) {
    const list = filteredScenes();
    const gallery = ctx.els.assetGallery;
    if (!gallery) return;
    const total = scenes.filter((s) => !s.virtual).length;

    if (!list.length) {
      if (gen !== renderGen) return;
      const msg = state.query
        ? `No scenes match "${state.query}".`
        : state.filters.pinned || state.filters.durationShort || hasFacetFilters()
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
      if (asset.ops && asset.ops.hero_scene) {
        const badge = document.createElement("span");
        badge.className = "hero-badge";
        badge.textContent = asset.ops.needs_review ? "Hero draft" : "Hero";
        caption.appendChild(badge);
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
    void hydrateThumbs(cardRows, gen);
  }

  async function renderSceneGrid() {
    if (!ctx) return;
    const gen = ++renderGen;
    const task = () => renderSceneGridBody(gen);
    renderSceneGridQueue = renderSceneGridQueue.then(task, task);
    await renderSceneGridQueue;
  }

  async function setCell(act, segment, { skipSave } = {}) {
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
    await renderSceneGrid();
  }

  function bindEvents() {
    ctx.els.actTabs?.forEach((tab) => {
      tab.addEventListener("click", () => {
        void setCell(Number(tab.dataset.act), state.segment);
      });
    });
    ctx.els.segChips?.forEach((chip) => {
      chip.addEventListener("click", () => {
        void setCell(state.act, Number(chip.dataset.segment));
      });
    });
    ctx.els.search?.addEventListener("input", () => {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        state.query = ctx.els.search.value.trim();
        saveBrowseState();
        void renderSceneGrid();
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
        void renderSceneGrid();
      });
    });
    filterSheet.btn = document.getElementById("movie-browse-filters-btn");
    filterSheet.sheet = document.getElementById("movie-browse-filter-sheet");
    filterSheet.backdrop = document.getElementById("movie-browse-filter-backdrop");
    filterSheet.close = document.getElementById("movie-browse-filter-close");
    filterSheet.anchor = document.querySelector(".movie-browse-search-row");

    filterSheet.btn?.addEventListener("click", openFilterSheet);
    filterSheet.close?.addEventListener("click", closeFilterSheet);
    filterSheet.backdrop?.addEventListener("click", closeFilterSheet);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && filterSheet.open) closeFilterSheet();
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
    if (nextScenes.length !== scenes.length) {
      countsCache = null;
      facetsCache = null;
    }
    scenes = nextScenes;
    ensureReachableCell();
    await Promise.all([fetchCounts(), fetchFacets()]);
    if (gen !== refreshGen) return;
    buildMatrix();
    syncMobileNav();
    renderFacetUI();
    if (ctx.els.search) ctx.els.search.value = state.query;
    await renderSceneGrid();
    syncMobileBrowseChrome();
    window.__studioMobileHooks?.onPickRefresh?.();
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