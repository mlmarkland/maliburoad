(function () {
  const cfg = window.MALIBUROAD_CONFIG || {};
  const API = cfg.apiBase || "";
  const GALLERY_PAGE_SIZE = 9;
  const QUICK_SCENE_LIMIT = 7;
  const MAX_SLICE_SEC = 60;
  const MIN_SLICE_SEC = 1;

  const STYLE_PACKS = [
    {
      id: "pack-noir-share",
      label: "Share-ready noir",
      lanes: {
        still: { template_id: "meme_card", style_id: "noir", aspect: "1:1" },
        onesheet: { template_id: "poster_style", style_id: "neo_noir", aspect: "9:16" },
        scene: { template_id: "scene_clip", style_id: "raw", aspect: "9:16" },
      },
    },
    {
      id: "pack-psychedelic",
      label: "Psychedelic glow",
      lanes: {
        still: { template_id: "poster_style", style_id: "psychedelic", aspect: "1:1" },
        onesheet: { template_id: "poster_style", style_id: "psychedelic", aspect: "1:1" },
        scene: { template_id: "scene_clip", style_id: "captioned", aspect: "9:16" },
      },
    },
    {
      id: "pack-meme-classic",
      label: "Classic meme",
      lanes: {
        still: { template_id: "meme_card", style_id: "classic", aspect: "1:1" },
        onesheet: { template_id: "meme_card", style_id: "classic", aspect: "1:1" },
        scene: { template_id: "scene_clip", style_id: "captioned", aspect: "9:16" },
      },
    },
    {
      id: "pack-quote-neon",
      label: "Neon quote",
      lanes: {
        still: { template_id: "quote_card", style_id: "neon", aspect: "4:5" },
        onesheet: { template_id: "quote_card", style_id: "neon", aspect: "4:5" },
        scene: { template_id: "scene_clip", style_id: "captioned", aspect: "9:16" },
      },
    },
    {
      id: "pack-vertical-clip",
      label: "Vertical clip",
      lanes: {
        still: { template_id: "poster_style", style_id: "neo_noir", aspect: "9:16" },
        onesheet: { template_id: "poster_style", style_id: "neo_noir", aspect: "9:16" },
        scene: { template_id: "scene_clip", style_id: "captioned", aspect: "9:16" },
      },
    },
  ];

  const els = {
    modeQuick: document.getElementById("mode-quick"),
    modeCustom: document.getElementById("mode-custom"),
    quickPanel: document.getElementById("quick-panel"),
    customPanel: document.getElementById("custom-panel"),
    quickStill: document.getElementById("quick-still"),
    quickOnesheet: document.getElementById("quick-onesheet"),
    quickScene: document.getElementById("quick-scene"),
    stylePack: document.getElementById("style-pack"),
    quickAspect: document.getElementById("quick-aspect"),
    outputMode: document.getElementById("output-mode"),
    genAdapterField: document.getElementById("gen-adapter-field"),
    genAdapter: document.getElementById("gen-adapter"),
    genAdapterHint: document.getElementById("gen-adapter-hint"),
    audioField: document.getElementById("audio-field"),
    retainAudio: document.getElementById("retain-audio"),
    quickTextField: document.getElementById("quick-text-field"),
    quickUserText: document.getElementById("quick-user-text"),
    quickCreateBtn: document.getElementById("quick-create-btn"),
    quickStatus: document.getElementById("quick-status"),
    sourceTabs: document.querySelectorAll(".source-tab"),
    assetGallery: document.getElementById("asset-gallery"),
    galleryNav: document.getElementById("gallery-nav"),
    galleryPrev: document.getElementById("gallery-prev"),
    galleryNext: document.getElementById("gallery-next"),
    galleryPageLabel: document.getElementById("gallery-page-label"),
    customForm: document.getElementById("custom-form"),
    customTemplate: document.getElementById("custom-template"),
    customStyle: document.getElementById("custom-style"),
    customAspect: document.getElementById("custom-aspect"),
    customOutputMode: document.getElementById("custom-output-mode"),
    customGenAdapterField: document.getElementById("custom-gen-adapter-field"),
    customGenAdapter: document.getElementById("custom-gen-adapter"),
    customGenAdapterHint: document.getElementById("custom-gen-adapter-hint"),
    customAudioField: document.getElementById("custom-audio-field"),
    customRetainAudio: document.getElementById("custom-retain-audio"),
    customTextField: document.getElementById("custom-text-field"),
    customUserText: document.getElementById("custom-user-text"),
    customCreateBtn: document.getElementById("custom-create-btn"),
    customStatus: document.getElementById("custom-status"),
    preview: document.getElementById("preview-frame"),
    shareSheet: document.getElementById("share-sheet"),
    shareGrid: document.getElementById("share-grid"),
    timelinePanel: document.getElementById("timeline-panel"),
    timelineMeta: document.getElementById("timeline-meta"),
    timelineTrack: document.getElementById("timeline-track"),
    timelineRange: document.getElementById("timeline-range"),
    timelineFill: document.getElementById("timeline-fill"),
    timelineHandleIn: document.getElementById("timeline-handle-in"),
    timelineHandleOut: document.getElementById("timeline-handle-out"),
  };

  let templates = { templates: [] };
  let catalog = { assets: { stills: [], onesheets: [], scenes: [], trailers: [] } };
  let quickScenes = [];
  let customAssets = [];
  let customSourceType = "still";
  let selectedCustomAsset = null;
  let galleryPage = 0;
  let pollTimer = null;
  let activeJobMeta = null;
  let catalogSource = "api";
  const thumbCache = new Map();
  let timelineData = null;
  let sliceInSec = 0;
  let sliceOutSec = 0;
  let timelineDrag = null;
  let genCapabilities = { adapters: [], fallback_chain: [], gen_mode: "stub" };
  const EXTERNAL_GEN_MODES = ["animated", "long_remix"];
  const VIDEO_OUTPUT_MODES = ["animated", "short_video", "long_remix"];
  const STUDIO_ASPECTS = [
    { id: "9:16", name: "9:16 · Stories / Reels / TikTok" },
    { id: "16:9", name: "16:9 · Landscape / YouTube" },
    { id: "1:1", name: "1:1 · Square feed" },
    { id: "4:5", name: "4:5 · Instagram feed" },
  ];

  const REQUIRED_ELS = [
    ["quickStill", "quick-still"],
    ["quickOnesheet", "quick-onesheet"],
    ["quickScene", "quick-scene"],
    ["stylePack", "style-pack"],
    ["assetGallery", "asset-gallery"],
    ["customTemplate", "custom-template"],
  ];

  function utmParams() {
    const params = new URLSearchParams(window.location.search);
    return {
      utm_source: params.get("utm_source") || "fan_studio",
      utm_medium: params.get("utm_medium") || "organic",
      utm_campaign: params.get("utm_campaign") || "",
    };
  }

  function decoderUnlocked() {
    if (/maliburoad_decoder=(1|true)/.test(document.cookie)) return true;
    try {
      return localStorage.getItem("maliburoad_decoder") === "1";
    } catch {
      return false;
    }
  }

  function fetchOpts() {
    if (!API) return {};
    const headers = {};
    if (decoderUnlocked()) headers["X-Decoder"] = "1";
    return { credentials: "include", headers };
  }

  function apiHeaders(extra) {
    return { "Content-Type": "application/json", ...fetchOpts().headers, ...extra };
  }

  function filmFullCard() {
    const film = catalog.assets?.film;
    if (!film?.mezzanine || !decoderUnlocked()) return null;
    const dur = film.mezzanine.duration_sec;
    const min = dur ? Math.round(dur / 60) : 98;
    return {
      id: "__film_full__",
      title: `Full feature · ${min} min`,
      source_type: "film",
      duration_sec: dur,
      is_spoiler: true,
      virtual: true,
    };
  }

  function showDecoderToast() {
    const toast = document.getElementById("decoder-toast");
    if (!toast || !decoderUnlocked()) return;

    const params = new URLSearchParams(window.location.search);
    const justUnlocked = params.get("decoder") === "unlocked";
    const seenKey = "maliburoad_decoder_toast";
    try {
      if (!justUnlocked && sessionStorage.getItem(seenKey)) return;
      sessionStorage.setItem(seenKey, "1");
    } catch {
      /* ignore */
    }

    toast.hidden = false;
    window.setTimeout(() => {
      toast.hidden = true;
    }, 4000);

    if (justUnlocked) {
      const clean = window.location.pathname + window.location.hash;
      window.history.replaceState({}, "", clean);
    }
  }

  function assertDom() {
    const missing = REQUIRED_ELS.filter(([key]) => !els[key]).map(([, id]) => `#${id}`);
    if (missing.length) {
      throw new Error(`Studio markup missing: ${missing.join(", ")}`);
    }
  }

  async function fetchJson(url, label) {
    const opts = url.startsWith("http") ? fetchOpts() : {};
    const response = await fetch(url, opts);
    if (!response.ok) {
      throw new Error(`${label} returned ${response.status}`);
    }
    return response.json();
  }

  async function apiGet(path) {
    return fetchJson(`${API}${path}`, path);
  }

  async function loadStaticData() {
    const [catalogData, templateData] = await Promise.all([
      fetchJson("/data/fan-catalog.json", "fan-catalog.json"),
      fetchJson("/data/fan-templates.json", "fan-templates.json"),
    ]);
    catalog = { assets: catalogData.assets || {} };
    templates = templateData;
    catalogSource = "static";
  }

  function preferredAdapter() {
    const chain = genCapabilities.fallback_chain || [];
    if (chain.length) return chain[0];
    const adapters = genCapabilities.adapters || [];
    return adapters[0]?.id || "grok_imagine";
  }

  function adapterInfo(adapterId) {
    return (genCapabilities.adapters || []).find((a) => a.id === adapterId) || null;
  }

  function adapterSupportsAudioRetain(adapterId) {
    return adapterInfo(adapterId)?.audio_retain_supported ?? false;
  }

  function populateGenAdapters(selectEl) {
    const chain = genCapabilities.fallback_chain || [];
    const adapters = genCapabilities.adapters || [];
    const ordered = [
      ...chain.map((id) => adapters.find((a) => a.id === id)).filter(Boolean),
      ...adapters.filter((a) => !chain.includes(a.id)),
    ];
    fillSelect(
      selectEl,
      ordered.length ? ordered : [{ id: "grok_imagine", label: "Grok Imagine" }],
      (a) => a.id,
      (a) => {
        const max = a.max_duration_sec ? ` · ≤${a.max_duration_sec}s` : "";
        return `${a.label || a.id}${max}`;
      }
    );
    if (!selectEl.value) selectEl.value = preferredAdapter();
  }

  function syncGenAdapterField(adapterFieldEl, adapterSelectEl, hintEl, outputMode) {
    const show = EXTERNAL_GEN_MODES.includes(outputMode);
    adapterFieldEl.hidden = !show;
    if (!show) {
      hintEl.hidden = true;
      hintEl.textContent = "";
      return;
    }
    if (!adapterSelectEl.options.length) populateGenAdapters(adapterSelectEl);
    const adapter = adapterInfo(adapterSelectEl.value) || adapterInfo(preferredAdapter());
    const mode = genCapabilities.gen_mode || "stub";
    let hint = "";
    if (mode === "stub") {
      hint =
        outputMode === "long_remix"
          ? "Stub mode returns a watermarked still preview. Live mode + API keys send mezzanine slice + prompt to the adapter for full remix video."
          : "Stub mode returns a still preview. Live mode delivers animated video from the adapter.";
    } else if (outputMode === "long_remix") {
      hint =
        "Queues async — Grok styles your mezzanine slice (video edit), then chains extensions until the trim length is reached.";
    } else {
      hint = "Adapter receives source image, style, and duration cap.";
    }
    if (adapter?.max_duration_sec) {
      hint += ` Max ${adapter.max_duration_sec}s on ${adapter.label || adapter.id}.`;
    }
    hintEl.textContent = hint;
    hintEl.hidden = !hint;
  }

  function syncAudioRetain(checkbox, fieldEl, outputMode, adapterId) {
    const videoModes = ["short_video", "long_remix", "animated"];
    if (!videoModes.includes(outputMode)) {
      fieldEl.hidden = true;
      return;
    }
    fieldEl.hidden = false;
    checkbox.disabled = false;
    if (outputMode === "short_video") {
      fieldEl.classList.remove("studio-checkbox--hint");
      fieldEl.title = "Short video uses on-platform FFmpeg — retains mezzanine audio when checked.";
      return;
    }
    const adapter = adapterId || preferredAdapter();
    const supported = adapterSupportsAudioRetain(adapter);
    fieldEl.classList.toggle("studio-checkbox--hint", !supported);
    fieldEl.title = supported
      ? ""
      : `${adapterInfo(adapter)?.label || adapter} cannot retain original audio — your preference is still sent.`;
  }

  function syncVideoGenControls(
    outputMode,
    adapterFieldEl,
    adapterSelectEl,
    hintEl,
    audioFieldEl,
    audioCheckboxEl
  ) {
    syncGenAdapterField(adapterFieldEl, adapterSelectEl, hintEl, outputMode);
    if (audioCheckboxEl) {
      const adapterId = EXTERNAL_GEN_MODES.includes(outputMode)
        ? adapterSelectEl.value
        : null;
      syncAudioRetain(audioCheckboxEl, audioFieldEl, outputMode, adapterId);
    } else {
      const isVideo = ["short_video", "long_remix"].includes(outputMode);
      audioFieldEl.hidden = !isVideo;
    }
  }

  async function loadData() {
    if (!API) {
      await loadStaticData();
      return;
    }
    try {
      const [catalogRes, templatesRes, genRes] = await Promise.all([
        apiGet("/fan/catalog"),
        apiGet("/fan/templates"),
        apiGet("/fan/gen/capabilities").catch(() => ({ adapters: [], fallback_chain: [] })),
      ]);
      genCapabilities = genRes;
      if (!catalogRes.assets) {
        throw new Error("/fan/catalog missing assets");
      }
      catalog = { assets: catalogRes.assets };
      templates = templatesRes;
      catalogSource = "api";
    } catch (apiError) {
      console.warn("Studio API catalog failed, using static copy:", apiError);
      await loadStaticData();
    }
  }

  function sortAssets(items, pinnedKey) {
    return [...items].sort((a, b) => {
      const aPinned = !!(a.ops && a.ops[pinnedKey]);
      const bPinned = !!(b.ops && b.ops[pinnedKey]);
      if (aPinned !== bPinned) return aPinned ? -1 : 1;
      const aOrder = a.ops?.sort_order;
      const bOrder = b.ops?.sort_order;
      if (aOrder != null || bOrder != null) {
        return (aOrder ?? 9999) - (bOrder ?? 9999);
      }
      const aCreated = a.metadata?.created_at || "";
      const bCreated = b.metadata?.created_at || "";
      return aCreated.localeCompare(bCreated) || a.id.localeCompare(b.id);
    });
  }

  function defaultAssetId(items, pinnedKey) {
    const sorted = sortAssets(items, pinnedKey);
    const pinned = sorted.find((item) => item.ops && item.ops[pinnedKey]);
    return (pinned || sorted[0])?.id || "";
  }

  function quickSceneList() {
    const scenes = (catalog.assets.scenes || []).filter((s) => !s.is_spoiler);
    return sortAssets(scenes, "pinned_as_preset_scene").slice(0, QUICK_SCENE_LIMIT);
  }

  function fillSelect(select, options, getValue, getLabel) {
    select.innerHTML = "";
    options.forEach((option) => {
      const node = document.createElement("option");
      node.value = getValue(option);
      node.textContent = getLabel(option);
      select.appendChild(node);
    });
  }

  function aspectsForJob(template, outputMode) {
    const templateAspects = template?.aspects || ["1:1"];
    if (VIDEO_OUTPUT_MODES.includes(outputMode)) {
      return STUDIO_ASPECTS;
    }
    return templateAspects.map((id) => {
      const known = STUDIO_ASPECTS.find((aspect) => aspect.id === id);
      return known || { id, name: id };
    });
  }

  function syncAspectSelect(selectEl, template, outputMode, preferred) {
    if (!selectEl) return;
    const options = aspectsForJob(template, outputMode);
    fillSelect(selectEl, options, (aspect) => aspect.id, (aspect) => aspect.name);
    const remembered = selectEl.dataset.last;
    const pick =
      (preferred && options.some((aspect) => aspect.id === preferred) && preferred) ||
      (remembered && options.some((aspect) => aspect.id === remembered) && remembered) ||
      options[0]?.id;
    if (pick) {
      selectEl.value = pick;
      selectEl.dataset.last = pick;
    }
  }

  function getTemplate(templateId) {
    return (templates.templates || []).find((t) => t.id === templateId) || null;
  }

  function activeQuickLane() {
    const checked = document.querySelector('input[name="quick-lane"]:checked');
    return checked ? checked.value : "still";
  }

  function laneSelect(lane) {
    if (lane === "still") return els.quickStill;
    if (lane === "onesheet") return els.quickOnesheet;
    return els.quickScene;
  }

  function laneAssets(lane) {
    if (lane === "still") return catalog.assets.stills || [];
    if (lane === "onesheet") return catalog.assets.onesheets || [];
    if (lane === "scene") return quickScenes;
    return [];
  }

  function pinnedKeyForLane(lane) {
    if (lane === "still") return "pinned_as_preset_still";
    if (lane === "onesheet") return "pinned_as_preset_onesheet";
    return "pinned_as_preset_scene";
  }

  function resolveStylePack(lane) {
    const packId = els.stylePack.value;
    const pack = STYLE_PACKS.find((p) => p.id === packId) || STYLE_PACKS[0];
    return pack.lanes[lane] || pack.lanes.still;
  }

  function assetLabel(asset) {
    return asset.title || asset.metadata?.suggested_title || asset.id;
  }

  function populateQuickLanes() {
    quickScenes = quickSceneList();
    const stills = sortAssets(catalog.assets.stills || [], "pinned_as_preset_still");
    const onesheets = sortAssets(catalog.assets.onesheets || [], "pinned_as_preset_onesheet");

    fillSelect(els.quickStill, stills, (a) => a.id, assetLabel);
    fillSelect(els.quickOnesheet, onesheets, (a) => a.id, assetLabel);
    fillSelect(els.quickScene, quickScenes, (a) => a.id, (a) => {
      const dur = a.duration_sec ? ` (${Math.round(a.duration_sec)}s)` : "";
      return `${assetLabel(a)}${dur}`;
    });

    els.quickStill.value = defaultAssetId(stills, "pinned_as_preset_still");
    els.quickOnesheet.value = defaultAssetId(onesheets, "pinned_as_preset_onesheet");
    els.quickScene.value = defaultAssetId(quickScenes, "pinned_as_preset_scene");
  }

  function populateStylePacks() {
    fillSelect(els.stylePack, STYLE_PACKS, (p) => p.id, (p) => p.label);
  }

  function updateOutputModes(
    selectEl,
    lane,
    audioFieldEl,
    audioCheckboxEl,
    genAdapterFieldEl,
    genAdapterSelectEl,
    genAdapterHintEl
  ) {
    const options = selectEl.options;
    const imageModes = ["static", "animated"];
    const videoModes = ["short_video", "long_remix"];
    let allowed =
      lane === "scene" || lane === "film" ? [...imageModes, ...videoModes] : imageModes;
    if (lane === "film") allowed = ["long_remix"];

    Array.from(options).forEach((opt) => {
      const show = allowed.includes(opt.value);
      opt.hidden = !show;
      opt.disabled = !show;
    });

    if (!allowed.includes(selectEl.value)) {
      selectEl.value = allowed[0];
    }

    if (audioFieldEl) {
      syncVideoGenControls(
        selectEl.value,
        genAdapterFieldEl,
        genAdapterSelectEl,
        genAdapterHintEl,
        audioFieldEl,
        audioCheckboxEl
      );
    }
  }

  function updateTextField(fieldEl, textareaEl, template) {
    const userTextCfg = template?.userText;
    fieldEl.hidden = !userTextCfg;
    if (!userTextCfg) {
      textareaEl.value = "";
      textareaEl.required = false;
      return;
    }
    textareaEl.maxLength = userTextCfg.maxLength || 180;
    textareaEl.required = !!userTextCfg.required;
    textareaEl.placeholder = userTextCfg.required
      ? "Required hook or quote…"
      : "Optional quote or hook…";
  }

  function syncQuickForm() {
    const lane = activeQuickLane();
    const resolved = resolveStylePack(lane);
    const template = getTemplate(resolved.template_id);
    updateOutputModes(
      els.outputMode,
      lane,
      els.audioField,
      els.retainAudio,
      els.genAdapterField,
      els.genAdapter,
      els.genAdapterHint
    );
    syncAspectSelect(els.quickAspect, template, els.outputMode.value, resolved.aspect);
    updateTextField(els.quickTextField, els.quickUserText, template);
  }

  function randomLaneAsset(lane) {
    const items = laneAssets(lane);
    if (!items.length) return "";
    const idx = Math.floor(Math.random() * items.length);
    return items[idx].id;
  }

  function setStatus(target, message) {
    target.textContent = message || "";
  }

  function setMode(mode) {
    const isQuick = mode === "quick";
    els.modeQuick.classList.toggle("active", isQuick);
    els.modeCustom.classList.toggle("active", !isQuick);
    els.modeQuick.setAttribute("aria-selected", String(isQuick));
    els.modeCustom.setAttribute("aria-selected", String(!isQuick));
    els.quickPanel.hidden = !isQuick;
    els.customPanel.hidden = isQuick;
  }

  function parseTc(tc) {
    const match = String(tc || "").trim().match(/^(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,3}))?$/);
    if (!match) return 0;
    const [, h, m, s, frac] = match;
    let total = Number(h) * 3600 + Number(m) * 60 + Number(s);
    if (frac) total += Number(String(frac).padEnd(3, "0").slice(0, 3)) / 1000;
    return total;
  }

  function formatTc(seconds) {
    const total = Math.max(0, Number(seconds) || 0);
    const h = Math.floor(total / 3600);
    const rem = total % 3600;
    const m = Math.floor(rem / 60);
    const s = rem % 60;
    const whole = Math.floor(s);
    const ms = Math.round((s - whole) * 1000);
    if (ms > 0) {
      return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}.${String(ms).padStart(3, "0")}`;
    }
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}`;
  }

  function currentSlicePayload() {
    if (!timelineData || customSourceType !== "scene") return {};
    const defaultStart = parseTc(timelineData.default?.start_tc);
    const defaultEnd = parseTc(timelineData.default?.end_tc);
    if (Math.abs(sliceInSec - defaultStart) < 0.05 && Math.abs(sliceOutSec - defaultEnd) < 0.05) {
      return {};
    }
    return { start_tc: formatTc(sliceInSec), end_tc: formatTc(sliceOutSec) };
  }

  function hideTimeline() {
    if (els.timelinePanel) els.timelinePanel.hidden = true;
    timelineData = null;
  }

  function updateTimelineMeta() {
    if (!els.timelineMeta) return;
    const dur = Math.max(0, sliceOutSec - sliceInSec);
    els.timelineMeta.textContent = `${Math.round(dur * 10) / 10}s · ${formatTc(sliceInSec)} → ${formatTc(sliceOutSec)}`;
  }

  function renderTimelineRange() {
    if (!timelineData || !els.timelineTrack || !els.timelineRange) return;
    const boundsStart = parseTc(timelineData.bounds.start_tc);
    const boundsEnd = parseTc(timelineData.bounds.end_tc);
    const span = Math.max(MIN_SLICE_SEC, boundsEnd - boundsStart);
    const leftPct = ((sliceInSec - boundsStart) / span) * 100;
    const widthPct = ((sliceOutSec - sliceInSec) / span) * 100;
    els.timelineRange.style.left = `${Math.max(0, leftPct)}%`;
    els.timelineRange.style.width = `${Math.max(4, widthPct)}%`;
    updateTimelineMeta();
  }

  function clampSlice(inSec, outSec) {
    if (!timelineData) return { inSec, outSec };
    const boundsStart = parseTc(timelineData.bounds.start_tc);
    const boundsEnd = parseTc(timelineData.bounds.end_tc);
    let start = Math.max(boundsStart, Math.min(inSec, boundsEnd - MIN_SLICE_SEC));
    let end = Math.min(boundsEnd, Math.max(outSec, boundsStart + MIN_SLICE_SEC));
    if (end - start > MAX_SLICE_SEC) {
      if (timelineDrag === "in") end = start + MAX_SLICE_SEC;
      else start = end - MAX_SLICE_SEC;
    }
    if (end <= start) end = Math.min(boundsEnd, start + MIN_SLICE_SEC);
    return { inSec: start, outSec: end };
  }

  function pointerToSliceSec(clientX) {
    const boundsStart = parseTc(timelineData.bounds.start_tc);
    const boundsEnd = parseTc(timelineData.bounds.end_tc);
    const rect = els.timelineTrack.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
    return boundsStart + ratio * (boundsEnd - boundsStart);
  }

  function bindTimelineDrag() {
    if (!els.timelineHandleIn || !els.timelineHandleOut) return;

    const onPointerDown = (handle) => (event) => {
      if (!timelineData) return;
      timelineDrag = handle;
      event.preventDefault();
      if (event.currentTarget.setPointerCapture) {
        event.currentTarget.setPointerCapture(event.pointerId);
      }
    };

    const onPointerMove = (event) => {
      if (!timelineDrag || !timelineData) return;
      const sec = pointerToSliceSec(event.clientX);
      if (timelineDrag === "in") {
        const next = clampSlice(sec, sliceOutSec);
        sliceInSec = next.inSec;
        sliceOutSec = next.outSec;
      } else {
        const next = clampSlice(sliceInSec, sec);
        sliceInSec = next.inSec;
        sliceOutSec = next.outSec;
      }
      renderTimelineRange();
    };

    const onPointerUp = () => {
      timelineDrag = null;
    };

    els.timelineHandleIn.addEventListener("pointerdown", onPointerDown("in"));
    els.timelineHandleOut.addEventListener("pointerdown", onPointerDown("out"));
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
    window.addEventListener("pointercancel", onPointerUp);
  }

  async function loadTimeline(assetId) {
    if (!els.timelinePanel || customSourceType !== "scene" || !API) {
      hideTimeline();
      return;
    }
    try {
      const data = await apiGet(`/fan/assets/${assetId}/timeline`);
      timelineData = data;
      sliceInSec = parseTc(data.default.start_tc);
      sliceOutSec = parseTc(data.default.end_tc);
      els.timelinePanel.hidden = false;
      renderTimelineRange();
    } catch {
      hideTimeline();
    }
  }

  async function thumbUrl(assetId) {
    if (thumbCache.has(assetId)) return thumbCache.get(assetId);
    if (catalogSource !== "api" || !API) return null;
    try {
      const data = await apiGet(`/fan/assets/${assetId}/thumb`);
      thumbCache.set(assetId, data.url);
      return data.url;
    } catch {
      return null;
    }
  }

  function collectionForType(type) {
    if (type === "still") return catalog.assets.stills || [];
    if (type === "onesheet") return catalog.assets.onesheets || [];
    if (type === "scene") {
      const scenes = catalog.assets.scenes || [];
      if (decoderUnlocked()) return sortAssets(scenes, "pinned_as_preset_scene");
      return sortAssets(
        scenes.filter((s) => !s.is_spoiler),
        "pinned_as_preset_scene"
      );
    }
    return [];
  }

  async function loadCustomAssets(type) {
    if (catalogSource === "api" && API) {
      const data = await apiGet(`/fan/assets?type=${type}`);
      customAssets = data.assets || [];
    } else {
      customAssets = collectionForType(type);
    }
    if (type === "scene") {
      const full = filmFullCard();
      if (full) customAssets = [full, ...customAssets];
    }
  }

  function galleryPageCount() {
    return Math.max(1, Math.ceil(customAssets.length / GALLERY_PAGE_SIZE));
  }

  async function renderGallery() {
    const totalPages = galleryPageCount();
    if (galleryPage >= totalPages) galleryPage = totalPages - 1;
    if (galleryPage < 0) galleryPage = 0;

    const start = galleryPage * GALLERY_PAGE_SIZE;
    const pageItems = customAssets.slice(start, start + GALLERY_PAGE_SIZE);
    els.assetGallery.innerHTML = "";

    if (!pageItems.length) {
      els.assetGallery.innerHTML = '<p class="gallery-empty">No assets in this category yet.</p>';
      els.galleryNav.hidden = true;
      selectedCustomAsset = null;
      return;
    }

    const isMobile = window.matchMedia("(max-width: 640px)").matches;
    els.assetGallery.classList.toggle("carousel", isMobile);

    for (const asset of pageItems) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "asset-card";
      btn.dataset.assetId = asset.id;
      btn.setAttribute("aria-label", assetLabel(asset));

      const img = document.createElement("img");
      img.alt = "";
      img.loading = "lazy";
      img.className = "asset-thumb";
      if (asset.virtual) {
        btn.classList.add("asset-card--film", "asset-card--text");
        img.classList.add("asset-thumb--placeholder");
      } else {
        const url = await thumbUrl(asset.id);
        if (url) {
          img.src = url;
        } else {
          img.classList.add("asset-thumb--placeholder");
          btn.classList.add("asset-card--text");
        }
      }

      const caption = document.createElement("span");
      caption.className = "asset-caption";
      caption.textContent = assetLabel(asset);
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
      btn.addEventListener("click", () => selectCustomAsset(asset, btn));
      els.assetGallery.appendChild(btn);
    }

    const keepSelection = pageItems.find((a) => a.id === selectedCustomAsset?.id);
    if (keepSelection) {
      const card = els.assetGallery.querySelector(`[data-asset-id="${keepSelection.id}"]`);
      if (card) card.classList.add("active");
    } else {
      const firstCard = els.assetGallery.querySelector(".asset-card");
      if (firstCard) firstCard.click();
    }

    els.galleryNav.hidden = totalPages <= 1;
    els.galleryPageLabel.textContent = `${galleryPage + 1} / ${totalPages}`;
    els.galleryPrev.disabled = galleryPage === 0;
    els.galleryNext.disabled = galleryPage >= totalPages - 1;
  }

  const SCENE_TEMPLATES = new Set(["scene_clip", "trailer_recut"]);
  const IMAGE_TEMPLATES = new Set(["poster_style", "meme_card", "quote_card"]);

  function templatesForAsset(asset) {
    const allowed = new Set(asset.allowedTemplates || []);
    return (templates.templates || []).filter((t) => {
      if (allowed.size && !allowed.has(t.id)) return false;
      if (
        asset.source_type === "scene" ||
        asset.source_type === "film" ||
        customSourceType === "scene"
      ) {
        return SCENE_TEMPLATES.has(t.id);
      }
      if (asset.source_type === "still" || asset.source_type === "onesheet") {
        return IMAGE_TEMPLATES.has(t.id);
      }
      return true;
    });
  }

  function selectCustomAsset(asset, cardEl) {
    selectedCustomAsset = asset;
    document.querySelectorAll(".asset-card").forEach((card) => card.classList.remove("active"));
    if (cardEl) cardEl.classList.add("active");

    if (asset.virtual && asset.source_type === "film") {
      els.customOutputMode.value = "long_remix";
      updateOutputModes(
        els.customOutputMode,
        "film",
        els.customAudioField,
        els.customRetainAudio,
        els.customGenAdapterField,
        els.customGenAdapter,
        els.customGenAdapterHint
      );
      els.customCreateBtn.disabled = false;
      setStatus(
        els.customStatus,
        "Long remix queues async via gen adapter — pick your slice on the timeline."
      );
      const compatible = templatesForAsset(asset);
      fillSelect(els.customTemplate, compatible, (t) => t.id, (t) => t.name);
      if (compatible[0]) {
        els.customTemplate.value = compatible[0].id;
        syncCustomTemplateFields();
      }
      loadTimeline(asset.id);
      return;
    }
    if (asset.virtual) {
      hideTimeline();
      els.customCreateBtn.disabled = true;
      setStatus(els.customStatus, "This asset is not available for creation yet.");
      return;
    }
    els.customCreateBtn.disabled = false;
    setStatus(els.customStatus, "");

    const compatible = templatesForAsset(asset);
    fillSelect(els.customTemplate, compatible, (t) => t.id, (t) => t.name);
    if (compatible[0]) {
      els.customTemplate.value = compatible[0].id;
      syncCustomTemplateFields();
    }
    updateOutputModes(
      els.customOutputMode,
      customSourceType,
      els.customAudioField,
      els.customRetainAudio,
      els.customGenAdapterField,
      els.customGenAdapter,
      els.customGenAdapterHint
    );
    if (customSourceType === "scene") {
      loadTimeline(asset.id);
    } else {
      hideTimeline();
    }
  }

  function syncCustomTemplateFields() {
    const template = getTemplate(els.customTemplate.value);
    if (!template) return;

    fillSelect(
      els.customStyle,
      template.styles || [],
      (s) => s.id,
      (s) => s.name
    );
    syncAspectSelect(
      els.customAspect,
      template,
      els.customOutputMode.value,
      els.customAspect.value || (template.aspects || ["1:1"])[0]
    );
    updateTextField(els.customTextField, els.customUserText, template);
  }

  function previewIsVideo(url, job) {
    if (/\.(png|jpe?g|webp|gif)(\?|$)/i.test(url)) return false;
    return job.output_type === "video" || /\.(mp4|webm|mov)(\?|$)/i.test(url);
  }

  function showPreview(url, job) {
    const isVideo = previewIsVideo(url, job);
    els.preview.innerHTML = isVideo
      ? `<video src="${url}" controls playsinline></video>`
      : `<img src="${url}" alt="Fan creation preview" />`;
    els.shareSheet.classList.add("visible");

    const template = getTemplate(job.template_id);
    if (window.MalibuShareSheet && job.share_url) {
      window.MalibuShareSheet.renderShareButtons(els.shareGrid, {
        shareUrl: job.share_url,
        previewUrl: url,
        templateName: template?.name,
        templateId: job.template_id,
        jobId: job.fan_job_id,
      });
    }
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_job_complete", {
        template_id: job.template_id,
        segment: job.style_id,
        workflow: job.workflow || "quick",
      });
    }
    if (API) {
      fetch(`${API}/fan/events`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          event_type: "fan_job_complete",
          fan_job_id: job.fan_job_id,
          template_id: job.template_id,
          workflow: job.workflow,
          ...utmParams(),
        }),
        keepalive: true,
      }).catch(() => {});
    }
  }

  function friendlyFetchError(error, responseDetail) {
    const msg = error?.message || "";
    if (msg === "Failed to fetch" || responseDetail === "Failed to fetch") {
      return "Could not reach the API (network, CORS, or the request timed out while generating). Try again — the job may still complete if you refresh. Rate limit is 50 jobs per hour.";
    }
    if (responseDetail && responseDetail !== "Failed to fetch") return responseDetail;
    return msg || "Request failed.";
  }

  async function pollJob(jobId, statusEl, createBtn, attempt = 0) {
    if (!API) {
      setStatus(statusEl, "API not configured — run with deploy or dev:api.");
      return;
    }
    try {
      const response = await fetch(`${API}/fan/jobs/${jobId}`, fetchOpts());
      let job;
      try {
        job = await response.json();
      } catch {
        throw new Error(`Job status unreadable (HTTP ${response.status})`);
      }
      if (!response.ok) {
        throw new Error(job.detail || `Job poll failed (HTTP ${response.status})`);
      }
      if (
        job.status === "queued" ||
        job.status === "running" ||
        job.status === "queued_external"
      ) {
        const adapterNote = job.gen_adapter ? ` (${job.gen_adapter})` : "";
        setStatus(
          statusEl,
          job.status === "queued_external"
            ? `Queued on gen adapter${adapterNote}…`
            : "Generating your creation…"
        );
        pollTimer = window.setTimeout(() => pollJob(jobId, statusEl, createBtn, 0), 2000);
        return;
      }
      if (job.status === "failed") {
        setStatus(statusEl, job.message || "Generation failed.");
        createBtn.disabled = false;
        return;
      }
      setStatus(statusEl, job.message || "Ready to share.");
      createBtn.disabled = false;
      if (job.preview_url) showPreview(job.preview_url, job);
    } catch (error) {
      if (attempt < 4) {
        setStatus(statusEl, "Still working… retrying");
        pollTimer = window.setTimeout(
          () => pollJob(jobId, statusEl, createBtn, attempt + 1),
          3000
        );
        return;
      }
      setStatus(statusEl, friendlyFetchError(error));
      createBtn.disabled = false;
    }
  }

  function audioModeFromCheckbox(checked) {
    return checked ? "retain_if_supported" : "generate";
  }

  async function startJob(payload, statusEl, createBtn) {
    if (!API) {
      setStatus(statusEl, "Connect API to create fan jobs (npm run dev:api).");
      return;
    }

    createBtn.disabled = true;
    setStatus(statusEl, "Starting fan job…");
    els.shareSheet.classList.remove("visible");
    activeJobMeta = payload;

    try {
      const response = await fetch(`${API}/fan/jobs`, {
        method: "POST",
        headers: apiHeaders(),
        credentials: "include",
        body: JSON.stringify({ ...payload, ...utmParams() }),
      });
      let data = {};
      try {
        data = await response.json();
      } catch {
        throw new Error(`Invalid API response (HTTP ${response.status})`);
      }
      if (!response.ok) {
        const detail =
          typeof data.detail === "string"
            ? data.detail
            : Array.isArray(data.detail)
              ? data.detail.map((d) => d.msg || d).join("; ")
              : "Could not start fan job";
        throw new Error(detail);
      }
      if (data.status === "queued_external") {
        pollJob(data.fan_job_id, statusEl, createBtn);
        return;
      }
      if (data.status === "complete" && data.preview_url) {
        setStatus(statusEl, data.message || "Ready to share.");
        createBtn.disabled = false;
        showPreview(data.preview_url, data);
        return;
      }
      if (data.status === "failed") {
        setStatus(statusEl, data.message || "Generation failed.");
        createBtn.disabled = false;
        return;
      }
      pollJob(data.fan_job_id, statusEl, createBtn);
    } catch (error) {
      setStatus(statusEl, friendlyFetchError(error, error.message));
      createBtn.disabled = false;
    }
  }

  function onQuickCreate() {
    const lane = activeQuickLane();
    const select = laneSelect(lane);
    const assetId = select.value;
    if (!assetId) {
      setStatus(els.quickStatus, "Pick an asset first.");
      return;
    }

    const resolved = resolveStylePack(lane);
    const template = getTemplate(resolved.template_id);
    if (template?.userText?.required && !els.quickUserText.value.trim()) {
      setStatus(els.quickStatus, "Add your text for this style pack.");
      return;
    }

    startJob(
      {
        workflow: "custom",
        source_type: lane,
        asset_id: assetId,
        template_id: resolved.template_id,
        style_id: resolved.style_id,
        aspect: els.quickAspect.value || resolved.aspect,
        output_mode: els.outputMode.value,
        audio_mode: audioModeFromCheckbox(els.retainAudio.checked),
        gen_adapter:
          EXTERNAL_GEN_MODES.includes(els.outputMode.value) && els.genAdapter.value
            ? els.genAdapter.value
            : undefined,
        user_text: els.quickUserText.value.trim() || undefined,
      },
      els.quickStatus,
      els.quickCreateBtn
    );
  }

  function onCustomSubmit(event) {
    event.preventDefault();
    if (!selectedCustomAsset) {
      setStatus(els.customStatus, "Select an asset from the gallery.");
      return;
    }
    if (selectedCustomAsset.virtual && selectedCustomAsset.source_type !== "film") {
      setStatus(els.customStatus, "This asset is not available for creation yet.");
      return;
    }
    if (
      selectedCustomAsset.source_type === "film" &&
      els.customOutputMode.value !== "long_remix"
    ) {
      setStatus(els.customStatus, "Full film requires Long remix output mode.");
      return;
    }

    const template = getTemplate(els.customTemplate.value);
    if (template?.userText?.required && !els.customUserText.value.trim()) {
      setStatus(els.customStatus, "Add your text for this template.");
      return;
    }

    const sourceType =
      selectedCustomAsset.source_type === "film" ? "film" : customSourceType;

    startJob(
      {
        workflow: "custom",
        source_type: sourceType,
        asset_id: selectedCustomAsset.id,
        template_id: els.customTemplate.value,
        style_id: els.customStyle.value,
        aspect: els.customAspect.value,
        output_mode: els.customOutputMode.value,
        audio_mode: audioModeFromCheckbox(els.customRetainAudio.checked),
        gen_adapter:
          EXTERNAL_GEN_MODES.includes(els.customOutputMode.value) &&
          els.customGenAdapter.value
            ? els.customGenAdapter.value
            : undefined,
        user_text: els.customUserText.value.trim() || undefined,
        ...currentSlicePayload(),
      },
      els.customStatus,
      els.customCreateBtn
    );
  }

  async function switchCustomTab(type) {
    customSourceType = type;
    galleryPage = 0;
    if (type !== "scene") hideTimeline();
    els.sourceTabs.forEach((tab) => {
      const active = tab.dataset.type === type;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    try {
      await loadCustomAssets(type);
      await renderGallery();
      updateOutputModes(
        els.customOutputMode,
        type,
        els.customAudioField,
        els.customRetainAudio,
        els.customGenAdapterField,
        els.customGenAdapter,
        els.customGenAdapterHint
      );
    } catch {
      setStatus(els.customStatus, "Could not load assets.");
    }
  }

  function bindEvents() {
    els.modeQuick.addEventListener("click", () => setMode("quick"));
    els.modeCustom.addEventListener("click", () => setMode("custom"));

    document.querySelectorAll('input[name="quick-lane"]').forEach((radio) => {
      radio.addEventListener("change", syncQuickForm);
    });
    els.stylePack.addEventListener("change", syncQuickForm);
    els.outputMode.addEventListener("change", () => {
      const lane = activeQuickLane();
      updateOutputModes(
        els.outputMode,
        lane,
        els.audioField,
        els.retainAudio,
        els.genAdapterField,
        els.genAdapter,
        els.genAdapterHint
      );
      syncQuickForm();
    });
    els.quickAspect.addEventListener("change", () => {
      els.quickAspect.dataset.last = els.quickAspect.value;
    });
    els.customAspect.addEventListener("change", () => {
      els.customAspect.dataset.last = els.customAspect.value;
    });

    document.querySelectorAll(".btn-random").forEach((btn) => {
      btn.addEventListener("click", () => {
        const lane = btn.dataset.lane;
        const id = randomLaneAsset(lane);
        if (!id) return;
        laneSelect(lane).value = id;
        document.querySelector(`input[name="quick-lane"][value="${lane}"]`).checked = true;
        syncQuickForm();
        if (typeof window.maliburoadTrack === "function") {
          window.maliburoadTrack("fan_quick_random", { segment: lane, asset_id: id });
        }
      });
    });

    els.quickCreateBtn.addEventListener("click", onQuickCreate);
    els.customForm.addEventListener("submit", onCustomSubmit);
    els.customTemplate.addEventListener("change", syncCustomTemplateFields);
    els.customOutputMode.addEventListener("change", () => {
      const lane =
        selectedCustomAsset?.source_type === "film" ? "film" : customSourceType;
      updateOutputModes(
        els.customOutputMode,
        lane,
        els.customAudioField,
        els.customRetainAudio,
        els.customGenAdapterField,
        els.customGenAdapter,
        els.customGenAdapterHint
      );
      syncCustomTemplateFields();
    });

    els.genAdapter.addEventListener("change", () => {
      const lane = activeQuickLane();
      syncVideoGenControls(
        els.outputMode.value,
        els.genAdapterField,
        els.genAdapter,
        els.genAdapterHint,
        els.audioField,
        els.retainAudio
      );
    });
    els.customGenAdapter.addEventListener("change", () => {
      const lane =
        selectedCustomAsset?.source_type === "film" ? "film" : customSourceType;
      syncVideoGenControls(
        els.customOutputMode.value,
        els.customGenAdapterField,
        els.customGenAdapter,
        els.customGenAdapterHint,
        els.customAudioField,
        els.customRetainAudio
      );
    });

    els.sourceTabs.forEach((tab) => {
      tab.addEventListener("click", () => switchCustomTab(tab.dataset.type));
    });

    els.galleryPrev.addEventListener("click", async () => {
      if (galleryPage > 0) {
        galleryPage -= 1;
        await renderGallery();
      }
    });
    els.galleryNext.addEventListener("click", async () => {
      if (galleryPage < galleryPageCount() - 1) {
        galleryPage += 1;
        await renderGallery();
      }
    });

    window.addEventListener("resize", () => {
      if (!els.customPanel.hidden) renderGallery();
    });
  }

  document.addEventListener("DOMContentLoaded", async () => {
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_studio_visit");
    }
    if (API) {
      fetch(`${API}/fan/events`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ event_type: "fan_studio_visit", ...utmParams() }),
        keepalive: true,
      }).catch(() => {});
    }

    try {
      assertDom();
      await loadData();
      populateGenAdapters(els.genAdapter);
      populateGenAdapters(els.customGenAdapter);
      populateStylePacks();
      populateQuickLanes();
      syncQuickForm();
      bindEvents();
      bindTimelineDrag();
      if (catalogSource === "static" && API) {
        setStatus(
          els.quickStatus,
          "Loaded offline catalog copy — API was unreachable. Job creation may fail until API is back."
        );
      }
    } catch (error) {
      console.error("Studio catalog init failed:", error);
      const detail = error?.message || "unknown error";
      setStatus(els.quickStatus, `Could not load studio catalog (${detail}).`);
      setStatus(els.customStatus, `Could not load studio catalog (${detail}).`);
      return;
    }

    try {
      await switchCustomTab("still");
    } catch (error) {
      console.error("Studio gallery init failed:", error);
      setStatus(els.customStatus, "Gallery could not load — try refreshing the page.");
    }

    showDecoderToast();
  });

  window.addEventListener("beforeunload", () => {
    if (pollTimer) window.clearTimeout(pollTimer);
  });
})();