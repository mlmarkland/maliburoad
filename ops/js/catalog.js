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
  let searchTimer = null;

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

  async function api(path, options = {}) {
    const misconfigured = apiMisconfiguredMessage();
    if (misconfigured) throw new Error(misconfigured);

    let res;
    try {
      res = await fetch(`${API}${path}`, {
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
        ...options,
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
      throw new Error(err.detail || `Request failed (${res.status})`);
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

  async function loadSummary() {
    const data = await api("/ops/catalog");
    const el = $("catalog-summary");
    if (!el) return;
    el.innerHTML = `
      <h2>Catalog manifest</h2>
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

  async function selectAsset(assetId) {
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
    $("field-characters").value = joinCsv(meta.characters);
    $("field-cast").value = joinCsv(meta.cast);
    $("field-director").value = meta.director || "";

    await loadThumb(assetId);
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
        characters: splitCsv($("field-characters").value),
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

    loadAssets().catch((e) => showError(e.message));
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

  function setMode(mode) {
    const isAssets = mode === "assets";
    const isFilm = mode === "film";
    const isIntegrations = mode === "integrations";
    $("tab-assets").classList.toggle("active", isAssets);
    $("tab-film").classList.toggle("active", isFilm);
    $("tab-integrations").classList.toggle("active", isIntegrations);
    $("assets-panel").hidden = !isAssets;
    $("film-panel").hidden = !isFilm;
    $("integrations-panel").hidden = !isIntegrations;
    if (isFilm) loadFilmStructure().catch((e) => showError(e.message));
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

  function bindEvents() {
    $("tab-assets")?.addEventListener("click", () => setMode("assets"));
    $("tab-film")?.addEventListener("click", () => setMode("film"));
    $("tab-integrations")?.addEventListener("click", () => setMode("integrations"));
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
  }

  document.addEventListener("DOMContentLoaded", async () => {
    bindEvents();
    try {
      await loadSummary();
      setAssetType("still");
    } catch (error) {
      showError(error.message || "Could not load catalog ops");
    }
  });
})();