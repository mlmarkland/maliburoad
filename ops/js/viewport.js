(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = cfg.apiBase || "";
  const $ = (id) => document.getElementById(id);

  let playback = null;
  let rafId = null;
  let padSec = 3;
  let loadPromise = null;
  let playbackUrl = null;
  let lastPlayheadSceneId = null;
  let viewportCharacterChip = null;
  let sceneLoopEnabled = sessionStorage.getItem("maliburoad_viewport_scene_loop") === "1";
  const LOOP_END_EPSILON = 0.08;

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

  async function api(path, options = {}) {
    if (!API) throw new Error("Ops API URL is missing — set apiBase in js/config.js.");
    const res = await fetch(`${API}${path}`, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Request failed (${res.status})`);
    }
    return res.json();
  }

  function parseTc(tc) {
    const match = String(tc || "").trim().match(/^(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,3}))?$/);
    if (!match) return 0;
    const [, h, m, s, frac] = match;
    let sec = Number(h) * 3600 + Number(m) * 60 + Number(s);
    if (frac) sec += Number(frac.padEnd(3, "0").slice(0, 3)) / 1000;
    return sec;
  }

  function formatTc(seconds) {
    const total = Math.max(0, Number(seconds) || 0);
    const h = Math.floor(total / 3600);
    const rem = total % 3600;
    const m = Math.floor(rem / 60);
    const s = rem % 60;
    const whole = Math.floor(s);
    const ms = Math.round((s - whole) * 1000);
    if (ms) return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}.${String(ms).padStart(3, "0")}`;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}`;
  }

  function currentTc() {
    const video = $("viewport-video");
    if (!video) return "00:00:00";
    return formatTc(video.currentTime || 0);
  }

  function defaultSliceAround(sec) {
    const dur = playback?.duration_sec || 5914;
    const start = Math.max(0, sec - padSec);
    const end = Math.min(dur, sec + padSec);
    return { start_tc: formatTc(start), end_tc: formatTc(end) };
  }

  function syncPlayheadFields(secOverride) {
    const video = $("viewport-video");
    if (!video) return;
    const sec = Number.isFinite(secOverride) ? secOverride : (video.currentTime || 0);
    const tc = formatTc(sec);
    const playhead = $("viewport-playhead");
    if (playhead) playhead.textContent = tc;
    const slice = defaultSliceAround(sec);
    const inEl = $("viewport-in-tc");
    const outEl = $("viewport-out-tc");
    if (inEl && !inEl.dataset.touched) inEl.value = slice.start_tc;
    if (outEl && !outEl.dataset.touched) outEl.value = slice.end_tc;
    updateMarkerHighlight(sec);
    updateSceneFromPlayhead(sec);
    const scrub = $("viewport-scrub");
    if (scrub && playback?.duration_sec && !scrub.matches(":active")) {
      scrub.value = String((sec / playback.duration_sec) * 1000);
    }
  }

  function updateMarkerHighlight(sec) {
    const list = $("viewport-marker-list");
    if (!list || !playback?.hero_markers) return;
    list.querySelectorAll(".viewport-marker").forEach((el) => {
      const start = parseTc(el.dataset.start);
      const end = parseTc(el.dataset.end);
      el.classList.toggle("active", sec >= start && sec < end);
    });
  }

  function renderMarkers() {
    const list = $("viewport-marker-list");
    if (!list) return;
    list.innerHTML = "";
    const markers = playback?.hero_markers || [];
    if (!markers.length) {
      list.innerHTML = '<li class="placeholder">No hero scenes yet.</li>';
      return;
    }
    for (const marker of markers) {
      const li = document.createElement("li");
      li.className = "viewport-marker";
      li.dataset.start = marker.start_tc || "";
      li.dataset.end = marker.end_tc || "";
      li.innerHTML = `
        <button type="button" class="bundle-link" data-seek="${parseTc(marker.start_tc)}">
          <strong>${marker.title || marker.id}</strong>
          <span class="placeholder">${marker.start_tc} → ${marker.end_tc}</span>
        </button>`;
      li.querySelector("button").addEventListener("click", () => seekTo(parseTc(marker.start_tc)));
      list.appendChild(li);
    }
  }

  function mountViewportCharacterChip() {
    if (viewportCharacterChip || !window.MalibuOpsChipInput) return;
    const root = $("viewport-character-root");
    if (!root) return;
    viewportCharacterChip = window.MalibuOpsChipInput.mount({
      root,
      inputId: "viewport-character-input",
      mode: "single",
      valueKey: "character_id",
      displayKey: "name",
      placeholder: "Search character…",
    });
  }

  function renderCharacterControls() {
    mountViewportCharacterChip();
    const slotSel = $("viewport-slot");
    if (!slotSel) return;
    const prevChar = viewportCharacterChip?.getValues() || "";
    if (viewportCharacterChip && prevChar) {
      const row = (playback?.characters || []).find((c) => c.id === prevChar);
      if (row) {
        const label = row.actor_name
          ? `${row.display_name} (${row.actor_name})`
          : (row.display_name || row.id);
        viewportCharacterChip.setSingle(row.id, label);
      }
    }
    slotSel.innerHTML = "";
    for (const slot of playback?.tier_a_slots || []) {
      const opt = document.createElement("option");
      opt.value = slot.slot_id;
      opt.textContent = slot.label || slot.slot_id;
      slotSel.appendChild(opt);
    }
  }

  function renderMeta() {
    const meta = $("viewport-meta");
    if (!meta || !playback) return;
    meta.innerHTML = `
      <div class="metric-row"><span>Duration</span><strong>${playback.duration_tc || "—"}</strong></div>
      <div class="metric-row"><span>Hero markers</span><strong>${(playback.hero_markers || []).length}</strong></div>`;
  }

  function seekTo(sec) {
    const video = $("viewport-video");
    if (!video) return;
    video.currentTime = Math.max(0, sec);
    syncPlayheadFields();
  }

  function sceneAtSec(sec) {
    const markers = playback?.scene_markers || [];
    if (!markers.length) return null;
    let lo = 0;
    let hi = markers.length - 1;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      if (markers[mid].start_sec <= sec) lo = mid + 1;
      else hi = mid - 1;
    }
    const candidate = markers[hi];
    if (candidate && sec >= candidate.start_sec && sec < candidate.end_sec) {
      return candidate;
    }
    return null;
  }

  function sceneContextTitle(scene) {
    const era = scene?.era_label;
    const segment = scene?.segment_label;
    const browse = era && segment ? `${era} · ${segment}` : (era || segment || "");
    const title = scene?.title || "";
    if (browse && title) return `${browse} — ${title}`;
    return browse || title || "";
  }

  function resolveLoopRange(sceneOverride) {
    const inTc = $("viewport-in-tc")?.value?.trim();
    const outTc = $("viewport-out-tc")?.value?.trim();
    if (inTc && outTc) {
      const startSec = parseTc(inTc);
      const endSec = parseTc(outTc);
      if (endSec > startSec) {
        return { startSec, endSec, start_tc: inTc, end_tc: outTc, sceneId: sceneOverride?.id || null };
      }
    }
    const scene = sceneOverride || getSceneAtPlayhead();
    if (!scene?.start_sec && scene?.start_tc) {
      scene = { ...scene, start_sec: parseTc(scene.start_tc), end_sec: parseTc(scene.end_tc) };
    }
    if (scene?.start_sec != null && scene?.end_sec != null && scene.end_sec > scene.start_sec) {
      return {
        startSec: scene.start_sec,
        endSec: scene.end_sec,
        start_tc: scene.start_tc,
        end_tc: scene.end_tc,
        sceneId: scene.id || null,
      };
    }
    return null;
  }

  function syncLoopUi() {
    const toggle = $("viewport-loop-scene");
    if (toggle) toggle.checked = sceneLoopEnabled;
    const wrap = $("viewport-scene-context");
    const range = sceneLoopEnabled ? resolveLoopRange() : null;
    wrap?.classList.toggle("viewport-scene-looping", !!(sceneLoopEnabled && range));
    let badge = wrap?.querySelector(".viewport-loop-badge");
    if (sceneLoopEnabled && range) {
      if (!badge && wrap) {
        badge = document.createElement("span");
        badge.className = "viewport-loop-badge";
        wrap.appendChild(badge);
      }
      if (badge) badge.textContent = `Loop ${range.start_tc} → ${range.end_tc}`;
    } else if (badge) {
      badge.remove();
    }
    const playBtn = $("viewport-play-scene");
    if (playBtn) playBtn.disabled = !resolveLoopRange();
  }

  function setSceneLoopEnabled(enabled) {
    sceneLoopEnabled = !!enabled;
    sessionStorage.setItem("maliburoad_viewport_scene_loop", sceneLoopEnabled ? "1" : "0");
    syncLoopUi();
  }

  function enforceSceneLoop() {
    if (!sceneLoopEnabled) return;
    const video = $("viewport-video");
    if (!video || video.paused) return;
    const range = resolveLoopRange();
    if (!range) {
      setSceneLoopEnabled(false);
      return;
    }
    const t = video.currentTime || 0;
    if (t >= range.endSec - LOOP_END_EPSILON) {
      video.currentTime = range.startSec;
      syncPlayheadFields(range.startSec);
    } else if (t < range.startSec) {
      video.currentTime = range.startSec;
      syncPlayheadFields(range.startSec);
    }
  }

  function playSceneLoop() {
    const range = resolveLoopRange();
    if (!range) {
      showError("No scene range — select a scene or set In/Out timecodes.");
      return;
    }
    const video = $("viewport-video");
    if (!video) return;
    setSceneLoopEnabled(true);
    video.currentTime = range.startSec;
    syncPlayheadFields(range.startSec);
    void video.play().catch(() => showError("Could not start playback — interact with the video first if autoplay is blocked."));
  }

  function setSceneContext(scene, { gap = false, playheadTc } = {}) {
    const wrap = $("viewport-scene-context");
    if (!wrap) return;
    const idEl = $("viewport-scene-id");
    const titleEl = $("viewport-scene-title");
    const rangeEl = $("viewport-scene-range");
    const labelEl = wrap.querySelector(".viewport-scene-label");
    wrap.classList.toggle("viewport-scene-gap", !!gap);

    if (!scene?.id) {
      if (labelEl) labelEl.textContent = "At playhead";
      if (idEl) idEl.textContent = "—";
      if (titleEl) titleEl.textContent = gap ? "Between catalog scenes" : "";
      if (rangeEl) rangeEl.textContent = playheadTc || "";
      return;
    }

    if (labelEl) labelEl.textContent = scene.hero_scene ? "Scene · hero" : "Scene";
    if (idEl) idEl.textContent = scene.id;
    if (titleEl) titleEl.textContent = sceneContextTitle(scene);
    if (rangeEl) {
      const slice = scene.start_tc && scene.end_tc
        ? `${scene.start_tc} → ${scene.end_tc}`
        : (scene.start_tc || "");
      rangeEl.textContent = playheadTc && slice
        ? `${slice} · @ ${playheadTc}`
        : (slice || playheadTc || "");
    }
    syncLoopUi();
  }

  function notifyPlayheadScene(scene) {
    const sceneId = scene?.id || null;
    if (sceneId === lastPlayheadSceneId) return;
    lastPlayheadSceneId = sceneId;
    window.MalibuOpsCatalog?.onPlayheadScene?.(scene);
  }

  function updateSceneFromPlayhead(sec) {
    const scene = sceneAtSec(sec);
    const tc = formatTc(sec);
    if (scene) {
      setSceneContext(scene, { playheadTc: tc });
      notifyPlayheadScene(scene);
    } else {
      setSceneContext(null, { gap: true, playheadTc: tc });
      notifyPlayheadScene(null);
    }
  }

  function focusScene(scene) {
    if (!scene) return;
    if (scene.start_tc) {
      seekTo(parseTc(scene.start_tc));
      const inEl = $("viewport-in-tc");
      const outEl = $("viewport-out-tc");
      if (inEl) {
        inEl.value = scene.start_tc;
        delete inEl.dataset.touched;
      }
      if (outEl && scene.end_tc) {
        outEl.value = scene.end_tc;
        delete outEl.dataset.touched;
      }
      updateSceneFromPlayhead(parseTc(scene.start_tc));
    }
    syncLoopUi();
  }

  function setDockVisible(visible) {
    const dock = $("viewport-dock");
    if (!dock) return;
    dock.classList.toggle("viewport-dock--hidden", !visible);
  }

  function bindVideo() {
    const video = $("viewport-video");
    const scrub = $("viewport-scrub");
    if (!video) return;

    const tick = () => {
      syncPlayheadFields();
      rafId = requestAnimationFrame(tick);
    };
    video.addEventListener("play", () => {
      if (!rafId) rafId = requestAnimationFrame(tick);
    });
    video.addEventListener("pause", () => {
      if (rafId) cancelAnimationFrame(rafId);
      rafId = null;
      syncPlayheadFields();
    });
    video.addEventListener("seeked", syncPlayheadFields);
    video.addEventListener("loadedmetadata", syncPlayheadFields);
    video.addEventListener("timeupdate", enforceSceneLoop);

    scrub?.addEventListener("input", () => {
      if (!playback?.duration_sec) return;
      const pct = Number(scrub.value) / 1000;
      const sec = pct * playback.duration_sec;
      video.currentTime = sec;
      syncPlayheadFields(sec);
    });

    $("viewport-step-back")?.addEventListener("click", () => seekTo((video.currentTime || 0) - 1));
    $("viewport-step-fwd")?.addEventListener("click", () => seekTo((video.currentTime || 0) + 1));
    $("viewport-jump-go")?.addEventListener("click", () => {
      const raw = $("viewport-jump-tc")?.value?.trim();
      if (!raw) return;
      seekTo(parseTc(raw));
    });
  }

  async function loadPlayback({ force = false } = {}) {
    if (loadPromise && !force) return loadPromise;

    loadPromise = (async () => {
      const status = $("viewport-status");
      if (status && !playback) status.textContent = "Loading film source…";
      playback = await api("/ops/catalog/viewport");
      padSec = playback.default_hero_pad_sec || 3;
      const video = $("viewport-video");
      if (video && playback.playback_url) {
        if (force || playback.playback_url !== playbackUrl) {
          const savedTime = video.currentTime || 0;
          playbackUrl = playback.playback_url;
          video.src = playback.playback_url;
          video.load();
          if (savedTime > 0) {
            video.addEventListener("loadedmetadata", () => {
              video.currentTime = savedTime;
              syncPlayheadFields();
            }, { once: true });
          }
        }
      }
      renderMeta();
      renderMarkers();
      renderCharacterControls();
      if (status) {
        status.textContent = "Anchored — switch tabs without losing playhead.";
      }
      syncPlayheadFields();
      return playback;
    })();

    try {
      return await loadPromise;
    } catch (err) {
      loadPromise = null;
      throw err;
    }
  }

  function ensureLoaded() {
    return loadPlayback().catch((e) => showError(e.message));
  }

  async function refreshPlayback() {
    loadPromise = null;
    const video = $("viewport-video");
    const savedTime = video?.currentTime || 0;
    await loadPlayback({ force: true });
    if (video && savedTime > 0) {
      video.currentTime = savedTime;
      syncPlayheadFields();
    }
  }

  async function markHero() {
    const inTc = $("viewport-in-tc")?.value?.trim();
    const outTc = $("viewport-out-tc")?.value?.trim();
    const title = $("viewport-hero-title")?.value?.trim() || undefined;
    const body = {
      timecode: currentTc(),
      start_tc: inTc || undefined,
      end_tc: outTc || undefined,
      title,
    };
    const data = await api("/ops/catalog/viewport/mark-hero", {
      method: "POST",
      body: JSON.stringify(body),
    });
    const video = $("viewport-video");
    const savedTime = video?.currentTime || 0;
    loadPromise = null;
    await loadPlayback({ force: false });
    playback = await api("/ops/catalog/viewport");
    renderMarkers();
    renderMeta();
    if (video) {
      video.currentTime = savedTime;
      syncPlayheadFields();
    }
    if (data.asset) focusScene(data.asset);
    showSuccess(data.created ? `Created hero ${data.asset.id}` : `Updated hero ${data.asset.id}`);
  }

  async function captureAnchor() {
    const characterId = viewportCharacterChip?.getValues() || "";
    const slotId = $("viewport-slot")?.value;
    if (!characterId || !slotId) throw new Error("Select character and anchor slot");
    const data = await api("/ops/catalog/viewport/capture-frame", {
      method: "POST",
      body: JSON.stringify({
        timecode: currentTc(),
        character_id: characterId,
        slot_id: slotId,
      }),
    });
    const preview = $("viewport-capture-preview");
    if (preview) {
      preview.hidden = false;
      preview.innerHTML = `<img src="${data.preview_url}" alt="Captured anchor" class="viewport-capture-img">`;
    }
    const note = data.ffmpeg ? "" : " (stub frame — FFmpeg unavailable in API runtime)";
    showSuccess(`Anchor saved: ${data.slot_id} @ ${data.timecode}${note}`);
    if (window.MalibuOpsCharacters?.refresh) {
      await window.MalibuOpsCharacters.refresh();
    }
  }

  function bindLoopControls() {
    $("viewport-loop-scene")?.addEventListener("change", (ev) => {
      if (ev.target.checked && !resolveLoopRange()) {
        ev.target.checked = false;
        showError("No scene range to loop — select a scene in the editor first.");
        return;
      }
      setSceneLoopEnabled(ev.target.checked);
    });
    $("viewport-play-scene")?.addEventListener("click", () => playSceneLoop());
    syncLoopUi();
  }

  function bindFormTouches() {
    $("viewport-in-tc")?.addEventListener("input", (ev) => { ev.target.dataset.touched = "1"; syncLoopUi(); });
    $("viewport-out-tc")?.addEventListener("input", (ev) => { ev.target.dataset.touched = "1"; syncLoopUi(); });
    $("viewport-reset-slice")?.addEventListener("click", () => {
      const inEl = $("viewport-in-tc");
      const outEl = $("viewport-out-tc");
      if (inEl) delete inEl.dataset.touched;
      if (outEl) delete outEl.dataset.touched;
      syncPlayheadFields();
      syncLoopUi();
    });
  }

  function bindDockToggle() {
    const dock = $("viewport-dock");
    const btn = $("viewport-dock-toggle");
    if (!dock || !btn) return;
    const collapsed = sessionStorage.getItem("maliburoad_viewport_collapsed") === "1";
    if (collapsed) dock.classList.add("viewport-dock--collapsed");
    btn.textContent = collapsed ? "▶" : "◀";
    btn.addEventListener("click", () => {
      const isCollapsed = dock.classList.toggle("viewport-dock--collapsed");
      sessionStorage.setItem("maliburoad_viewport_collapsed", isCollapsed ? "1" : "0");
      btn.textContent = isCollapsed ? "▶" : "◀";
    });
  }

  function getSceneAtPlayhead() {
    const video = $("viewport-video");
    if (!video || !playback) return null;
    return sceneAtSec(video.currentTime || 0);
  }

  window.MalibuOpsViewport = {
    ensureLoaded,
    refreshPlayback,
    focusScene,
    getSceneAtPlayhead,
    seekToTc: (tc) => seekTo(parseTc(tc)),
    setDockVisible,
    markHero: () => markHero().catch((e) => showError(e.message)),
    captureAnchor: () => captureAnchor().catch((e) => showError(e.message)),
  };

  document.addEventListener("DOMContentLoaded", () => {
    bindVideo();
    bindFormTouches();
    bindLoopControls();
    bindDockToggle();
    $("viewport-mark-hero")?.addEventListener("click", () => void window.MalibuOpsViewport.markHero());
    $("viewport-capture")?.addEventListener("click", () => void window.MalibuOpsViewport.captureAnchor());
    $("refresh-viewport")?.addEventListener("click", () => void refreshPlayback().catch((e) => showError(e.message)));
    if (!$("viewport-dock")?.classList.contains("viewport-dock--hidden")) {
      void ensureLoaded();
    }
  });
})();