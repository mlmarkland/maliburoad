(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = cfg.apiBase || "";
  const PAGE_SIZE = 40;

  const $ = (id) => document.getElementById(id);

  let assetType = "still";
  let assets = [];
  let total = 0;
  let offset = 0;
  let selectedId = null;
  let selectedDetail = null;
  let heroScenes = [];
  let selectedHeroId = null;
  let enrichScenes = [];
  let selectedEnrichId = null;
  let enrichOffset = 0;
  let enrichTotal = 0;
  const ENRICH_PAGE = 40;
  let searchTimer = null;
  let playheadSceneTimer = null;
  const characterChipInstances = { hero: null, enrich: null, asset: null };
  let suggestGeneration = 0;
  const dismissedSuggestions = new Set();
  const sceneSuggestionState = { hero: null, enrich: null };

  function showError(msg) {
    const el = $("error-banner");
    if (!el) return;
    el.textContent = msg;
    el.style.display = "block";
    setTimeout(() => { el.style.display = "none"; }, 7000);
  }

  function showSuccess(msg) {
    const el = $("success-banner");
    if (!el) return;
    el.textContent = msg;
    el.style.display = "block";
    setTimeout(() => { el.style.display = "none"; }, 4000);
  }

  function apiMisconfiguredMessage() {
    if (!API) return "Ops API URL is missing — set apiBase in js/config.js.";
    if (/localhost|127\.0\.0\.1/.test(API)) {
      return `Ops is pointing at ${API} — rebuild with MALIBUROAD_API_URL=https://api.montgomerymarkland.com and redeploy ops.`;
    }
    return "";
  }

  async function filmRejectApi(body) {
    const token = (
      sessionStorage.getItem("maliburoad_operator_token") ||
      cfg.operatorToken ||
      ""
    ).trim();
    if (!token) {
      throw new Error("Operator token required — save token on Scene Scout (Film Intel) first.");
    }
    const rejectApi = window.MALIBU_FRACTALIZER_REJECT;
    const payload = rejectApi?.buildRejectBody?.({
      slot: "rank.hitl",
      entityId: selectedHeroId,
      artifactType: "hero_candidate",
      reason: body.reason,
      structured: body.structured || null,
    }) || body;
    return api("/ops/film/reject", {
      method: "POST",
      headers: { "X-Markland-Operator-Token": token },
      body: JSON.stringify(payload),
    });
  }

  async function rejectHeroFractalizer() {
    if (!selectedHeroId) {
      showError("Select a hero scene first.");
      return;
    }
    const reason = (prompt("Fractalizer reject reason (NLP):") || "").trim();
    if (!reason) return;
    await filmRejectApi({ reason });
    showSuccess(`Fractalizer reject recorded for ${selectedHeroId}.`);
  }

  function formatApiDetail(detail, status) {
    if (detail == null || detail === "") return `Request failed (${status})`;
    if (typeof detail === "string") return detail;
    try {
      return JSON.stringify(detail);
    } catch {
      return `Request failed (${status})`;
    }
  }

  async function api(path, options = {}) {
    const misconfigured = apiMisconfiguredMessage();
    if (misconfigured) throw new Error(misconfigured);

    const { headers: optHeaders, ...rest } = options;
    let res;
    try {
      // headers must win over rest — never let options.headers clobber Content-Type merge
      res = await fetch(`${API}${path}`, {
        ...rest,
        headers: {
          "Content-Type": "application/json",
          ...(optHeaders || {}),
        },
      });
    } catch (error) {
      const msg = error?.message || "";
      if (msg === "Failed to fetch") {
        throw new Error(
          `Could not reach ${API} (network or CORS). Confirm API allows https://ops.montgomerymarkland.com in CORS_ORIGINS.`
        );
      }
      throw error;
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(formatApiDetail(err.detail, res.status));
    }
    return res.json();
  }

  function splitCsv(value) {
    return (value || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function joinCsv(list) {
    return (list || []).join(", ");
  }

  const presenceCache = new Map();

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function presenceChipsHtml(p) {
    if (!p) return "";
    const chips = [];
    for (const n of p.both || []) {
      chips.push(`<span class="avn-chip avn-chip-both" title="Face + voice">${escapeHtml(n)} · both</span>`);
    }
    for (const n of p.face || []) {
      chips.push(`<span class="avn-chip avn-chip-face" title="Face present">${escapeHtml(n)} · face</span>`);
    }
    for (const n of p.voice || []) {
      chips.push(`<span class="avn-chip avn-chip-voice" title="Voice present">${escapeHtml(n)} · voice</span>`);
    }
    if (!chips.length) return "";
    return `<span class="avn-presence-line">${chips.join("")}</span>`;
  }

  async function fetchPresenceMap(ids) {
    const need = [...new Set((ids || []).filter(Boolean))].filter((id) => !presenceCache.has(id));
    if (need.length && operatorTokenAvn()) {
      try {
        const data = await avnApi(
          `/ops/catalog/avn/presence?ids=${encodeURIComponent(need.slice(0, 40).join(","))}`
        );
        const scenes = data.scenes || {};
        for (const [id, p] of Object.entries(scenes)) presenceCache.set(id, p);
        for (const id of need) {
          if (!presenceCache.has(id)) presenceCache.set(id, null);
        }
      } catch {
        /* presence optional for list paint */
      }
    }
    const out = {};
    for (const id of ids || []) out[id] = presenceCache.get(id) || null;
    return out;
  }

  function renderAvnHealth(data) {
    const metrics = $("avn-health-metrics");
    const swarm = $("avn-health-swarm");
    const example = $("avn-health-example");
    if (swarm) {
      swarm.textContent =
        data.swarm ||
        "Agent swarm uses audio, visual, and narrative context to self-improve. Humans inspect and correct.";
    }
    if (metrics) {
      const bind =
        data.bind_rate_pct != null
          ? `${data.bind_rate_pct}%`
          : data.bind_rate != null
            ? `${Math.round(Number(data.bind_rate) * 1000) / 10}%`
            : "—";
      const speakers =
        data.speakers_bound != null
          ? `${data.speakers_bound}/${data.speakers_total ?? "?"} bound`
          : "—";
      const enroll = data.speakers_enrolled != null ? String(data.speakers_enrolled) : "—";
      const job = data.voice_job_status || "—";
      const jobAt = data.voice_job_at ? ` · ${data.voice_job_at}` : "";
      const en = data.last_enrich || {};
      const enrichLine =
        en.scenes_tagged != null
          ? `${en.scenes_tagged}/${en.scenes_total ?? "?"} tagged` +
            (en.coverage != null ? ` · ${Math.round(Number(en.coverage) * 1000) / 10}%` : "")
          : "—";
      metrics.innerHTML = `
        <div class="metric-row"><span>Speaker bind</span><strong>${escapeHtml(bind)}</strong></div>
        <div class="metric-row"><span>Speakers</span><strong>${escapeHtml(speakers)}</strong></div>
        <div class="metric-row"><span>Voice bank enrolls</span><strong>${escapeHtml(enroll)}</strong></div>
        <div class="metric-row"><span>Last voice job</span><strong>${escapeHtml(job)}${escapeHtml(jobAt)}</strong></div>
        <div class="metric-row"><span>Last scene enrich</span><strong>${escapeHtml(enrichLine)}</strong></div>
      `;
    }
    if (example) {
      const p = data.example_scene;
      if (p && (p.summary || p.lines?.length)) {
        example.hidden = false;
        example.innerHTML =
          `<strong>Example ${escapeHtml(p.scene_id || "scene-054")}</strong>` +
          `<div class="scene-presence-meta">${escapeHtml(p.summary || "")}</div>` +
          presenceChipsHtml(p);
      } else {
        example.hidden = true;
      }
    }
  }

  async function loadAvnHealth() {
    if (!operatorTokenAvn()) {
      const metrics = $("avn-health-metrics");
      if (metrics) metrics.innerHTML = '<p class="placeholder">Sign in above to load film health.</p>';
      return;
    }
    const data = await avnApi("/ops/catalog/avn/status");
    renderAvnHealth(data);
    if (data.example_scene?.scene_id) {
      presenceCache.set(data.example_scene.scene_id, data.example_scene);
    }
  }

  async function loadSummary() {
    const data = await api("/ops/catalog");
    const el = $("catalog-summary");
    if (!el) return;
    el.innerHTML = `
      <h2>Film inventory</h2>
      <div class="metric-row"><span>Version</span><strong>${data.version || "—"}</strong></div>
      <div class="metric-row"><span>Updated</span><span>${data.updatedAt || "—"}</span></div>
      <div class="metric-row"><span>Stills</span><strong>${data.counts?.stills ?? 0}</strong></div>
      <div class="metric-row"><span>One-sheets</span><strong>${data.counts?.onesheets ?? 0}</strong></div>
      <div class="metric-row"><span>Scenes</span><strong>${data.counts?.scenes ?? 0}</strong></div>
      <div class="metric-row"><span>Scenes need review</span><strong>${data.scenes_needs_review ?? 0}</strong></div>
      <div class="metric-row"><span>Film duration</span><span>${data.film?.duration_sec ? Math.round(data.film.duration_sec / 60) + " min" : "—"}</span></div>
    `;
  }

  function reviewFilter() {
    const val = $("review-filter")?.value;
    if (val === "true") return true;
    if (val === "false") return false;
    return null;
  }

  async function loadAssets() {
    const q = $("asset-search")?.value?.trim() || "";
    const params = new URLSearchParams({
      type: assetType,
      limit: String(PAGE_SIZE),
      offset: String(offset),
    });
    if (q) params.set("q", q);
    const needsReview = reviewFilter();
    if (needsReview !== null) params.set("needs_review", String(needsReview));

    const data = await api(`/ops/catalog/assets?${params}`);
    assets = data.assets || [];
    total = data.total || 0;
    renderAssetList();
    updatePager();
  }

  function renderAssetList() {
    const list = $("asset-list");
    if (!list) return;
    list.innerHTML = "";
    if (!assets.length) {
      list.innerHTML = '<li class="placeholder">No assets match this filter.</li>';
      return;
    }
    for (const asset of assets) {
      const li = document.createElement("li");
      li.className = `bundle-item${asset.id === selectedId ? " selected" : ""}`;
      const pins = [];
      const ops = asset.ops || {};
      if (ops.pinned_as_preset_still) pins.push("still");
      if (ops.pinned_as_preset_onesheet) pins.push("onesheet");
      if (ops.pinned_as_preset_scene) pins.push("scene");
      const pinLabel = pins.length ? ` · pin:${pins.join("+")}` : "";
      const dur = asset.duration_sec ? ` · ${Math.round(asset.duration_sec)}s` : "";
      const spoiler = asset.is_spoiler ? '<span class="status-pill rejected">spoiler</span> ' : "";
      const review = ops.needs_review ? '<span class="status-pill pending">review</span> ' : "";
      li.innerHTML = `
        <button type="button" data-id="${asset.id}">
          ${spoiler}${review}<code>${asset.id}</code>
          <span class="bundle-meta">${asset.title || "Untitled"}${dur}${pinLabel}</span>
        </button>`;
      li.querySelector("button").addEventListener("click", () => selectAsset(asset.id));
      list.appendChild(li);
    }
  }

  function updatePager() {
    const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    const page = Math.floor(offset / PAGE_SIZE) + 1;
    const label = $("page-label");
    if (label) label.textContent = `${page} / ${pages} (${total} total)`;
    const prev = $("page-prev");
    const next = $("page-next");
    if (prev) prev.disabled = offset <= 0;
    if (next) next.disabled = offset + PAGE_SIZE >= total;
  }

  function renderPinGrid(asset) {
    const grid = $("pin-grid");
    if (!grid) return;
    const ops = asset.ops || {};
    const type = asset.source_type || assetType;
    const pins = [
      { key: "pinned_as_preset_still", label: "Pin as default still", show: type === "still" },
      { key: "pinned_as_preset_onesheet", label: "Pin as default one-sheet", show: type === "onesheet" },
      { key: "pinned_as_preset_scene", label: "Pin as Quick Create scene", show: type === "scene" },
    ];
    grid.innerHTML = "";
    for (const pin of pins) {
      if (!pin.show) continue;
      const label = document.createElement("label");
      label.className = "channel-chip";
      label.innerHTML = `<input type="checkbox" data-pin="${pin.key}" ${ops[pin.key] ? "checked" : ""}> ${pin.label}`;
      grid.appendChild(label);
    }
  }

  async function loadThumb(assetId) {
    const wrap = $("thumb-preview");
    if (!wrap) return;
    wrap.innerHTML = '<span class="placeholder">Loading thumb…</span>';
    try {
      const data = await api(`/fan/assets/${assetId}/thumb`);
      wrap.innerHTML = `<img src="${data.url}" alt="" class="catalog-thumb">`;
    } catch {
      wrap.innerHTML = '<span class="placeholder">No thumb available</span>';
    }
  }

  function activeSceneEditorMode() {
    if (!$("enrichment-panel")?.hidden) return "enrichment";
    if (!$("hero-panel")?.hidden) return "hero";
    if (!$("assets-panel")?.hidden && assetType === "scene") return "assets";
    return null;
  }

  async function selectAsset(assetId, { seekViewport = true } = {}) {
    selectedId = assetId;
    renderAssetList();
    const data = await api(`/ops/catalog/assets/${assetId}`);
    selectedDetail = data.asset;
    const form = $("asset-form");
    const empty = $("no-asset");
    if (empty) empty.hidden = true;
    if (form) form.hidden = false;

    $("detail-asset-id").textContent = selectedDetail.id;
    $("field-title").value = selectedDetail.title || "";
    $("field-spoiler").checked = !!selectedDetail.is_spoiler;

    const sceneFields = $("scene-fields");
    const isScene = selectedDetail.source_type === "scene" || data.collection === "scenes";
    if (sceneFields) sceneFields.hidden = !isScene;
    if (isScene) {
      $("field-start-tc").value = selectedDetail.start_tc || "";
      $("field-end-tc").value = selectedDetail.end_tc || "";
    }

    const ops = selectedDetail.ops || {};
    $("field-sort-order").value = ops.sort_order ?? "";
    $("field-needs-review").checked = !!ops.needs_review;
    renderPinGrid(selectedDetail);

    const meta = selectedDetail.metadata || {};
    $("field-marketing").value = meta.marketing_blurb || "";
    $("field-decode").value = meta.decode_blurb || "";
    $("field-mood-tags").value = joinCsv(meta.mood_tags);
    $("field-locations").value = joinCsv(meta.locations);
    characterChipInstances.asset?.setValues(meta.characters || []);
    $("field-cast").value = joinCsv(meta.cast);
    $("field-director").value = meta.director || "";

    await loadThumb(assetId);
    if (seekViewport && isScene && window.MalibuOpsViewport) {
      window.MalibuOpsViewport.focusScene({
        id: selectedDetail.id,
        title: selectedDetail.title,
        start_tc: selectedDetail.start_tc,
        end_tc: selectedDetail.end_tc,
      });
    }
  }

  function collectPatch() {
    const patch = {
      title: $("field-title").value.trim(),
      is_spoiler: $("field-spoiler").checked,
      ops: {
        sort_order: $("field-sort-order").value === "" ? null : Number($("field-sort-order").value),
        needs_review: $("field-needs-review").checked,
      },
      metadata: {
        marketing_blurb: $("field-marketing").value.trim() || null,
        decode_blurb: $("field-decode").value.trim() || null,
        mood_tags: splitCsv($("field-mood-tags").value),
        locations: splitCsv($("field-locations").value),
        characters: characterChipInstances.asset?.getValues() || [],
        cast: splitCsv($("field-cast").value),
        director: $("field-director").value.trim() || null,
      },
    };

    document.querySelectorAll("[data-pin]").forEach((input) => {
      patch.ops[input.dataset.pin] = input.checked;
    });

    if ($("scene-fields") && !$("scene-fields").hidden) {
      patch.start_tc = $("field-start-tc").value.trim();
      patch.end_tc = $("field-end-tc").value.trim();
    }
    return patch;
  }

  async function saveAsset(event) {
    event.preventDefault();
    if (!selectedId) return;
    try {
      const result = await api(`/ops/catalog/assets/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify(collectPatch()),
      });
      showSuccess(`Published catalog update for ${selectedId}`);
      $("detail-updated").textContent = `Last publish: ${result.updatedAt || "now"}`;
      await loadSummary();
      await loadAssets();
      await selectAsset(selectedId);
    } catch (error) {
      showError(error.message);
    }
  }

  function setAssetType(type) {
    assetType = type;
    offset = 0;
    selectedId = null;
    selectedDetail = null;
    $("asset-form").hidden = true;
    $("no-asset").hidden = false;

    document.querySelectorAll(".source-tab").forEach((tab) => {
      const active = tab.dataset.type === type;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", String(active));
    });

    const reviewWrap = $("review-filter-wrap");
    if (reviewWrap) reviewWrap.hidden = type !== "scene";

    loadAssets().then(() => {
      if (type === "scene") syncEditorToPlayhead();
    }).catch((e) => showError(e.message));
  }

  function renderBrowseCounts(counts) {
    const list = $("film-browse-counts");
    if (!list) return;
    list.innerHTML = "";
    const keys = Object.keys(counts || {}).sort();
    if (!keys.length) {
      list.innerHTML = '<li class="placeholder">No browse counts yet.</li>';
      return;
    }
    for (const key of keys) {
      const li = document.createElement("li");
      li.className = "bundle-item";
      li.innerHTML = `<code>${key}</code><span class="bundle-meta">${counts[key]} scenes</span>`;
      list.appendChild(li);
    }
  }

  function fillFilmActsForm(data) {
    const acts = data.acts || [];
    const ends = acts.length >= 3
      ? acts.map((a) => a.end_tc)
      : ["", "", data.duration_tc || ""];
    $("film-duration").textContent = data.duration_tc
      ? `${data.duration_tc} (${Math.round((data.duration_sec || 0) / 60)} min)`
      : "—";
    $("film-acts-mode").textContent = data.acts_mode || "placeholder_thirds";
    $("film-act1-end").value = ends[0] || "";
    $("film-act2-end").value = ends[1] || "";
    $("film-act3-end").value = ends[2] || data.duration_tc || "";
    $("film-act1-range").textContent = `00:00:00 →`;
    $("film-act2-range").textContent = `${ends[0] || "Act I end"} →`;
    $("film-act3-range").textContent = `${ends[1] || "Act II end"} →`;
    renderBrowseCounts(data.browse_counts);
  }

  async function loadFilmStructure() {
    const data = await api("/ops/catalog/film");
    fillFilmActsForm(data);
    return data;
  }

  async function saveFilmActs(event) {
    event.preventDefault();
    const actEnds = [
      $("film-act1-end").value.trim(),
      $("film-act2-end").value.trim(),
      $("film-act3-end").value.trim(),
    ];
    try {
      const result = await api("/ops/catalog/film", {
        method: "PATCH",
        body: JSON.stringify({ act_ends: actEnds }),
      });
      showSuccess("Published director act cuts");
      $("film-updated").textContent = `Last publish: ${result.updatedAt || "now"}`;
      fillFilmActsForm({
        duration_sec: result.duration_sec,
        duration_tc: $("film-duration").textContent.split(" ")[0],
        acts_mode: result.acts_mode,
        acts: result.acts,
        browse_counts: result.browse_counts,
      });
      await loadSummary();
    } catch (error) {
      showError(error.message);
    }
  }

  function renderHeroSummary(data) {
    const el = $("hero-summary");
    if (!el) return;
    const reviewed = data.hero_reviewed ?? 0;
    const total = data.hero_count ?? data.hero_target ?? 0;
    const target = data.hero_target ?? total;
    const mode = data.facets_mode || "stub";
    el.textContent =
      `${reviewed}/${target} reviewed · ${total} heroes · facets ${mode} · enrichment pass ${data.enrichment_pass ?? 0}. ` +
      "Edit titles and tags; Mark reviewed advances the queue. Live enrichment at 16 of 32 reviewed (50% gate).";
  }

  function renderHeroList() {
    const list = $("hero-list");
    if (!list) return;
    list.innerHTML = "";
    if (!heroScenes.length) {
      list.innerHTML = '<li class="placeholder">No hero scenes yet — open tab to auto-bootstrap.</li>';
      return;
    }
    for (const hero of heroScenes) {
      const li = document.createElement("li");
      li.className = `bundle-item${hero.id === selectedHeroId ? " selected" : ""}`;
      const review = hero.ops?.needs_review
        ? '<span class="status-pill pending">review</span> '
        : '<span class="status-pill placed">reviewed</span> ';
      const cell = hero.browse?.act_segment || "—";
      const pres = presenceChipsHtml(presenceCache.get(hero.id));
      li.innerHTML = `
        <button type="button" data-id="${hero.id}">
          ${review}<code>${hero.id}</code>
          <span class="bundle-meta">${hero.title || "Untitled"} · ${cell}${pres}</span>
        </button>`;
      li.querySelector("button").addEventListener("click", () => selectHero(hero.id));
      list.appendChild(li);
    }
  }

  async function loadHeroThumb(assetId) {
    const wrap = $("hero-thumb-preview");
    if (!wrap) return;
    wrap.innerHTML = '<span class="placeholder">Loading thumb…</span>';
    try {
      const data = await api(`/fan/assets/${assetId}/thumb`);
      wrap.innerHTML = `<img src="${data.url}" alt="" class="catalog-thumb">`;
    } catch {
      wrap.innerHTML = '<span class="placeholder">No thumb available</span>';
    }
  }

  function fillHeroForm(hero) {
    $("hero-asset-id").textContent = hero.id;
    const browse = hero.browse || {};
    $("hero-cell").textContent = browse.act_segment
      ? `${browse.era_label || ""} · ${browse.segment_label || ""} · ${browse.act_segment}`
      : "—";
    $("hero-title").value = hero.title || "";
    const meta = hero.metadata || {};
    $("hero-decode").value = meta.decode_blurb || "";
    const marketing = $("hero-marketing");
    if (marketing) marketing.value = meta.marketing_blurb || "";
    const ops = hero.ops || {};
    const slugEl = $("hero-seo-slug");
    if (slugEl) slugEl.textContent = ops.seo_slug || "—";
    const seoPub = $("hero-seo-published");
    if (seoPub) seoPub.checked = !!ops.seo_published;
    $("hero-mood-tags").value = joinCsv(meta.mood_tags);
    $("hero-locations").value = joinCsv(meta.locations);
    characterChipInstances.hero?.setValues(meta.characters || []);
    $("hero-pin-scene").checked = !!(hero.ops && hero.ops.pinned_as_preset_scene);
  }

  async function selectHero(assetId, { seekViewport = true } = {}) {
    selectedHeroId = assetId;
    renderHeroList();
    const hero = heroScenes.find((h) => h.id === assetId);
    if (!hero) return;
    $("no-hero").hidden = true;
    $("hero-form").hidden = false;
    fillHeroForm(hero);
    await loadHeroThumb(assetId);
    if (seekViewport && window.MalibuOpsViewport) {
      window.MalibuOpsViewport.focusScene({
        id: hero.id,
        title: hero.title,
        start_tc: hero.start_tc,
        end_tc: hero.end_tc,
      });
    }
    void fetchSceneSuggestions("hero", assetId);
  }

  async function loadHeroQueue() {
    const data = await api("/ops/catalog/hero");
    heroScenes = data.heroes || [];
    renderHeroSummary(data);
    renderHeroList();
    await fetchPresenceMap(heroScenes.map((h) => h.id).filter(Boolean));
    renderHeroList();
    if (!selectedHeroId && heroScenes.length) {
      const playheadScene = window.MalibuOpsViewport?.getSceneAtPlayhead?.();
      const playheadHero = playheadScene?.id && heroScenes.find((h) => h.id === playheadScene.id);
      if (playheadHero) {
        await selectHero(playheadHero.id, { seekViewport: false });
      } else {
        const next = heroScenes.find((h) => h.ops?.needs_review) || heroScenes[0];
        await selectHero(next.id);
      }
    } else if (selectedHeroId) {
      await selectHero(selectedHeroId);
    }
    return data;
  }

  function collectHeroPatch(markReviewed) {
    return {
      title: $("hero-title").value.trim(),
      mark_reviewed: !!markReviewed,
      ops: {
        pinned_as_preset_scene: $("hero-pin-scene").checked,
        seo_published: $("hero-seo-published") ? $("hero-seo-published").checked : false,
      },
      metadata: {
        decode_blurb: $("hero-decode").value.trim() || null,
        marketing_blurb: $("hero-marketing") ? $("hero-marketing").value.trim() || null : null,
        mood_tags: splitCsv($("hero-mood-tags").value),
        locations: splitCsv($("hero-locations").value),
        characters: characterChipInstances.hero?.getValues() || [],
      },
    };
  }

  async function saveHero(event, { markReviewed } = {}) {
    if (event) event.preventDefault();
    if (!selectedHeroId) return;
    try {
      const result = await api(`/ops/catalog/hero/${selectedHeroId}`, {
        method: "PATCH",
        body: JSON.stringify(collectHeroPatch(markReviewed)),
      });
      showSuccess(markReviewed ? `Reviewed ${selectedHeroId}` : `Saved ${selectedHeroId}`);
      $("hero-updated").textContent = `Last publish: ${result.updatedAt || "now"}`;
      heroScenes = result.summary?.heroes || heroScenes;
      renderHeroSummary(result.summary || {});
      renderHeroList();
      const next = (result.summary?.heroes || []).find((h) => h.ops?.needs_review);
      if (markReviewed && next) {
        await selectHero(next.id);
      } else {
        await selectHero(selectedHeroId);
      }
      await loadSummary();
    } catch (error) {
      showError(error.message);
    }
  }

  async function rebootstrapHero() {
    if (!window.confirm("Re-bootstrap hero stubs? This clears hero flags and rebuilds the 30–50 scene queue.")) {
      return;
    }
    try {
      const data = await api("/ops/catalog/hero/bootstrap?force=true", { method: "POST" });
      selectedHeroId = null;
      heroScenes = data.heroes || [];
      renderHeroSummary(data);
      renderHeroList();
      $("hero-form").hidden = true;
      $("no-hero").hidden = false;
      showSuccess("Re-bootstrapped hero scene queue");
      if (heroScenes.length) await selectHero(heroScenes[0].id);
    } catch (error) {
      showError(error.message);
    }
  }

  function enrichParams() {
    const params = new URLSearchParams({
      limit: String(ENRICH_PAGE),
      offset: String(enrichOffset),
    });
    const act = $("enrich-act")?.value;
    const segment = $("enrich-segment")?.value;
    const review = $("enrich-review")?.value;
    if (act) params.set("act", act);
    if (segment) params.set("segment", segment);
    if (review === "true" || review === "false") params.set("needs_review", review);
    return params;
  }

  function renderEnrichSummary(data) {
    const el = $("enrichment-summary");
    if (!el) return;
    el.textContent =
      `${data.total_scenes} scenes · ${data.needs_review} need review · ${data.hero_count} heroes · ` +
      `${data.enriched_manual} manual · facets ${data.facets_mode} · pass ${data.enrichment_pass}`;
  }

  function renderEnrichList() {
    const list = $("enrichment-list");
    if (!list) return;
    list.innerHTML = "";
    if (!enrichScenes.length) {
      list.innerHTML = '<li class="placeholder">No scenes match filters.</li>';
      return;
    }
    for (const scene of enrichScenes) {
      const li = document.createElement("li");
      li.className = `bundle-item${scene.id === selectedEnrichId ? " selected" : ""}`;
      const review = scene.ops?.needs_review
        ? '<span class="status-pill pending">review</span> '
        : '<span class="status-pill placed">ok</span> ';
      const hero = scene.ops?.hero_scene ? '<span class="status-pill placed">hero</span> ' : "";
      const pres = presenceChipsHtml(presenceCache.get(scene.id));
      li.innerHTML = `
        <button type="button" data-id="${scene.id}">
          ${review}${hero}<code>${scene.id}</code>
          <span class="bundle-meta">${scene.title || "Untitled"} · ${scene.browse?.act_segment || "—"}${pres}</span>
        </button>`;
      li.querySelector("button").addEventListener("click", () => selectEnrich(scene.id));
      list.appendChild(li);
    }
    const page = Math.floor(enrichOffset / ENRICH_PAGE) + 1;
    const pages = Math.max(1, Math.ceil(enrichTotal / ENRICH_PAGE));
    const label = $("enrich-page-label");
    if (label) label.textContent = `${page} / ${pages} (${enrichTotal})`;
    const prev = $("enrich-page-prev");
    const next = $("enrich-page-next");
    if (prev) prev.disabled = enrichOffset <= 0;
    if (next) next.disabled = enrichOffset + ENRICH_PAGE >= enrichTotal;
  }

  async function loadEnrichThumb(assetId) {
    const wrap = $("enrich-thumb-preview");
    if (!wrap) return;
    wrap.innerHTML = '<span class="placeholder">Loading thumb…</span>';
    try {
      const data = await api(`/fan/assets/${assetId}/thumb`);
      wrap.innerHTML = `<img src="${data.url}" alt="" class="catalog-thumb">`;
    } catch {
      wrap.innerHTML = '<span class="placeholder">No thumb</span>';
    }
  }

  function fillEnrichForm(scene) {
    $("enrich-asset-id").textContent = scene.id;
    const browse = scene.browse || {};
    $("enrich-cell").textContent = browse.act_segment
      ? `${browse.era_label || ""} · ${browse.segment_label || ""} · ${browse.act_segment}`
      : "—";
    $("enrich-title").value = scene.title || "";
    const meta = scene.metadata || {};
    $("enrich-decode").value = meta.decode_blurb || "";
    $("enrich-scene-type").value = meta.scene_type || "";
    $("enrich-mood-tags").value = joinCsv(meta.mood_tags);
    $("enrich-locations").value = joinCsv(meta.locations);
    characterChipInstances.enrich?.setValues(meta.characters || []);
    $("enrich-spoiler").checked = !!scene.is_spoiler;
  }

  async function selectEnrich(assetId, { seekViewport = true } = {}) {
    selectedEnrichId = assetId;
    renderEnrichList();
    let scene = enrichScenes.find((s) => s.id === assetId);
    if (!scene) {
      const data = await api(`/ops/catalog/assets/${assetId}`);
      scene = data.asset;
      fillEnrichForm(scene);
    } else {
      fillEnrichForm(scene);
    }
    $("no-enrichment").hidden = true;
    $("enrichment-form").hidden = false;
    await loadEnrichThumb(assetId);
    if (seekViewport && scene && window.MalibuOpsViewport) {
      window.MalibuOpsViewport.focusScene({
        id: scene.id,
        title: scene.title,
        start_tc: scene.start_tc,
        end_tc: scene.end_tc,
      });
    }
    void fetchSceneSuggestions("enrich", assetId);
  }

  async function applyPlayheadScene(scene) {
    if (!scene?.id) return;
    const mode = activeSceneEditorMode();
    if (!mode) return;

    if (mode === "enrichment" && scene.id !== selectedEnrichId) {
      await selectEnrich(scene.id, { seekViewport: false });
      return;
    }
    if (mode === "hero") {
      if (!heroScenes.some((h) => h.id === scene.id) || scene.id === selectedHeroId) return;
      await selectHero(scene.id, { seekViewport: false });
      return;
    }
    if (mode === "assets" && scene.id !== selectedId) {
      await selectAsset(scene.id, { seekViewport: false });
    }
  }

  function onPlayheadScene(scene) {
    if (!scene?.id) return;
    clearTimeout(playheadSceneTimer);
    playheadSceneTimer = setTimeout(() => {
      applyPlayheadScene(scene).catch((e) => showError(e.message));
    }, 100);
  }

  function syncEditorToPlayhead() {
    const scene = window.MalibuOpsViewport?.getSceneAtPlayhead?.();
    if (scene) void applyPlayheadScene(scene);
  }

  async function loadEnrichmentQueue() {
    const summary = await api("/ops/catalog/enrichment/summary");
    renderEnrichSummary(summary);
    const data = await api(`/ops/catalog/enrichment/queue?${enrichParams()}`);
    enrichScenes = data.scenes || [];
    enrichTotal = data.total || 0;
    renderEnrichList();
    await fetchPresenceMap(enrichScenes.map((s) => s.id).filter(Boolean));
    renderEnrichList();
    if (!selectedEnrichId && enrichScenes.length) {
      const playheadScene = window.MalibuOpsViewport?.getSceneAtPlayhead?.();
      if (playheadScene?.id) {
        await selectEnrich(playheadScene.id, { seekViewport: false });
      } else {
        const next = enrichScenes.find((s) => s.ops?.needs_review) || enrichScenes[0];
        await selectEnrich(next.id);
      }
    }
    return summary;
  }

  async function saveEnrich(event, { markReviewed } = {}) {
    if (event) event.preventDefault();
    if (!selectedEnrichId) return;
    try {
      const patch = {
        title: $("enrich-title").value.trim(),
        is_spoiler: $("enrich-spoiler").checked,
        ops: { needs_review: !markReviewed },
        metadata: {
          decode_blurb: $("enrich-decode").value.trim() || null,
          scene_type: $("enrich-scene-type").value.trim() || null,
          mood_tags: splitCsv($("enrich-mood-tags").value),
          locations: splitCsv($("enrich-locations").value),
          characters: characterChipInstances.enrich?.getValues() || [],
        },
      };
      const result = await api(`/ops/catalog/assets/${selectedEnrichId}`, {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
      showSuccess(markReviewed ? `Reviewed ${selectedEnrichId}` : `Saved ${selectedEnrichId}`);
      $("enrich-updated").textContent = `Last publish: ${result.updatedAt || "now"}`;
      await loadEnrichmentQueue();
      if (markReviewed) {
        const next = enrichScenes.find((s) => s.ops?.needs_review);
        if (next) await selectEnrich(next.id);
      }
      await loadSummary();
    } catch (error) {
      showError(error.message);
    }
  }

  async function applyStubsToCell() {
    const act = $("enrich-act")?.value;
    const segment = $("enrich-segment")?.value;
    if (!act || !segment) {
      showError("Select act and segment to apply stubs to a matrix cell.");
      return;
    }
    try {
      const result = await api("/ops/catalog/enrichment/apply-stubs", {
        method: "POST",
        body: JSON.stringify({ act: Number(act), segment: Number(segment), max_count: 50 }),
      });
      showSuccess(`Applied stubs to ${result.applied} scenes`);
      enrichOffset = 0;
      await loadEnrichmentQueue();
    } catch (error) {
      showError(error.message);
    }
  }

  function setMode(mode) {
    const isAssets = mode === "assets";
    const isFilm = mode === "film";
    const isHero = mode === "hero";
    const isEnrichment = mode === "enrichment";
    const isCharacters = mode === "characters";
    const isIntegrations = mode === "integrations";
    const showViewport = !isIntegrations;
    $("tab-assets").classList.toggle("active", isAssets);
    $("tab-film").classList.toggle("active", isFilm);
    $("tab-hero").classList.toggle("active", isHero);
    $("tab-enrichment").classList.toggle("active", isEnrichment);
    $("tab-characters")?.classList.toggle("active", isCharacters);
    $("tab-integrations").classList.toggle("active", isIntegrations);
    $("assets-panel").hidden = !isAssets;
    $("film-panel").hidden = !isFilm;
    $("hero-panel").hidden = !isHero;
    $("enrichment-panel").hidden = !isEnrichment;
    $("characters-panel").hidden = !isCharacters;
    $("integrations-panel").hidden = !isIntegrations;
    $("catalog-workspace")?.classList.toggle("catalog-workspace--hidden", isIntegrations);
    if (window.MalibuOpsViewport) {
      window.MalibuOpsViewport.setDockVisible(showViewport);
      if (showViewport) window.MalibuOpsViewport.ensureLoaded();
    }
    if (isFilm) loadFilmStructure().catch((e) => showError(e.message));
    if (isHero) {
      loadHeroQueue().then(() => syncEditorToPlayhead()).catch((e) => showError(e.message));
    }
    if (isEnrichment) {
      loadEnrichmentQueue().then(() => syncEditorToPlayhead()).catch((e) => showError(e.message));
    }
    if (isCharacters && window.MalibuOpsCharacters) {
      window.MalibuOpsCharacters.refresh().catch((e) => showError(e.message));
    }
    if (isIntegrations) loadIntegrations().catch((e) => showError(e.message));
  }

  function integrationRow(adapter) {
    const configured = adapter.configured
      ? '<span class="status-pill placed">configured</span>'
      : '<span class="status-pill pending">missing key</span>';
    const audio = adapter.audio_retain === "partial" ? "partial" : adapter.audio_retain ? "yes" : "no";
    const isKling = adapter.auth === "access_secret" || adapter.id === "kling";
    const keyFields = isKling
      ? `
        <label class="field-label">
          Access key
          <input type="password" class="integration-access-key" placeholder="Kling AccessKey" autocomplete="off">
        </label>
        <label class="field-label">
          Secret key
          <input type="password" class="integration-secret-key" placeholder="Kling SecretKey" autocomplete="off">
        </label>`
      : `
        <label class="field-label">
          API key
          <input type="password" class="integration-key" placeholder="Paste key (min 8 chars)" autocomplete="off">
        </label>`;
    return `
      <div class="integration-card" data-adapter="${adapter.id}">
        <div class="integration-head">
          <strong>${adapter.label}</strong> ${configured}
          <span class="bundle-meta">${adapter.provider} · auth: ${adapter.auth || "api_key"} · audio retain: ${audio} · webhook <code>${adapter.webhook_path}</code></span>
        </div>
        ${keyFields}
        <div class="action-row">
          <button type="button" class="btn btn-primary save-key">Save key</button>
          <button type="button" class="btn btn-danger clear-key">Clear key</button>
        </div>
      </div>`;
  }

  async function loadIntegrations() {
    const data = await api("/ops/integrations");
    const mode = data.gen_mode || "stub";
    $("gen-mode").textContent = mode;
    if ($("gen-mode-select")) $("gen-mode-select").value = mode;
    $("gen-fallback").textContent = (data.fallback_chain || []).join(" → ") || "—";
    const list = $("integration-list");
    list.innerHTML = data.adapters.map(integrationRow).join("");

    list.querySelectorAll(".save-key").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const card = btn.closest(".integration-card");
        const adapterId = card.dataset.adapter;
        const accessInput = card.querySelector(".integration-access-key");
        const secretInput = card.querySelector(".integration-secret-key");
        const keyInput = card.querySelector(".integration-key");
        const body = accessInput
          ? { api_key: accessInput.value, secret_key: secretInput?.value || "" }
          : { api_key: keyInput.value };
        try {
          await api(`/ops/integrations/${adapterId}`, {
            method: "PUT",
            body: JSON.stringify(body),
          });
          if (accessInput) {
            accessInput.value = "";
            if (secretInput) secretInput.value = "";
          } else if (keyInput) {
            keyInput.value = "";
          }
          showSuccess(`Saved ${adapterId} key`);
          await loadIntegrations();
        } catch (error) {
          showError(error.message);
        }
      });
    });

    list.querySelectorAll(".clear-key").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const card = btn.closest(".integration-card");
        const adapterId = card.dataset.adapter;
        try {
          await api(`/ops/integrations/${adapterId}`, { method: "DELETE" });
          showSuccess(`Cleared ${adapterId} key`);
          await loadIntegrations();
        } catch (error) {
          showError(error.message);
        }
      });
    });
  }

  async function saveGenMode() {
    const mode = $("gen-mode-select")?.value;
    if (!mode) return;
    try {
      await api("/ops/integrations/settings", {
        method: "PUT",
        body: JSON.stringify({ gen_mode: mode }),
      });
      showSuccess(`Gen mode set to ${mode}`);
      await loadIntegrations();
    } catch (error) {
      showError(error.message);
    }
  }

  function suggestionDismissKey(editor, sceneId) {
    return `${editor}:${sceneId}`;
  }

  function suggestionUi(editor) {
    const prefix = editor === "hero" ? "hero" : "enrich";
    return {
      wrap: $(`${prefix}-character-suggestions`),
      ghosts: $(`${prefix}-character-ghosts`),
      chip: characterChipInstances[editor],
    };
  }

  function renderGhostSuggestions(editor, payload) {
    const ui = suggestionUi(editor);
    if (!ui.wrap || !ui.ghosts) return;
    const sceneId = payload?.scene_id;
    const dismissKey = sceneId ? suggestionDismissKey(editor, sceneId) : "";
    const suggestions = (payload?.suggestions || []).filter((row) => {
      const current = new Set((ui.chip?.getValues() || []).map((v) => v.toLowerCase()));
      return !current.has((row.name || "").toLowerCase());
    });
    if (!suggestions.length || (dismissKey && dismissedSuggestions.has(dismissKey))) {
      ui.wrap.hidden = true;
      ui.ghosts.innerHTML = "";
      return;
    }
    ui.wrap.hidden = false;
    ui.ghosts.innerHTML = suggestions.map((row) => {
      const conf = row.confidence != null ? `${Math.round(row.confidence * 100)}%` : "";
      const source = row.source ? row.source.replace("_", " ") : "";
      return `<span class="character-ghost-chip" data-name="${row.name}">
        <strong>${row.name}</strong>
        <span class="ghost-source">${source}${conf ? ` · ${conf}` : ""}</span>
      </span>`;
    }).join("");
  }

  async function fetchSceneSuggestions(editor, sceneId) {
    if (!sceneId) return;
    const generation = ++suggestGeneration;
    try {
      const data = await api(`/ops/catalog/scenes/${sceneId}/suggest-characters`, { method: "POST" });
      if (generation !== suggestGeneration) return;
      sceneSuggestionState[editor] = data;
      renderGhostSuggestions(editor, data);
    } catch (error) {
      if (generation !== suggestGeneration) return;
      sceneSuggestionState[editor] = null;
      const ui = suggestionUi(editor);
      if (ui.wrap) ui.wrap.hidden = true;
      if (ui.ghosts) ui.ghosts.innerHTML = "";
      showError(error.message);
    }
  }

  function acceptAllSuggestions(editor) {
    const payload = sceneSuggestionState[editor];
    const ui = suggestionUi(editor);
    if (!payload || !ui.chip) return;
    const current = ui.chip.getValues() || [];
    const merged = [...current];
    for (const row of payload.suggestions || []) {
      const name = row.name;
      if (!name) continue;
      if (!merged.some((v) => v.toLowerCase() === name.toLowerCase())) {
        merged.push(name);
      }
    }
    ui.chip.setValues(merged);
    renderGhostSuggestions(editor, payload);
  }

  function dismissSuggestions(editor) {
    const payload = sceneSuggestionState[editor];
    if (!payload?.scene_id) return;
    dismissedSuggestions.add(suggestionDismissKey(editor, payload.scene_id));
    const ui = suggestionUi(editor);
    if (ui.wrap) ui.wrap.hidden = true;
    if (ui.ghosts) ui.ghosts.innerHTML = "";
  }

  function refreshSuggestions(editor) {
    const sceneId = editor === "hero" ? selectedHeroId : selectedEnrichId;
    if (!sceneId) return;
    dismissedSuggestions.delete(suggestionDismissKey(editor, sceneId));
    void fetchSceneSuggestions(editor, sceneId);
  }

  function mountCharacterChips() {
    if (!window.MalibuOpsChipInput) return;
    const mount = window.MalibuOpsChipInput.mount;
    if ($("hero-characters-root") && !characterChipInstances.hero) {
      characterChipInstances.hero = mount({
        root: $("hero-characters-root"),
        inputId: "hero-characters-input",
        mode: "multi",
        placeholder: "Add character…",
        initialValues: [],
      });
    }
    if ($("enrich-characters-root") && !characterChipInstances.enrich) {
      characterChipInstances.enrich = mount({
        root: $("enrich-characters-root"),
        inputId: "enrich-characters-input",
        mode: "multi",
        placeholder: "Add character…",
        initialValues: [],
      });
    }
    if ($("field-characters-root") && !characterChipInstances.asset) {
      characterChipInstances.asset = mount({
        root: $("field-characters-root"),
        inputId: "field-characters-input",
        mode: "multi",
        placeholder: "Add character…",
        initialValues: [],
      });
    }
  }

  function bindEvents() {
    mountCharacterChips();
    $("tab-assets")?.addEventListener("click", () => setMode("assets"));
    $("tab-film")?.addEventListener("click", () => setMode("film"));
    $("tab-hero")?.addEventListener("click", () => setMode("hero"));
    $("tab-enrichment")?.addEventListener("click", () => setMode("enrichment"));
    $("tab-characters")?.addEventListener("click", () => setMode("characters"));
    $("tab-integrations")?.addEventListener("click", () => setMode("integrations"));
    $("refresh-enrichment")?.addEventListener("click", () => {
      if (selectedEnrichId) dismissedSuggestions.delete(suggestionDismissKey("enrich", selectedEnrichId));
      loadEnrichmentQueue()
        .then(() => {
          if (selectedEnrichId) void fetchSceneSuggestions("enrich", selectedEnrichId);
        })
        .catch((e) => showError(e.message));
    });
    $("apply-stubs-cell")?.addEventListener("click", () => {
      applyStubsToCell().catch((e) => showError(e.message));
    });
    $("enrich-act")?.addEventListener("change", () => {
      enrichOffset = 0;
      loadEnrichmentQueue().catch((e) => showError(e.message));
    });
    $("enrich-segment")?.addEventListener("change", () => {
      enrichOffset = 0;
      loadEnrichmentQueue().catch((e) => showError(e.message));
    });
    $("enrich-review")?.addEventListener("change", () => {
      enrichOffset = 0;
      loadEnrichmentQueue().catch((e) => showError(e.message));
    });
    $("enrich-page-prev")?.addEventListener("click", () => {
      enrichOffset = Math.max(0, enrichOffset - ENRICH_PAGE);
      loadEnrichmentQueue().catch((e) => showError(e.message));
    });
    $("enrich-page-next")?.addEventListener("click", () => {
      if (enrichOffset + ENRICH_PAGE < enrichTotal) {
        enrichOffset += ENRICH_PAGE;
        loadEnrichmentQueue().catch((e) => showError(e.message));
      }
    });
    $("enrichment-form")?.addEventListener("submit", (e) => saveEnrich(e));
    $("enrich-mark-reviewed")?.addEventListener("click", () => {
      saveEnrich(null, { markReviewed: true }).catch((e) => showError(e.message));
    });
    $("refresh-hero")?.addEventListener("click", () => {
      if (selectedHeroId) dismissedSuggestions.delete(suggestionDismissKey("hero", selectedHeroId));
      loadHeroQueue()
        .then(() => {
          if (selectedHeroId) void fetchSceneSuggestions("hero", selectedHeroId);
        })
        .catch((e) => showError(e.message));
    });
    $("hero-suggest-accept")?.addEventListener("click", () => acceptAllSuggestions("hero"));
    $("hero-suggest-dismiss")?.addEventListener("click", () => dismissSuggestions("hero"));
    $("hero-suggest-refresh")?.addEventListener("click", () => refreshSuggestions("hero"));
    $("enrich-suggest-accept")?.addEventListener("click", () => acceptAllSuggestions("enrich"));
    $("enrich-suggest-dismiss")?.addEventListener("click", () => dismissSuggestions("enrich"));
    $("enrich-suggest-refresh")?.addEventListener("click", () => refreshSuggestions("enrich"));
    $("rebootstrap-hero")?.addEventListener("click", () => {
      rebootstrapHero().catch((e) => showError(e.message));
    });
    $("hero-form")?.addEventListener("submit", (e) => saveHero(e));
    $("hero-mark-reviewed")?.addEventListener("click", () => {
      saveHero(null, { markReviewed: true }).catch((e) => showError(e.message));
    });
    $("hero-fractalizer-reject")?.addEventListener("click", () => {
      rejectHeroFractalizer().catch((e) => showError(e.message));
    });
    $("film-acts-form")?.addEventListener("submit", saveFilmActs);
    $("refresh-film-acts")?.addEventListener("click", () => {
      loadFilmStructure().catch((e) => showError(e.message));
    });
    $("save-gen-mode")?.addEventListener("click", () => {
      saveGenMode().catch((e) => showError(e.message));
    });

    document.querySelectorAll(".source-tab").forEach((tab) => {
      tab.addEventListener("click", () => setAssetType(tab.dataset.type));
    });

    $("refresh-assets")?.addEventListener("click", () => {
      loadAssets().catch((e) => showError(e.message));
    });

    $("asset-search")?.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        offset = 0;
        loadAssets().catch((e) => showError(e.message));
      }, 300);
    });

    $("review-filter")?.addEventListener("change", () => {
      offset = 0;
      loadAssets().catch((e) => showError(e.message));
    });

    $("page-prev")?.addEventListener("click", () => {
      offset = Math.max(0, offset - PAGE_SIZE);
      loadAssets().catch((e) => showError(e.message));
    });

    $("page-next")?.addEventListener("click", () => {
      if (offset + PAGE_SIZE < total) {
        offset += PAGE_SIZE;
        loadAssets().catch((e) => showError(e.message));
      }
    });

    $("asset-form")?.addEventListener("submit", saveAsset);

    $("avn-health-refresh")?.addEventListener("click", () => {
      loadAvnHealth().catch(reportAvnError);
    });
    $("avn-voice-status-btn")?.addEventListener("click", () => {
      refreshAvnVoiceStatus().catch(reportAvnError);
    });
    $("avn-voice-run-btn")?.addEventListener("click", () => {
      runAvnVoiceIdentity().catch(reportAvnError);
    });
    $("save-curator-token")?.addEventListener("click", () => {
      const input = $("curator-token-input");
      const val = (input && input.value || "").trim();
      if (!val) {
        showError("Paste the operator token, then Save.");
        return;
      }
      sessionStorage.setItem("maliburoad_operator_token", val);
      if (input) input.value = "";
      updateTokenUi();
      showSuccess("Token saved for this browser session.");
      loadAvnHealth().catch(reportAvnError);
      refreshAvnVoiceStatus().catch(reportAvnError);
    });
  }

  function operatorTokenAvn() {
    return (
      sessionStorage.getItem("maliburoad_operator_token") ||
      cfg.operatorToken ||
      ""
    ).trim();
  }

  function updateTokenUi() {
    const has = !!operatorTokenAvn();
    const badge = $("curator-token-status");
    if (badge) {
      badge.textContent = has ? "Session signed in" : "Not signed in";
      badge.className = "status-badge" + (has ? " ok" : " warn");
    }
    const card = $("curator-token-card");
    // Keep card visible when missing token so voice actions can work without Scene Scout detour
    if (card) card.hidden = has;
    const out = $("avn-voice-out");
    if (out && !has && (out.textContent === "—" || !out.textContent.trim())) {
      out.textContent =
        "Sign in above (or on Scene Scout) to run voice identity. Commercial login without pasting secrets is tracked as a follow-up PR.";
    }
  }

  function reportAvnError(e) {
    const msg = (e && e.message) || String(e);
    showError(msg);
    const out = $("avn-voice-out");
    if (out) out.textContent = "Error: " + msg;
  }

  async function avnApi(path, options = {}) {
    const token = operatorTokenAvn();
    if (!token) {
      updateTokenUi();
      throw new Error("Not signed in — paste operator token above and click Save.");
    }
    return api(path, {
      ...options,
      headers: {
        "X-Markland-Operator-Token": token,
        ...(options.headers || {}),
      },
    });
  }

  function formatVoiceJobSummary(data, actionLabel) {
    const job = (data && data.job) || data || {};
    const st = job.status || "unknown";
    const lines = [];
    lines.push(actionLabel || "Voice identity");
    lines.push("Status: " + st);
    if (job.started_at) lines.push("Started: " + job.started_at);
    if (job.completed_at) lines.push("Completed: " + job.completed_at);
    if (job.enroll_count != null) lines.push("Speakers enrolled: " + job.enroll_count);
    if (job.match_smoke_all_hit != null) {
      lines.push("Self-check: " + (job.match_smoke_all_hit ? "all passed" : "some missed"));
    }
    if (job.bank_s3) lines.push("Voice bank: " + job.bank_s3);
    if (job.error) lines.push("Error: " + job.error);
    const enrolls = Array.isArray(job.enrollments) ? job.enrollments : [];
    if (enrolls.length) {
      lines.push("");
      lines.push("Characters:");
      for (const e of enrolls) {
        const name = e.character_id || e.character || "?";
        const spk = e.canonical_spk || e.spk || "";
        const ok = e.match_self === true ? "ok" : e.match_self === false ? "miss" : "";
        const clip = e.clip_s3 ? " clip" : "";
        lines.push("  • " + name + (spk ? " (" + spk + ")" : "") + (ok ? " — " + ok : "") + clip);
      }
    }
    if (st === "never_run") {
      lines.push("");
      lines.push("No job yet — press Run voice identity.");
    }
    return lines.join("\n");
  }

  async function refreshAvnVoiceStatus() {
    const out = $("avn-voice-out");
    const btn = $("avn-voice-status-btn");
    if (btn) btn.disabled = true;
    if (out) out.textContent = "Loading voice status…";
    try {
      const data = await avnApi("/ops/catalog/avn/voice-identity/status");
      if (out) out.textContent = formatVoiceJobSummary(data, "Last voice job");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function runAvnVoiceIdentity() {
    const out = $("avn-voice-out");
    const btn = $("avn-voice-run-btn");
    if (btn) btn.disabled = true;
    if (out) out.textContent = "Starting cloud voice identity job…";
    try {
      const data = await avnApi("/ops/catalog/avn/voice-identity/run", {
        method: "POST",
        body: JSON.stringify({ dry_run: false, max_clip_sec: 4 }),
      });
      if (out) out.textContent = formatVoiceJobSummary(data, "Voice run result");
      const st = (data && data.job && data.job.status) || "";
      if (st === "COMPLETED" || st === "COMPLETED_WITH_ERRORS") {
        showSuccess(
          "Voice identity " +
            st +
            " — " +
            ((data.job && data.job.enroll_count) != null ? data.job.enroll_count : "?") +
            " speakers enrolled"
        );
      } else if (st === "FAILED") {
        showError((data.job && data.job.error) || "Voice identity job failed");
      } else if (st) {
        showSuccess("Voice identity job: " + st);
      }
    } finally {
      if (btn) btn.disabled = false;
    }
  }


  window.MalibuOpsCatalog = { onPlayheadScene };

  document.addEventListener("DOMContentLoaded", async () => {
    bindEvents();
    updateTokenUi();
    try {
      await loadSummary();
      setAssetType("still");
      if (operatorTokenAvn()) {
        await loadAvnHealth().catch(reportAvnError);
        await refreshAvnVoiceStatus().catch(reportAvnError);
      }
    } catch (error) {
      showError(error.message || "Could not load Film Ops");
    }
  });
})();