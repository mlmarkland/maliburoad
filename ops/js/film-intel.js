(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = (cfg.apiBase || "").replace(/\/$/, "");
  const TOKEN_KEY = "maliburoad_operator_token";
  const OPERATOR_HEADER = "X-Markland-Operator-Token";

  const $ = (id) => document.getElementById(id);

  let selectedHit = null;
  let statusPayload = null;
  let lastSceneHits = [];
  const rejectApi = window.MALIBU_FRACTALIZER_REJECT;
  const loopUrlBySceneId = new Map();
  const previewClipCache = new Map();
  let loopObserver = null;
  let scrubClipDuration = 0;
  let scrubClipStartSec = 0;

  function setButtonBusy(button, busy, { busyLabel, idleLabel } = {}) {
    if (!button) return;
    if (!button.dataset.idleLabel) {
      button.dataset.idleLabel = idleLabel || button.textContent.trim();
    }
    button.disabled = busy;
    button.classList.toggle("is-busy", busy);
    button.setAttribute("aria-busy", busy ? "true" : "false");
    button.textContent = busy ? (busyLabel || "Working…") : button.dataset.idleLabel;
  }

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

  function storedToken() {
    return (sessionStorage.getItem(TOKEN_KEY) || cfg.operatorToken || "").trim();
  }

  function showTokenCard(show) {
    const card = $("token-card");
    if (card) card.hidden = !show;
  }

  function saveToken() {
    const input = $("operator-token-input");
    const value = (input?.value || "").trim();
    if (!value) {
      showError("Enter an operator token.");
      return;
    }
    sessionStorage.setItem(TOKEN_KEY, value);
    showTokenCard(false);
    showSuccess("Operator token saved for this session.");
    refreshStatus();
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

    const token = storedToken();
    if (!token) {
      showTokenCard(true);
      throw new Error("Operator token required — save token above.");
    }

    let res;
    try {
      res = await fetch(`${API}${path}`, {
        headers: {
          "Content-Type": "application/json",
          [OPERATOR_HEADER]: token,
          ...(options.headers || {}),
        },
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

    if (res.status === 401) {
      sessionStorage.removeItem(TOKEN_KEY);
      showTokenCard(true);
      throw new Error("Invalid or expired operator token — re-enter above.");
    }

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      const detail = err.detail;
      const message = typeof detail === "string"
        ? detail
        : detail
          ? JSON.stringify(detail)
          : `Request failed (${res.status})`;
      throw new Error(message);
    }
    return res.json();
  }

  function setStatusBadge(status) {
    const el = $("manifest-status");
    if (!el) return;
    el.textContent = status || "—";
    el.className = "status-badge";
    if (status === "active") el.classList.add("ok");
    else if (status) el.classList.add("warn");
  }

  function renderStatus(data) {
    statusPayload = data;
    setStatusBadge(data.manifest_status);
    const intel = data.intel || {};
    if ($("indexed-count")) $("indexed-count").textContent = intel.entity_count ?? "—";
    if ($("last-run-id")) $("last-run-id").textContent = intel.last_run_id || "—";
    if ($("eval-run-id")) $("eval-run-id").textContent = data.eval_run_id || "—";
  }

  function renderSympathyMap(data) {
    const table = $("sympathy-table");
    const body = $("sympathy-body");
    const empty = $("sympathy-empty");
    if (!body) return;
    const weights = data?.character_weights || {};
    const keys = Object.keys(weights);
    if (!keys.length) {
      if (table) table.hidden = true;
      if (empty) { empty.hidden = false; empty.textContent = "No sympathy weights for this POV."; }
      return;
    }
    if (empty) empty.hidden = true;
    if (table) table.hidden = false;
    body.replaceChildren();
    for (const name of keys.sort((a, b) => weights[b] - weights[a])) {
      const row = document.createElement("tr");
      row.innerHTML = `<td>${name}</td><td>${weights[name]}</td>`;
      body.appendChild(row);
    }
  }

  async function loadSympathyMap() {
    const pov = getSelectedPov();
    try {
      const data = await api(`/ops/film/sympathy-map?pov=${encodeURIComponent(pov)}`);
      renderSympathyMap(data);
    } catch {
      renderSympathyMap(null);
    }
  }

  const presenceCache = new Map();

  function presenceChipsEl(p) {
    if (!p) return null;
    const row = document.createElement("div");
    row.className = "avn-presence-line";
    const add = (names, cls, label) => {
      for (const n of names || []) {
        const chip = document.createElement("span");
        chip.className = `avn-chip ${cls}`;
        chip.title = label;
        chip.textContent = `${n} · ${label}`;
        row.appendChild(chip);
      }
    };
    add(p.both, "avn-chip-both", "both");
    add(p.face, "avn-chip-face", "face");
    add(p.voice, "avn-chip-voice", "voice");
    return row.childNodes.length ? row : null;
  }

  async function fetchPresenceMap(ids) {
    const need = [...new Set((ids || []).filter(Boolean))].filter((id) => !presenceCache.has(id));
    if (!need.length || !storedToken()) return;
    try {
      const data = await api(
        `/ops/catalog/avn/presence?ids=${encodeURIComponent(need.slice(0, 40).join(","))}`
      );
      for (const [id, p] of Object.entries(data.scenes || {})) presenceCache.set(id, p);
    } catch {
      /* optional */
    }
  }

  function renderAvnHealth(data) {
    const metrics = $("avn-health-metrics");
    const swarm = $("avn-health-swarm");
    const example = $("avn-health-example");
    if (swarm && data.swarm) swarm.textContent = data.swarm;
    if (metrics) {
      const bind =
        data.bind_rate_pct != null
          ? `${data.bind_rate_pct}%`
          : data.bind_rate != null
            ? `${Math.round(Number(data.bind_rate) * 1000) / 10}%`
            : "—";
      const enroll = data.speakers_enrolled != null ? String(data.speakers_enrolled) : "—";
      const job = data.voice_job_status || "—";
      const en = data.last_enrich || {};
      const enrichLine =
        en.scenes_tagged != null
          ? `${en.scenes_tagged}/${en.scenes_total ?? "?"} tagged`
          : "—";
      metrics.innerHTML = "";
      const rows = [
        ["Speaker bind", bind],
        ["Voice bank enrolls", enroll],
        ["Last voice job", job],
        ["Last scene enrich", enrichLine],
      ];
      for (const [k, v] of rows) {
        const div = document.createElement("div");
        div.className = "metric-row";
        div.innerHTML = `<span>${k}</span><strong></strong>`;
        div.querySelector("strong").textContent = v;
        metrics.appendChild(div);
      }
    }
    if (example) {
      const p = data.example_scene;
      if (p?.summary) {
        example.hidden = false;
        example.replaceChildren();
        const title = document.createElement("strong");
        title.textContent = `Example ${p.scene_id || "scene-054"}`;
        const meta = document.createElement("div");
        meta.className = "scene-presence-meta";
        meta.textContent = p.summary;
        example.append(title, meta);
        const chips = presenceChipsEl(p);
        if (chips) example.appendChild(chips);
        if (p.scene_id) presenceCache.set(p.scene_id, p);
      } else {
        example.hidden = true;
      }
    }
  }

  async function loadAvnHealth() {
    if (!storedToken()) return;
    try {
      const data = await api("/ops/catalog/avn/status");
      renderAvnHealth(data);
    } catch {
      /* health optional if route not deployed yet */
    }
  }

  async function refreshStatus() {
    const button = $("refresh-status");
    setButtonBusy(button, true, { busyLabel: "Refreshing…" });
    try {
      const data = await api("/ops/film/status");
      renderStatus(data);
      await loadSympathyMap();
      await loadAvnHealth();
      showSuccess("Status updated.");
    } catch (error) {
      showError(error.message);
    } finally {
      setButtonBusy(button, false);
    }
  }

  function formatDuration(sec) {
    if (sec == null || Number.isNaN(Number(sec))) return null;
    const value = Number(sec);
    return value >= 10 ? `${value.toFixed(1)}s` : `${value.toFixed(2)}s`;
  }

  function sceneHeadline(hit) {
    const characters = (hit.characters || []).filter(Boolean);
    if (characters.length) return characters.join(", ");
    if (hit.title && !/^Scene \d+$/i.test(hit.title)) return hit.title;
    const parts = [hit.era_label, hit.segment_label, hit.act_segment].filter(Boolean);
    if (parts.length) return parts.join(" · ");
    return hit.title || hit.scene_id;
  }

  function sceneContextLine(hit) {
    const parts = [];
    if (hit.start_tc && hit.end_tc) parts.push(`${hit.start_tc} → ${hit.end_tc}`);
    const duration = formatDuration(hit.duration_sec);
    if (duration) parts.push(duration);
    if (hit.act_segment) parts.push(hit.act_segment);
    if (hit.era_label) parts.push(hit.era_label);
    if (hit.segment_label) parts.push(hit.segment_label);
    parts.push(hit.scene_id);
    if (hit.score != null) parts.push(`score ${Number(hit.score).toFixed(2)}`);
    if (hit.hero_rank != null) parts.push(`hero #${hit.hero_rank}`);
    return parts.join(" · ");
  }

  function sceneSummary(hit) {
    if (hit.decode_blurb) return hit.decode_blurb;
    const bits = [];
    if ((hit.characters || []).length) bits.push(`Characters: ${hit.characters.join(", ")}`);
    if ((hit.mood_tags || []).length) bits.push(`Mood: ${hit.mood_tags.join(", ")}`);
    if ((hit.locations || []).length) bits.push(`Location: ${hit.locations.join(", ")}`);
    if (hit.start_tc) bits.push(`Playhead ${hit.start_tc}`);
    return bits.join(" — ") || "No enrichment blurb yet for this scene.";
  }

  function parseTc(tc) {
    const m = /^(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,3}))?$/.exec((tc || "").trim());
    if (!m) return 0;
    const base = Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]);
    const frac = m[4] ? Number(m[4].padEnd(3, "0").slice(0, 3)) / 1000 : 0;
    return base + frac;
  }

  function formatTc(seconds) {
    const total = Math.max(0, Number(seconds) || 0);
    const h = Math.floor(total / 3600);
    const rem = total % 3600;
    const m = Math.floor(rem / 60);
    const s = rem % 60;
    const whole = Math.floor(s);
    const ms = Math.round((s - whole) * 1000);
    if (ms > 0) return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}.${String(ms).padStart(3, "0").slice(0, 3)}`;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}`;
  }

  function createLoopVideo(url, { small = true } = {}) {
    const wrap = document.createElement("div");
    wrap.className = `scene-loop-wrap ${small ? "scene-loop-wrap--sm" : "scene-loop-wrap--lg"}`;
    const video = document.createElement("video");
    video.className = "scene-loop";
    video.muted = true;
    video.loop = true;
    video.playsInline = true;
    video.preload = "none";
    video.src = url;
    wrap.appendChild(video);
    if (loopObserver) loopObserver.observe(wrap);
    return { wrap, video };
  }

  async function loadLoopUrls(sceneIds) {
    loopUrlBySceneId.clear();
    if (!sceneIds.length) return;
    const ids = sceneIds.slice(0, 24).join(",");
    try {
      const data = await api(`/fan/assets/loop-previews?ids=${encodeURIComponent(ids)}`);
      for (const row of data.loops || []) {
        if (row.asset_id && row.url) loopUrlBySceneId.set(row.asset_id, row.url);
      }
    } catch {
      /* fall back to thumbs per row */
    }
  }

  async function loadSceneThumbFallback(container, sceneId) {
    await loadSceneThumb(container, sceneId);
  }

  function mountResultPreview(container, sceneId) {
    const url = loopUrlBySceneId.get(sceneId);
    if (!url) {
      container.className = "scene-thumb-wrap";
      void loadSceneThumbFallback(container, sceneId);
      return;
    }
    const { wrap, video } = createLoopVideo(url, { small: true });
    video.addEventListener("error", () => {
      container.replaceChildren();
      container.className = "scene-thumb-wrap";
      void loadSceneThumbFallback(container, sceneId);
    });
    container.replaceChildren(wrap);
  }

  function ensureLoopObserver() {
    if (loopObserver) return;
    loopObserver = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          const video = entry.target.querySelector("video.scene-loop");
          if (!video) continue;
          if (entry.isIntersecting && entry.intersectionRatio >= 0.35) {
            void video.play().catch(() => {});
          } else {
            video.pause();
          }
        }
      },
      { threshold: [0, 0.35, 1] }
    );
  }

  function bindRejectLoop(hit) {
    const wrap = $("reject-loop-wrap");
    const video = $("reject-loop-video");
    const playBtn = $("reject-loop-play");
    if (!wrap || !video) return;
    const url = loopUrlBySceneId.get(hit.scene_id);
    wrap.hidden = !url;
    if (!url) return;
    video.src = url;
    video.currentTime = 0;
    void video.play().catch(() => {
      if (playBtn) playBtn.hidden = false;
    });
    if (playBtn) {
      playBtn.hidden = true;
      playBtn.onclick = () => void video.play().catch(() => showError("Could not start playback."));
    }
  }

  function resetScrubPanel() {
    for (const id of [
      "reject-scrub-video-wrap",
      "reject-scrub-transport",
      "reject-scrub-playhead-row",
      "reject-scrub-loop-wrap",
    ]) {
      const el = $(id);
      if (el) el.hidden = true;
    }
    const status = $("reject-scrub-status");
    if (status) {
      status.textContent = "Opens a seekable clip for frame-level verify.";
      status.hidden = false;
    }
    const video = $("reject-scrub-video");
    if (video) {
      video.pause();
      video.removeAttribute("src");
      video.load();
    }
    scrubClipDuration = 0;
    scrubClipStartSec = 0;
  }

  async function loadScrubClip(hit) {
    const cacheKey = `${hit.scene_id}|${hit.start_tc}|${hit.end_tc}`;
    const status = $("reject-scrub-status");
    const videoWrap = $("reject-scrub-video-wrap");
    const transport = $("reject-scrub-transport");
    const playheadRow = $("reject-scrub-playhead-row");
    const loopWrap = $("reject-scrub-loop-wrap");
    const video = $("reject-scrub-video");
    if (!hit.start_tc || !hit.end_tc || !video) return;

    if (status) {
      status.textContent = "Generating preview…";
      status.hidden = false;
    }

    let clip = previewClipCache.get(cacheKey);
    if (!clip) {
      try {
        const params = new URLSearchParams({ start_tc: hit.start_tc, end_tc: hit.end_tc });
        clip = await api(`/fan/assets/${encodeURIComponent(hit.scene_id)}/preview-clip?${params}`);
        previewClipCache.set(cacheKey, clip);
      } catch (error) {
        if (status) status.textContent = error.message || "Scrub unavailable.";
        return;
      }
    }

    scrubClipStartSec = parseTc(hit.start_tc);
    scrubClipDuration = Number(clip.duration_sec) || Math.max(0, parseTc(hit.end_tc) - scrubClipStartSec);
    video.src = clip.url;
    video.currentTime = 0;
    if (status) status.hidden = true;
    if (videoWrap) videoWrap.hidden = false;
    if (transport) transport.hidden = false;
    if (playheadRow) playheadRow.hidden = false;
    if (loopWrap) loopWrap.hidden = false;
    syncScrubPlayhead(0);
  }

  function syncScrubPlayhead(offsetSec) {
    const playhead = $("reject-scrub-playhead");
    const range = $("reject-scrub-range");
    if (playhead) playhead.textContent = formatTc(scrubClipStartSec + offsetSec);
    if (range && scrubClipDuration > 0 && !range.matches(":active")) {
      range.value = String((offsetSec / scrubClipDuration) * 1000);
    }
  }

  function bindScrubTransport(hit) {
    const details = $("reject-scrub-details");
    const video = $("reject-scrub-video");
    const range = $("reject-scrub-range");
    const loopCb = $("reject-scrub-loop");
    if (!details || details.dataset.bound === "1") return;
    details.dataset.bound = "1";

    details.addEventListener("toggle", () => {
      if (!details.open || !selectedHit) return;
      void loadScrubClip(selectedHit);
    });

    video?.addEventListener("timeupdate", () => {
      if (!video || scrubClipDuration <= 0) return;
      syncScrubPlayhead(video.currentTime || 0);
      if (loopCb?.checked && (video.currentTime || 0) >= scrubClipDuration - 0.05) {
        video.currentTime = 0;
      }
    });

    range?.addEventListener("input", () => {
      if (!video || scrubClipDuration <= 0) return;
      const pct = Number(range.value) / 1000;
      video.currentTime = pct * scrubClipDuration;
      syncScrubPlayhead(video.currentTime);
    });

    $("reject-scrub-back")?.addEventListener("click", () => {
      if (!video) return;
      video.currentTime = Math.max(0, (video.currentTime || 0) - 1);
    });
    $("reject-scrub-fwd")?.addEventListener("click", () => {
      if (!video || scrubClipDuration <= 0) return;
      video.currentTime = Math.min(scrubClipDuration, (video.currentTime || 0) + 1);
    });
  }

  async function loadSceneThumb(container, sceneId) {
    if (!container || !sceneId) return;
    try {
      const data = await api(`/fan/assets/${encodeURIComponent(sceneId)}/thumb`);
      if (!data?.url) return;
      const img = document.createElement("img");
      img.src = data.url;
      img.alt = `Preview for ${sceneId}`;
      img.className = "scene-thumb";
      img.loading = "lazy";
      container.replaceChildren(img);
    } catch {
      container.replaceChildren();
      const placeholder = document.createElement("span");
      placeholder.className = "scene-thumb-placeholder";
      placeholder.textContent = "No preview";
      container.appendChild(placeholder);
    }
  }

  function getSelectedPov() {
    const checked = document.querySelector('input[name="pov-frame"]:checked');
    return checked?.value || "audience";
  }

  function filterHitsByPov(hits, pov) {
    if (!pov || pov === "all") return hits;
    return hits.filter((hit) => {
      const claims = hit.protagonist_claims || hit.pov_claims || [];
      if (!claims.length) return true;
      return claims.some((c) => c.pov === pov || c.pov === "all");
    });
  }

  async function loadProvenance(sceneId) {
    const details = $("reject-provenance-details");
    const body = $("reject-provenance-body");
    if (!details || !body) return;
    try {
      const data = await api(`/ops/film/provenance/${encodeURIComponent(sceneId)}`);
      body.textContent = JSON.stringify(data, null, 2);
      details.hidden = false;
    } catch {
      details.hidden = true;
    }
  }

  function renderSceneResults(hits) {
    const list = $("scene-results");
    if (!list) return;
    const pov = getSelectedPov();
    const filtered = filterHitsByPov(hits, pov);
    list.replaceChildren();
    if (!filtered.length) {
      const empty = document.createElement("li");
      empty.className = "placeholder";
      empty.textContent = "No matching scenes.";
      list.appendChild(empty);
      return;
    }

    for (const hit of filtered) {
      const item = document.createElement("li");
      item.className = "scene-result-item";

      const body = document.createElement("div");
      body.className = "scene-result-body";

      const thumb = document.createElement("div");
      thumb.className = "scene-thumb-wrap";
      mountResultPreview(thumb, hit.scene_id);

      const copy = document.createElement("div");
      copy.className = "scene-result-copy";

      const title = document.createElement("strong");
      title.className = "scene-result-title";
      title.textContent = sceneHeadline(hit);

      const meta = document.createElement("span");
      meta.className = "scene-meta";
      meta.textContent = sceneContextLine(hit);

      const blurb = document.createElement("p");
      blurb.className = "scene-blurb";
      blurb.textContent = sceneSummary(hit);

      if ((hit.characters || []).length) {
        const chips = document.createElement("div");
        chips.className = "scene-chips";
        for (const name of hit.characters) {
          const chip = document.createElement("span");
          chip.className = "scene-chip";
          chip.textContent = name;
          chips.appendChild(chip);
        }
        copy.append(title, meta, blurb, chips);
      } else {
        copy.append(title, meta, blurb);
      }

      const presence = presenceChipsEl(presenceCache.get(hit.scene_id));
      if (presence) {
        const pwrap = document.createElement("div");
        pwrap.className = "scene-result-meta";
        if (presenceCache.get(hit.scene_id)?.summary) {
          const s = document.createElement("div");
          s.className = "scene-presence-meta";
          s.textContent = presenceCache.get(hit.scene_id).summary;
          pwrap.appendChild(s);
        }
        pwrap.appendChild(presence);
        copy.appendChild(pwrap);
      }

      body.append(thumb, copy);
      item.appendChild(body);

      const rejectBtn = document.createElement("button");
      rejectBtn.type = "button";
      rejectBtn.className = "btn btn-secondary btn-sm";
      rejectBtn.textContent = "Reject";
      rejectBtn.addEventListener("click", () => selectHit(hit));
      item.appendChild(rejectBtn);
      list.appendChild(item);
    }
  }

  async function searchScenes() {
    const query = ($("scene-query")?.value || "").trim();
    if (!query) {
      showError("Enter a search query.");
      return;
    }
    const limit = Number($("scene-limit")?.value || 5);
    try {
      const data = await api("/ops/film/retrieve", {
        method: "POST",
        body: JSON.stringify({ query, limit }),
      });
      const hits = data.hits || [];
      lastSceneHits = hits;
      ensureLoopObserver();
      const ids = hits.map((h) => h.scene_id).filter(Boolean);
      await loadLoopUrls(ids);
      await fetchPresenceMap(ids);
      renderSceneResults(hits);
      showSuccess(`Found ${data.hit_count ?? 0} scene(s).`);
    } catch (error) {
      showError(error.message);
    }
  }

  function selectHit(hit) {
    selectedHit = hit;
    const noSel = $("no-scene-selection");
    const form = $("reject-form");
    if (noSel) noSel.hidden = true;
    if (form) form.hidden = false;
    if ($("reject-entity-id")) $("reject-entity-id").textContent = hit.scene_id;
    if ($("reject-title")) $("reject-title").textContent = hit.title || "—";
    if ($("reject-score")) $("reject-score").textContent = hit.score ?? "—";
    if ($("reject-reason")) $("reject-reason").value = "";
    bindRejectLoop(hit);
    resetScrubPanel();
    const details = $("reject-scrub-details");
    if (details) details.open = false;
    loadProvenance(hit.scene_id);
  }

  function clearRejectSelection() {
    selectedHit = null;
    const noSel = $("no-scene-selection");
    const form = $("reject-form");
    if (noSel) noSel.hidden = false;
    if (form) form.hidden = true;
    const wrap = $("reject-loop-wrap");
    const video = $("reject-loop-video");
    if (video) {
      video.pause();
      video.removeAttribute("src");
    }
    if (wrap) wrap.hidden = true;
    resetScrubPanel();
  }

  async function submitReject() {
    if (!selectedHit) {
      showError("Select a scene first.");
      return;
    }
    const reason = ($("reject-reason")?.value || "").trim();
    const structured = rejectApi?.parseStructuredFromForm?.($("reject-form")) || null;
    if (!reason && !structured) {
      showError("Enter an NLP reason or structured correction.");
      return;
    }
    const slot = $("reject-slot")?.value || "rank.hitl";
    const artifactType = $("reject-artifact-type")?.value || "hero_candidate";
    const agentRunId = statusPayload?.intel?.last_run_id || statusPayload?.eval_run_id || null;
    const body = rejectApi?.buildRejectBody?.({
      slot,
      entityId: selectedHit.scene_id,
      artifactType,
      reason,
      structured,
      agentRunId,
    }) || {
      slot,
      entity_id: selectedHit.scene_id,
      artifact_type: artifactType,
      reason,
    };

    try {
      const result = rejectApi
        ? await rejectApi.submitFractalizerReject(api, body)
        : await api("/ops/film/reject", { method: "POST", body: JSON.stringify(body) });
      rejectApi?.renderIntentPreview?.($("reject-intent-preview"), result);
      showSuccess(`Rejected ${selectedHit.scene_id}.`);
      clearRejectSelection();
    } catch (error) {
      showError(error.message);
    }
  }

  function bindEvents() {
    bindScrubTransport();
    $("save-operator-token")?.addEventListener("click", saveToken);
    $("refresh-status")?.addEventListener("click", refreshStatus);
    $("search-scenes")?.addEventListener("click", searchScenes);
    $("scene-query")?.addEventListener("keydown", (event) => {
      if (event.key === "Enter") searchScenes();
    });
    $("submit-reject")?.addEventListener("click", submitReject);
    $("cancel-reject")?.addEventListener("click", clearRejectSelection);
    document.querySelectorAll('input[name="pov-frame"]').forEach((input) => {
      input.addEventListener("change", () => {
        if (lastSceneHits.length) renderSceneResults(lastSceneHits);
        loadSympathyMap();
      });
    });
  }

  function init() {
    bindEvents();
    if (!storedToken()) {
      showTokenCard(true);
      return;
    }
    refreshStatus();
  }

  init();
})();