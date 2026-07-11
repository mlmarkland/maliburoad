(function () {
  const cfg = window.MALIBUROAD_CONFIG || {};
  const LOCAL_API_RE = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?\/?$/i;
  let API = cfg.apiBase || "";
  if (LOCAL_API_RE.test(API) && !LOCAL_API_RE.test(window.location.origin)) {
    API = "https://api.montgomerymarkland.com";
  }
  const PUBLIC_SITE =
    (cfg.canonicalUrl || "https://www.montgomerymarkland.com").replace(/\/$/, "");
  const GALLERY_PAGE_SIZE = 9;
  const QUICK_SCENE_LIMIT = 7;
  const THUMB_BATCH_SIZE = 24;
  const MAX_SLICE_SEC = 60;
  const GROK_SHORT_VIDEO_MAX_SEC = 8.7;
  const MIN_SLICE_SEC = 1;
  const PREVIEW_CLIP_DEBOUNCE_MS = 450;

  function normalizeShareUrl(job) {
    if (!job) return null;
    if (job.share_id) return `${PUBLIC_SITE}/s/${job.share_id}`;
    const raw = job.share_url;
    if (!raw) return null;
    try {
      const parsed = new URL(raw);
      if (/^api\.montgomerymarkland\.com$/i.test(parsed.hostname)) {
        const match = parsed.pathname.match(/\/(?:s|fan\/share)\/([a-z0-9]+)/i);
        if (match) return `${PUBLIC_SITE}/s/${match[1]}`;
      }
      return raw;
    } catch {
      return raw;
    }
  }

  const STYLE_PACKS = [
    {
      id: "pack-noir-share",
      label: "Share-ready noir",
      lanes: {
        still: { template_id: "meme_card", style_id: "noir", aspect: "1:1" },
        onesheet: { template_id: "poster_style", style_id: "neo_noir", aspect: "9:16" },
        scene: { template_id: "scene_clip", style_id: "raw", aspect: "2.39:1" },
      },
    },
    {
      id: "pack-psychedelic",
      label: "Psychedelic glow",
      lanes: {
        still: { template_id: "poster_style", style_id: "psychedelic", aspect: "1:1" },
        onesheet: { template_id: "poster_style", style_id: "psychedelic", aspect: "1:1" },
        scene: { template_id: "scene_clip", style_id: "captioned", aspect: "2.39:1" },
      },
    },
    {
      id: "pack-meme-classic",
      label: "Classic meme",
      lanes: {
        still: { template_id: "meme_card", style_id: "classic", aspect: "1:1" },
        onesheet: { template_id: "meme_card", style_id: "classic", aspect: "1:1" },
        scene: { template_id: "scene_clip", style_id: "captioned", aspect: "2.39:1" },
      },
    },
    {
      id: "pack-quote-neon",
      label: "Neon quote",
      lanes: {
        still: { template_id: "quote_card", style_id: "neon", aspect: "4:5" },
        onesheet: { template_id: "quote_card", style_id: "neon", aspect: "4:5" },
        scene: { template_id: "scene_clip", style_id: "captioned", aspect: "2.39:1" },
      },
    },
    {
      id: "pack-vertical-clip",
      label: "Vertical clip",
      lanes: {
        still: { template_id: "poster_style", style_id: "neo_noir", aspect: "9:16" },
        onesheet: { template_id: "poster_style", style_id: "neo_noir", aspect: "9:16" },
        scene: { template_id: "scene_clip", style_id: "captioned", aspect: "2.39:1" },
      },
    },
  ];

  const els = {
    modeQuick: document.getElementById("mode-quick"),
    modeGuided: document.getElementById("mode-guided"),
    modeCustom: document.getElementById("mode-custom"),
    quickPanel: document.getElementById("quick-panel"),
    guidedPanel: document.getElementById("guided-panel"),
    customPanel: document.getElementById("custom-panel"),
    guidedQuickPicks: document.getElementById("guided-quick-picks"),
    guidedLayerStack: document.getElementById("guided-layer-stack"),
    guidedBucketView: document.getElementById("guided-bucket-view"),
    guidedPresetView: document.getElementById("guided-preset-view"),
    guidedBucketBack: document.getElementById("guided-bucket-back"),
    guidedBucketTitle: document.getElementById("guided-bucket-title"),
    guidedBucketDesc: document.getElementById("guided-bucket-desc"),
    guidedPresetGrid: document.getElementById("guided-preset-grid"),
    guidedScopeGrid: document.getElementById("guided-scope-grid"),
    guidedCreateSummary: document.getElementById("guided-create-summary"),
    guidedUserText: document.getElementById("guided-user-text"),
    guidedAspect: document.getElementById("guided-aspect"),
    guidedResolution: document.getElementById("guided-resolution"),
    guidedCreateBtn: document.getElementById("guided-create-btn"),
    guidedStatus: document.getElementById("guided-status"),
    guidedStyleNext: document.getElementById("guided-style-next"),
    guidedScopeBack: document.getElementById("guided-scope-back"),
    guidedScopeNext: document.getElementById("guided-scope-next"),
    guidedCreateBack: document.getElementById("guided-create-back"),
    guidedStepHeader: document.getElementById("guided-step-header"),
    guidedStepLabel: document.getElementById("guided-step-label"),
    guidedStepProgress: document.getElementById("guided-step-progress"),
    guidedStepBack: document.getElementById("guided-step-back"),
    guidedPromptPreview: document.getElementById("guided-prompt-preview"),
    guidedPromptText: document.getElementById("guided-prompt-text"),
    guidedPromptHint: document.getElementById("guided-prompt-hint"),
    guidedPromptLoading: document.getElementById("guided-prompt-loading"),
    guidedTweakHint: document.getElementById("guided-tweak-hint"),
    guidedScenePreview: document.getElementById("guided-scene-preview"),
    guidedSceneThumb: document.getElementById("guided-scene-thumb"),
    guidedSceneTitle: document.getElementById("guided-scene-title"),
    guidedSceneTrim: document.getElementById("guided-scene-trim"),
    guidedSceneHint: document.getElementById("guided-scene-hint"),
    guidedSceneLoading: document.getElementById("guided-scene-loading"),
    guidedSceneRefresh: document.getElementById("guided-scene-refresh"),
    quickStill: document.getElementById("quick-still"),
    quickOnesheet: document.getElementById("quick-onesheet"),
    quickScene: document.getElementById("quick-scene"),
    stylePack: document.getElementById("style-pack"),
    quickAspect: document.getElementById("quick-aspect"),
    outputMode: document.getElementById("output-mode"),
    studioModel: document.getElementById("studio-gen-model"),
    studioModelBar: document.querySelector(".studio-model-bar"),
    studioModelHint: document.getElementById("studio-model-hint"),
    audioField: document.getElementById("audio-field"),
    retainAudio: document.getElementById("retain-audio"),
    quickGenAdvanced: document.getElementById("quick-gen-advanced"),
    quickResolution: document.getElementById("quick-resolution"),
    quickGenAdvancedHint: document.getElementById("quick-gen-advanced-hint"),
    quickTextField: document.getElementById("quick-text-field"),
    quickTextLabel: document.getElementById("quick-text-label"),
    quickTextHint: document.getElementById("quick-text-hint"),
    quickUserText: document.getElementById("quick-user-text"),
    quickCreateBtn: document.getElementById("quick-create-btn"),
    quickStatus: document.getElementById("quick-status"),
    sourceTabs: document.querySelectorAll(".source-tab"),
    assetGallery: document.getElementById("asset-gallery"),
    galleryNav: document.getElementById("gallery-nav"),
    galleryPrev: document.getElementById("gallery-prev"),
    galleryNext: document.getElementById("gallery-next"),
    movieBrowse: document.getElementById("movie-browse"),
    movieBrowseMatrix: document.getElementById("movie-browse-matrix"),
    movieBrowseMobile: document.getElementById("movie-browse-mobile"),
    movieBrowseLabel: document.getElementById("movie-browse-label"),
    movieBrowseCount: document.getElementById("movie-browse-count"),
    movieBrowseSearch: document.getElementById("movie-browse-search"),
    movieBrowseChips: document.querySelectorAll("#movie-browse-chips .movie-browse-chip"),
    movieBrowseActTabs: document.querySelectorAll(".movie-browse-act-tab"),
    movieBrowseSegChips: document.querySelectorAll(".movie-browse-seg-chip"),
    galleryPageLabel: document.getElementById("gallery-page-label"),
    customForm: document.getElementById("custom-form"),
    customTemplate: document.getElementById("custom-template"),
    customStyle: document.getElementById("custom-style"),
    customAspect: document.getElementById("custom-aspect"),
    customOutputMode: document.getElementById("custom-output-mode"),
    customAudioField: document.getElementById("custom-audio-field"),
    customRetainAudio: document.getElementById("custom-retain-audio"),
    customGenAdvanced: document.getElementById("custom-gen-advanced"),
    customResolution: document.getElementById("custom-resolution"),
    customGenAdvancedHint: document.getElementById("custom-gen-advanced-hint"),
    customGrokTargetField: document.getElementById("custom-grok-target-field"),
    customGrokTarget: document.getElementById("custom-grok-target"),
    customGrokTargetHint: document.getElementById("custom-grok-target-hint"),
    customGrokExtendField: document.getElementById("custom-grok-extend-field"),
    customGrokExtend: document.getElementById("custom-grok-extend"),
    customGrokExtendHint: document.getElementById("custom-grok-extend-hint"),
    customTextField: document.getElementById("custom-text-field"),
    customTextLabel: document.getElementById("custom-text-label"),
    customTextHint: document.getElementById("custom-text-hint"),
    customUserText: document.getElementById("custom-user-text"),
    customCreateBtn: document.getElementById("custom-create-btn"),
    customStatus: document.getElementById("custom-status"),
    preview: document.getElementById("preview-frame"),
    previewAspectLabel: document.getElementById("preview-aspect-label"),
    failureBackdrop: document.getElementById("studio-failure-backdrop"),
    failureToast: document.getElementById("studio-failure-toast"),
    failureTitle: document.getElementById("studio-failure-title"),
    failureCopy: document.getElementById("studio-failure-copy"),
    failureHints: document.getElementById("studio-failure-hints"),
    failureDismiss: document.getElementById("studio-failure-dismiss"),
    shareSheet: document.getElementById("share-sheet"),
    shareGrid: document.getElementById("share-grid"),
    rateLimit: document.getElementById("studio-rate-limit"),
    rateTrack: document.getElementById("studio-rate-track"),
    rateFill: document.getElementById("studio-rate-fill"),
    rateLabel: document.getElementById("studio-rate-label"),
    grokProgress: document.getElementById("studio-grok-progress"),
    grokSteps: document.getElementById("studio-grok-steps"),
    grokSummary: document.getElementById("studio-grok-summary"),
    advancedPromptPreview: document.getElementById("advanced-prompt-preview"),
    advancedPromptText: document.getElementById("advanced-prompt-text"),
    advancedPromptHint: document.getElementById("advanced-prompt-hint"),
    characterRefsPreview: document.getElementById("character-refs-preview"),
    characterRefsStrip: document.getElementById("character-refs-strip"),
    characterRefsWarn: document.getElementById("character-refs-warn"),
    timelinePanel: document.getElementById("timeline-panel"),
    timelineMeta: document.getElementById("timeline-meta"),
    timelineTrack: document.getElementById("timeline-track"),
    timelineRange: document.getElementById("timeline-range"),
    timelineFill: document.getElementById("timeline-fill"),
    timelineHandleIn: document.getElementById("timeline-handle-in"),
    timelineHandleOut: document.getElementById("timeline-handle-out"),
    timelineNudgeInMinus: document.getElementById("timeline-nudge-in-minus"),
    timelineNudgeInPlus: document.getElementById("timeline-nudge-in-plus"),
    timelineNudgeOutMinus: document.getElementById("timeline-nudge-out-minus"),
    timelineNudgeOutPlus: document.getElementById("timeline-nudge-out-plus"),
    timelinePreviewWrap: document.getElementById("timeline-preview-wrap"),
    timelinePreview: document.getElementById("timeline-preview"),
    timelinePreviewStatus: document.getElementById("timeline-preview-status"),
    remixHistoryToggle: document.getElementById("remix-history-toggle"),
    remixHistoryBackdrop: document.getElementById("remix-history-backdrop"),
    remixHistoryDrawer: document.getElementById("remix-history-drawer"),
    remixHistoryClose: document.getElementById("remix-history-close"),
    remixHistoryList: document.getElementById("remix-history-list"),
    remixHistoryStatus: document.getElementById("remix-history-status"),
    remixHistoryLoadMore: document.getElementById("remix-history-load-more"),
  };

  let templates = { templates: [] };
  let catalog = { assets: { stills: [], onesheets: [], scenes: [], trailers: [] } };
  let quickScenes = [];
  let customAssets = [];
  let customSourceType = "still";
  let selectedCustomAsset = null;
  let galleryPage = 0;
  let pollTimer = null;
  let activePollJobId = null;
  let activeJobMeta = null;
  let galleryLoading = false;
  let galleryRenderGen = 0;
  let resizeTimer = null;
  let catalogSource = "api";
  let studioReady = false;
  let customGalleryReady = false;
  let customTabChain = Promise.resolve();
  let scenesCatalogLoaded = false;
  let scenesCatalogLoading = null;
  const thumbCache = new Map();
  let timelineData = null;
  let sliceInSec = 0;
  let sliceOutSec = 0;
  let timelineDrag = null;
  let timelineLoadGen = 0;
  let previewClipGen = 0;
  let previewClipTimer = null;
  let previewClipDragging = false;
  let previewClipLastKey = "";
  let genCapabilities = { adapters: [], fallback_chain: [], gen_mode: "stub" };
  let guidedCatalog = { layers: [], buckets: [], presets: [], scopes: [] };
  let selectedGuidedBucket = null;
  let selectedGuidedPreset = null;
  let selectedGuidedScope = null;
  let guidedStep = "style";
  let guidedPromptText = null;
  let guidedPromptBase = null;
  let guidedPromptSteerApplied = "";
  let guidedPromptSource = null;
  let guidedPromptNonce = null;
  let guidedPromptController = null;
  let guidedPromptDebounce = null;
  let guidedScenePick = null;
  let guidedSceneController = null;
  const GUIDED_TWEAK_DEBOUNCE_MS = 900;
  const GUIDED_STEPS = ["style", "scope", "create"];
  const GUIDED_PROMPT_MAX = 380;
  const GUIDED_TWEAK_MAX = 80;
  const GUIDED_STEP_LABELS = {
    style: "Pick style",
    scope: "Pick scope",
    create: "Create",
  };
  const EXTERNAL_GEN_MODES = ["animated", "long_remix"];
  const VIDEO_OUTPUT_MODES = ["animated", "short_video", "long_remix"];
  const ASPECT_LABELS = {
    "2.39:1": "2.39:1 · Cinemascope (Grok: 16:9)",
    "9:16": "9:16 · Stories / Reels / TikTok",
    "16:9": "16:9 · Landscape / YouTube",
    "1:1": "1:1 · Square feed",
    "4:5": "4:5 · Instagram feed",
  };
  const PREVIEW_ASPECT_CSS = {
    "1:1": "1",
    "4:5": "4 / 5",
    "9:16": "9 / 16",
    "16:9": "16 / 9",
    "2.39:1": "239 / 100",
  };
  const DEFAULT_MODEL_ID = "grok_imagine";
  const QUICK_MODEL_ID = "grok_imagine";
  const KNOWN_GEN_ADAPTERS = {
    grok_imagine: {
      label: "Grok Imagine",
      prompt_supported: true,
      prompt_max_length: 500,
      output_modes: ["animated", "long_remix"],
      resolutions: ["720p", "480p"],
      max_duration_sec: 60,
    },
    kling: {
      label: "Kling",
      prompt_supported: true,
      prompt_max_length: 500,
      output_modes: ["animated", "long_remix"],
      resolutions: [],
      max_duration_sec: 60,
    },
  };
  const POLL_NETWORK_RETRIES = 30;
  const REMIX_HISTORY_PATH = "/fan/jobs/history";
  const REMIX_HISTORY_PAGE_SIZE = 20;
  const MAX_REMIX_CHAIN_DEPTH = 3;
  const HISTORY_STATUS_LABELS = {
    complete: "Complete",
    failed: "Failed",
    queued: "Queued",
    running: "Running",
    queued_external: "Generating",
  };
  const HISTORY_OUTPUT_LABELS = {
    static: "Static",
    animated: "Animated",
    short_video: "Short video",
    long_remix: "Long remix",
  };
  const HISTORY_WORKFLOW_LABELS = {
    quick: "Quick",
    guided: "Guided",
    custom: "Advanced",
  };
  let rateLimitState = null;
  let rateLimitRefreshTimer = null;
  let grokPlanTimer = null;
  let activeGrokPolling = false;
  let remixHistoryOpen = false;
  let remixHistoryJobs = [];
  let remixHistoryCursor = null;
  let remixHistoryLoading = false;
  let remixHistoryLoaded = false;

  const REQUIRED_ELS = [
    ["quickStill", "quick-still"],
    ["quickOnesheet", "quick-onesheet"],
    ["quickScene", "quick-scene"],
    ["stylePack", "style-pack"],
    ["studioModel", "studio-gen-model"],
    ["assetGallery", "asset-gallery"],
    ["customTemplate", "custom-template"],
    ["customCreateBtn", "custom-create-btn"],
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

    const params = guidedLandingParams();
    const justUnlocked = params.get("decoder") === "unlocked";
    const seenKey = "maliburoad_decoder_toast";
    try {
      if (!justUnlocked && localStorage.getItem(seenKey)) return;
      localStorage.setItem(seenKey, "1");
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

  function formatHistoryDate(iso) {
    if (!iso) return "";
    try {
      return new Intl.DateTimeFormat(undefined, {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
      }).format(new Date(iso));
    } catch {
      return iso;
    }
  }

  function getStyleLabel(templateId, styleId) {
    const template = getTemplate(templateId);
    const style = (template?.styles || []).find((entry) => entry.id === styleId);
    return style?.name || styleId || "—";
  }

  function getSceneLabel(sceneId) {
    if (!sceneId) return null;
    const scenes = catalog.assets?.scenes || [];
    const scene = scenes.find((entry) => entry.id === sceneId);
    return scene ? assetLabel(scene) : sceneId;
  }

  function historyStatusLabel(status) {
    return HISTORY_STATUS_LABELS[status] || status || "Unknown";
  }

  function historyStatusClass(status) {
    if (status === "complete") return "remix-history-badge--complete";
    if (status === "failed") return "remix-history-badge--failed";
    if (status === "queued" || status === "running" || status === "queued_external") {
      return "remix-history-badge--active";
    }
    return "";
  }

  function historyItemTitle(job) {
    const template = getTemplate(job.template_id);
    const templateName = template?.name || job.template_id || "Remix";
    const styleName = getStyleLabel(job.template_id, job.style_id);
    return `${templateName} · ${styleName}`;
  }

  function canExtendRemix(job) {
    if (!job || job.status !== "complete") return false;
    if (!job.output_mode || !VIDEO_OUTPUT_MODES.includes(job.output_mode)) return false;
    const depth = job.chain_depth ?? 0;
    return depth < MAX_REMIX_CHAIN_DEPTH;
  }

  function historyItemSubtitle(job) {
    const parts = [];
    const workflow = HISTORY_WORKFLOW_LABELS[job.workflow] || job.workflow;
    if (workflow) parts.push(workflow);
    const output = HISTORY_OUTPUT_LABELS[job.output_mode] || job.output_mode;
    if (output) parts.push(output);
    const scene = getSceneLabel(job.scene_id);
    if (scene) parts.push(scene);
    if (job.chain_depth > 0) parts.push(`chain ${job.chain_depth}`);
    return parts.join(" · ") || "Fan remix";
  }

  function setRemixHistoryStatus(message, { error = false } = {}) {
    if (!els.remixHistoryStatus) return;
    if (!message) {
      els.remixHistoryStatus.hidden = true;
      els.remixHistoryStatus.textContent = "";
      els.remixHistoryStatus.classList.remove("is-error");
      return;
    }
    els.remixHistoryStatus.hidden = false;
    els.remixHistoryStatus.textContent = message;
    els.remixHistoryStatus.classList.toggle("is-error", error);
  }

  function renderRemixHistoryThumb(job) {
    const thumb = document.createElement("div");
    thumb.className = "remix-history-thumb";
    if (job.preview_url) {
      const isVideo =
        job.output_mode && VIDEO_OUTPUT_MODES.includes(job.output_mode) && job.status === "complete";
      if (isVideo) {
        const video = document.createElement("video");
        video.src = job.preview_url;
        video.muted = true;
        video.playsInline = true;
        video.preload = "metadata";
        video.setAttribute("aria-hidden", "true");
        thumb.appendChild(video);
      } else {
        const img = document.createElement("img");
        img.src = job.preview_url;
        img.alt = "";
        img.loading = "lazy";
        thumb.appendChild(img);
      }
      return thumb;
    }
    const placeholder = document.createElement("span");
    placeholder.className = "remix-history-thumb-placeholder";
    placeholder.textContent = historyStatusLabel(job.status);
    thumb.appendChild(placeholder);
    return thumb;
  }

  function renderRemixHistoryItem(job) {
    const item = document.createElement("li");
    item.className = "remix-history-row";

    const button = document.createElement("button");
    button.type = "button";
    button.className = "remix-history-item";
    button.dataset.jobId = job.fan_job_id;

    const meta = document.createElement("div");
    meta.className = "remix-history-meta";

    const title = document.createElement("p");
    title.className = "remix-history-meta-title";
    title.textContent = historyItemTitle(job);

    const sub = document.createElement("p");
    sub.className = "remix-history-meta-sub";
    sub.textContent = historyItemSubtitle(job);

    const row = document.createElement("div");
    row.className = "remix-history-meta-row";

    const badge = document.createElement("span");
    badge.className = `remix-history-badge ${historyStatusClass(job.status)}`.trim();
    badge.textContent = historyStatusLabel(job.status);

    const date = document.createElement("span");
    date.className = "remix-history-date";
    date.textContent = formatHistoryDate(job.created_at);

    row.append(badge, date);
    meta.append(title, sub, row);
    button.append(renderRemixHistoryThumb(job), meta);
    button.addEventListener("click", () => onRemixHistoryItemClick(job));
    item.appendChild(button);

    if (canExtendRemix(job)) {
      const extendBtn = document.createElement("button");
      extendBtn.type = "button";
      extendBtn.className = "remix-history-extend-btn";
      extendBtn.textContent = "Extend";
      extendBtn.title = "Continue this remix from its output";
      extendBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        void extendRemixFromHistory(job);
      });
      item.appendChild(extendBtn);
    }

    return item;
  }

  function renderRemixHistoryList({ append = false } = {}) {
    if (!els.remixHistoryList) return;
    if (!append) els.remixHistoryList.replaceChildren();
    if (!remixHistoryJobs.length) {
      const empty = document.createElement("li");
      const copy = document.createElement("p");
      copy.className = "remix-history-empty";
      copy.textContent = API
        ? "No remixes yet — create one and it will show up here."
        : "Connect API to load your remix history.";
      empty.appendChild(copy);
      els.remixHistoryList.appendChild(empty);
      return;
    }
    const startIndex = append ? els.remixHistoryList.querySelectorAll(".remix-history-row").length : 0;
    remixHistoryJobs.slice(startIndex).forEach((job) => {
      els.remixHistoryList.appendChild(renderRemixHistoryItem(job));
    });
  }

  function syncRemixHistoryLoadMore() {
    if (!els.remixHistoryLoadMore) return;
    els.remixHistoryLoadMore.hidden = !remixHistoryCursor || remixHistoryLoading;
    els.remixHistoryLoadMore.disabled = remixHistoryLoading;
    els.remixHistoryLoadMore.textContent = remixHistoryLoading ? "Loading…" : "Load more";
  }

  async function fetchRemixHistory({ cursor = null, append = false } = {}) {
    if (!API) {
      setRemixHistoryStatus("API not configured — history unavailable.", { error: true });
      remixHistoryJobs = [];
      remixHistoryCursor = null;
      renderRemixHistoryList();
      syncRemixHistoryLoadMore();
      return;
    }
    if (remixHistoryLoading) return;
    remixHistoryLoading = true;
    syncRemixHistoryLoadMore();
    if (!append) setRemixHistoryStatus("Loading your remixes…");
    try {
      const params = new URLSearchParams({ limit: String(REMIX_HISTORY_PAGE_SIZE) });
      if (cursor) params.set("cursor", cursor);
      const data = await apiGet(`${REMIX_HISTORY_PATH}?${params.toString()}`);
      const jobs = Array.isArray(data.jobs) ? data.jobs : [];
      remixHistoryJobs = append ? remixHistoryJobs.concat(jobs) : jobs;
      remixHistoryCursor = data.next_cursor || null;
      remixHistoryLoaded = true;
      setRemixHistoryStatus("");
      renderRemixHistoryList({ append });
      syncRemixHistoryLoadMore();
    } catch (error) {
      const detail = error?.message || "Could not load remix history.";
      setRemixHistoryStatus(detail, { error: true });
      if (!append) {
        remixHistoryJobs = [];
        renderRemixHistoryList();
      }
      syncRemixHistoryLoadMore();
    } finally {
      remixHistoryLoading = false;
      syncRemixHistoryLoadMore();
    }
  }

  function openRemixHistoryDrawer() {
    if (!els.remixHistoryDrawer || !els.remixHistoryBackdrop) return;
    remixHistoryOpen = true;
    els.remixHistoryDrawer.hidden = false;
    els.remixHistoryBackdrop.hidden = false;
    els.remixHistoryDrawer.classList.add("open");
    document.body.classList.add("remix-history-open");
    if (els.remixHistoryToggle) els.remixHistoryToggle.setAttribute("aria-expanded", "true");
    if (!remixHistoryLoaded) void fetchRemixHistory();
  }

  function closeRemixHistoryDrawer() {
    if (!els.remixHistoryDrawer || !els.remixHistoryBackdrop) return;
    remixHistoryOpen = false;
    els.remixHistoryDrawer.classList.remove("open");
    els.remixHistoryDrawer.hidden = true;
    els.remixHistoryBackdrop.hidden = true;
    document.body.classList.remove("remix-history-open");
    if (els.remixHistoryToggle) els.remixHistoryToggle.setAttribute("aria-expanded", "false");
  }

  function toggleRemixHistoryDrawer() {
    if (remixHistoryOpen) closeRemixHistoryDrawer();
    else openRemixHistoryDrawer();
  }

  async function onRemixHistoryItemClick(job) {
    if (!job?.fan_job_id) return;
    if (job.status === "complete" && job.preview_url) {
      showPreview(job.preview_url, job);
      closeRemixHistoryDrawer();
      return;
    }
    if (!API) {
      setRemixHistoryStatus("API not configured — cannot open this remix.", { error: true });
      return;
    }
    setRemixHistoryStatus("Opening remix…");
    try {
      const fullJob = await apiGet(`/fan/jobs/${job.fan_job_id}`);
      if (fullJob.status === "complete" && fullJob.preview_url) {
        setRemixHistoryStatus("");
        showPreview(fullJob.preview_url, fullJob);
        closeRemixHistoryDrawer();
        return;
      }
      if (
        fullJob.status === "queued" ||
        fullJob.status === "running" ||
        fullJob.status === "queued_external"
      ) {
        const { statusEl, createBtn } = historyPollTargets();
        if (statusEl && createBtn) {
          activePollJobId = fullJob.fan_job_id;
          clearPollTimer();
          createBtn.disabled = true;
          setStatus(statusEl, pollStatusMessage(fullJob));
          pollTimer = window.setTimeout(
            () => pollJob(fullJob.fan_job_id, statusEl, createBtn, 0),
            500
          );
        }
        setRemixHistoryStatus(`${historyStatusLabel(fullJob.status)} — check status in the studio.`);
        closeRemixHistoryDrawer();
        return;
      }
      if (fullJob.status === "failed") {
        setRemixHistoryStatus(fullJob.message || "This remix failed.", { error: true });
        return;
      }
      setRemixHistoryStatus(historyStatusLabel(fullJob.status));
    } catch (error) {
      setRemixHistoryStatus(error?.message || "Could not open remix.", { error: true });
    }
  }

  function historyPollTargets() {
    if (els.guidedPanel && !els.guidedPanel.hidden) {
      return { statusEl: els.guidedStatus, createBtn: els.guidedCreateBtn };
    }
    if (els.customPanel && !els.customPanel.hidden) {
      return { statusEl: els.customStatus, createBtn: els.customCreateBtn };
    }
    return { statusEl: els.quickStatus, createBtn: els.quickCreateBtn };
  }

  async function trackExtendRemixEvent(job) {
    const payload = {
      source_job_id: job.fan_job_id,
      output_mode: job.output_mode,
      workflow: job.workflow,
      scene_id: job.scene_id,
    };
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_extend_remix", payload);
    }
    if (!API) return;
    try {
      await fetch(`${API}/fan/events`, {
        method: "POST",
        headers: apiHeaders(),
        credentials: "include",
        body: JSON.stringify({ event_type: "fan_extend_remix", ...payload }),
      });
    } catch {
      /* analytics best-effort */
    }
  }

  async function extendRemixFromHistory(job) {
    if (!canExtendRemix(job)) return;
    const { statusEl, createBtn } = historyPollTargets();
    if (!statusEl || !createBtn) {
      setRemixHistoryStatus("Open Quick, Guided, or Advanced to extend a remix.", { error: true });
      return;
    }
    closeRemixHistoryDrawer();
    void trackExtendRemixEvent(job);
    await startJob({ source_job_id: job.fan_job_id }, statusEl, createBtn);
  }

  function bindRemixHistoryEvents() {
    els.remixHistoryToggle?.addEventListener("click", toggleRemixHistoryDrawer);
    els.remixHistoryClose?.addEventListener("click", closeRemixHistoryDrawer);
    els.remixHistoryBackdrop?.addEventListener("click", closeRemixHistoryDrawer);
    els.remixHistoryLoadMore?.addEventListener("click", () => {
      if (!remixHistoryCursor || remixHistoryLoading) return;
      void fetchRemixHistory({ cursor: remixHistoryCursor, append: true });
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && remixHistoryOpen) closeRemixHistoryDrawer();
    });
  }

  function formatResetsIn(iso) {
    if (!iso) return "";
    const ms = new Date(iso).getTime() - Date.now();
    if (ms <= 0) return "soon";
    const min = Math.ceil(ms / 60000);
    if (min < 60) return `in ${min} min`;
    return `in ${Math.ceil(min / 60)} hr`;
  }

  function isRateLimitExhausted() {
    return Boolean(rateLimitState && rateLimitState.remaining <= 0);
  }

  function renderRateLimit(data) {
    if (!els.rateLimit || !data) return;
    rateLimitState = data;
    const limit = Number(data.limit) || 0;
    const remaining = Math.max(0, Number(data.remaining) || 0);
    const resetsAt = data.resets_at || null;
    els.rateLimit.hidden = false;
    els.rateLimit.classList.remove("studio-rate-limit--low", "studio-rate-limit--exhausted");
    const pct = limit > 0 ? (remaining / limit) * 100 : 0;
    if (els.rateFill) els.rateFill.style.width = `${pct}%`;
    if (els.rateTrack) {
      els.rateTrack.setAttribute("aria-valuemax", String(limit));
      els.rateTrack.setAttribute("aria-valuenow", String(remaining));
    }
    let label = `${remaining} remix${remaining === 1 ? "" : "es"} left this hour`;
    if (remaining === 0) {
      els.rateLimit.classList.add("studio-rate-limit--exhausted");
      const reset = formatResetsIn(resetsAt);
      label = reset ? `Hourly limit reached — more ${reset}` : "Hourly limit reached — try again later";
      if (els.rateTrack) els.rateTrack.setAttribute("aria-valuetext", label);
    } else if (remaining <= 10) {
      els.rateLimit.classList.add("studio-rate-limit--low");
      if (els.rateTrack) els.rateTrack.setAttribute("aria-valuetext", label);
    } else if (els.rateTrack) {
      els.rateTrack.setAttribute("aria-valuetext", label);
    }
    if (els.rateLabel) els.rateLabel.textContent = label;
  }

  async function refreshRateLimit() {
    if (!API || !els.rateLimit) return;
    try {
      const data = await apiGet("/fan/rate-limit");
      renderRateLimit(data);
    } catch {
      els.rateLimit.hidden = true;
    }
  }

  function scheduleRateLimitRefresh() {
    if (rateLimitRefreshTimer) window.clearInterval(rateLimitRefreshTimer);
    if (!API) return;
    rateLimitRefreshTimer = window.setInterval(() => {
      if (document.visibilityState === "visible") void refreshRateLimit();
    }, 60000);
  }

  function hideAdvancedPromptPreview() {
    if (els.advancedPromptPreview) els.advancedPromptPreview.hidden = true;
    if (els.advancedPromptText) els.advancedPromptText.textContent = "";
    if (els.advancedPromptHint) els.advancedPromptHint.textContent = "";
    hideCharacterRefsPreview();
  }

  function hideCharacterRefsPreview() {
    if (els.characterRefsPreview) els.characterRefsPreview.hidden = true;
    if (els.characterRefsStrip) els.characterRefsStrip.replaceChildren();
    if (els.characterRefsWarn) {
      els.characterRefsWarn.hidden = true;
      els.characterRefsWarn.textContent = "";
    }
  }

  function renderCharacterRefsPreview(data) {
    if (!els.characterRefsPreview || activeStudioContext().panel !== "custom") {
      hideCharacterRefsPreview();
      return;
    }
    const refs = data?.character_refs;
    const missing = data?.missing_live_characters;
    if ((!refs || !refs.length) && (!missing || !missing.length)) {
      hideCharacterRefsPreview();
      return;
    }
    els.characterRefsPreview.hidden = false;
    if (els.characterRefsStrip) {
      els.characterRefsStrip.replaceChildren();
      for (const ref of refs || []) {
        for (const view of ref.views || []) {
          const wrap = document.createElement("div");
          wrap.className = "character-ref-thumb";
          const img = document.createElement("img");
          img.src = view.url;
          img.alt = `${ref.display_name} ${view.slot_label || view.slot_id}`;
          img.loading = "lazy";
          const label = document.createElement("span");
          const lens = view.lens_class ? ` · ${view.lens_class}` : "";
          label.textContent = `${ref.display_name}: ${view.slot_label || view.slot_id}${lens}`;
          wrap.append(img, label);
          els.characterRefsStrip.appendChild(wrap);
        }
      }
    }
    if (els.characterRefsWarn) {
      if (missing && missing.length) {
        els.characterRefsWarn.hidden = false;
        els.characterRefsWarn.textContent = `No live references yet for: ${missing.join(", ")}`;
      } else {
        els.characterRefsWarn.hidden = true;
        els.characterRefsWarn.textContent = "";
      }
    }
  }

  function renderAdvancedPromptPreview(data) {
    if (!els.advancedPromptPreview || activeStudioContext().panel !== "custom") {
      hideAdvancedPromptPreview();
      return;
    }
    const prompt = data?.resolved_prompt;
    if (!prompt) {
      hideAdvancedPromptPreview();
      return;
    }
    els.advancedPromptPreview.hidden = false;
    if (els.advancedPromptText) els.advancedPromptText.textContent = prompt;
    if (els.advancedPromptHint) {
      const maxLen = data.prompt_max_length;
      const source = data.prompt_source || "default";
      const lenNote = maxLen ? `${prompt.length}/${maxLen} chars` : "";
      els.advancedPromptHint.textContent = [source, lenNote].filter(Boolean).join(" · ");
    }
    renderCharacterRefsPreview(data);
  }

  function hideGrokProgress() {
    if (els.grokProgress) {
      els.grokProgress.hidden = true;
      els.grokProgress.classList.remove("is-active");
    }
    if (els.grokSteps) els.grokSteps.replaceChildren();
    if (els.grokSummary) els.grokSummary.textContent = "";
  }

  function renderGrokProgress(progress, { active = false } = {}) {
    if (!els.grokProgress || !progress?.applicable) {
      hideGrokProgress();
      return;
    }
    els.grokProgress.hidden = false;
    els.grokProgress.classList.toggle("is-active", active);
    const steps = progress.steps || [];
    const current = progress.current_step;
    if (els.grokSteps) {
      els.grokSteps.replaceChildren();
      steps.forEach((step, index) => {
        const li = document.createElement("li");
        li.className = "studio-grok-progress__step";
        const stepNum = index + 1;
        if (active && current != null && current > 0) {
          if (stepNum < current) li.classList.add("is-done");
          else if (stepNum === current) li.classList.add("is-active");
        }
        li.textContent = step.label;
        els.grokSteps.appendChild(li);
      });
    }
    if (els.grokSummary) {
      if (active && progress.current_label) {
        const base = progress.summary || "";
        els.grokSummary.textContent = base
          ? `${progress.current_label}… · ${base}`
          : `${progress.current_label}…`;
      } else {
        els.grokSummary.textContent = progress.summary || "";
      }
    }
  }

  function buildPlanPayload() {
    const ctx = activeStudioContext();
    if (ctx.panel === "guided") {
      if (!selectedGuidedPreset || !selectedGuidedScope || !guidedScenePick?.scene_id) return null;
      const finalPrompt = resolvedGuidedPromptForJob();
      if (!finalPrompt) return null;
      return {
        workflow: "guided",
        guided_preset_id: selectedGuidedPreset.id,
        guided_scope: selectedGuidedScope,
        scene_id: guidedScenePick.scene_id,
        guided_prompt: finalPrompt,
        aspect: els.guidedAspect?.value || "2.39:1",
        gen_resolution: els.guidedResolution?.value || "720p",
      };
    }
    if (ctx.panel === "custom") {
      if (!selectedCustomAsset) return null;
      const sourceType =
        selectedCustomAsset.source_type === "film" ? "film" : customSourceType;
      return {
        workflow: "custom",
        source_type: sourceType,
        asset_id: selectedCustomAsset.id,
        template_id: els.customTemplate.value,
        style_id: els.customStyle.value,
        aspect: els.customAspect.value,
        output_mode: els.customOutputMode.value,
        audio_mode: audioModeFromCheckbox(els.customRetainAudio.checked),
        ...buildGenJobFields(
          els.customOutputMode.value,
          els.customResolution,
          els.customUserText,
          selectedModel(),
          {
            targetEl: els.customGrokTarget,
            extendEl: els.customGrokExtend,
            lane: sourceType,
          }
        ),
        ...currentSlicePayload(),
      };
    }
    const lane = activeQuickLane();
    const select = laneSelect(lane);
    const assetId = select?.value;
    if (!assetId) return null;
    const resolved = resolveStylePack(lane);
    return {
      workflow: "quick",
      source_type: lane,
      asset_id: assetId,
      template_id: resolved.template_id,
      style_id: resolved.style_id,
      aspect: els.quickAspect.value || resolved.aspect,
      output_mode: els.outputMode.value,
      audio_mode: audioModeFromCheckbox(els.retainAudio.checked),
      ...buildGenJobFields(els.outputMode.value, els.quickResolution, els.quickUserText, quickModel()),
    };
  }

  async function refreshGrokPlan() {
    if (!API || activeGrokPolling) return;
    const payload = buildPlanPayload();
    if (!payload || !isExternalGenOutput(payload.output_mode)) {
      hideGrokProgress();
      hideAdvancedPromptPreview();
      return;
    }
    try {
      const response = await fetch(`${API}/fan/jobs/plan`, {
        method: "POST",
        headers: apiHeaders(),
        credentials: "include",
        body: JSON.stringify(payload),
      });
      let data = {};
      try {
        data = await response.json();
      } catch {
        hideGrokProgress();
        hideAdvancedPromptPreview();
        return;
      }
      if (!response.ok) {
        hideGrokProgress();
        hideAdvancedPromptPreview();
        return;
      }
      renderGrokProgress(data.grok_progress, { active: false });
      renderAdvancedPromptPreview(data);
    } catch {
      hideGrokProgress();
      hideAdvancedPromptPreview();
    }
  }

  function scheduleGrokPlanRefresh() {
    if (grokPlanTimer) window.clearTimeout(grokPlanTimer);
    grokPlanTimer = window.setTimeout(() => void refreshGrokPlan(), 250);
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
    return adapters[0]?.id || DEFAULT_MODEL_ID;
  }

  function selectedModel() {
    return els.studioModel?.value || preferredAdapter();
  }

  function quickModel() {
    return QUICK_MODEL_ID;
  }

  function adapterInfo(adapterId) {
    return (
      (genCapabilities.adapters || []).find((a) => a.id === adapterId) ||
      KNOWN_GEN_ADAPTERS[adapterId] ||
      null
    );
  }

  function adapterSupportsAudioRetain(adapterId) {
    const info = adapterInfo(adapterId);
    if (!info) return false;
    return (
      info.audio_retain_supported ??
      (info.audio_retain === true || info.audio_retain === "partial")
    );
  }

  function adapterSupportsPrompt(adapterId) {
    const info = adapterInfo(adapterId);
    if (!info) return false;
    return info.prompt_supported !== false;
  }

  function promptMaxLength(adapterId) {
    return adapterInfo(adapterId)?.prompt_max_length || 500;
  }

  function isExternalGenOutput(outputMode) {
    return EXTERNAL_GEN_MODES.includes(outputMode);
  }

  function usesGenPrompt(outputMode, modelId) {
    return isExternalGenOutput(outputMode) && adapterSupportsPrompt(modelId);
  }

  function showsGrokResolution(outputMode, modelId) {
    return modelId === "grok_imagine" && outputMode === "animated" && modelResolutions(modelId).length > 0;
  }

  function activeStudioContext() {
    if (!els.customPanel.hidden) {
      const lane =
        selectedCustomAsset?.source_type === "film" ? "film" : customSourceType;
      return {
        panel: "custom",
        lane,
        outputMode: els.customOutputMode.value,
        outputModeEl: els.customOutputMode,
        aspectEl: els.customAspect,
        audioFieldEl: els.customAudioField,
        audioCheckboxEl: els.customRetainAudio,
        genAdvancedEl: els.customGenAdvanced,
        resolutionEl: els.customResolution,
        genAdvancedHintEl: els.customGenAdvancedHint,
        textFieldEl: els.customTextField,
        textLabelEl: els.customTextLabel,
        textHintEl: els.customTextHint,
        userTextEl: els.customUserText,
        statusEl: els.customStatus,
        createBtn: els.customCreateBtn,
      };
    }
    const lane = activeQuickLane();
    return {
      panel: "quick",
      lane,
      outputMode: els.outputMode.value,
      outputModeEl: els.outputMode,
      aspectEl: els.quickAspect,
      audioFieldEl: els.audioField,
      audioCheckboxEl: els.retainAudio,
      genAdvancedEl: els.quickGenAdvanced,
      resolutionEl: els.quickResolution,
      genAdvancedHintEl: els.quickGenAdvancedHint,
      textFieldEl: els.quickTextField,
      textLabelEl: els.quickTextLabel,
      textHintEl: els.quickTextHint,
      userTextEl: els.quickUserText,
      statusEl: els.quickStatus,
      createBtn: els.quickCreateBtn,
    };
  }

  function parseGrokDurationField(value) {
    const parsed = parseInt(String(value ?? "0"), 10);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : undefined;
  }

  function buildGenJobFields(
    outputMode,
    resolutionEl,
    userTextEl,
    modelId = selectedModel(),
    { targetEl, extendEl, lane } = {}
  ) {
    const fields = {
      gen_adapter: isExternalGenOutput(outputMode) ? modelId : undefined,
      gen_resolution: showsGrokResolution(outputMode, modelId) ? resolutionEl?.value : undefined,
      user_text: userTextEl?.value?.trim() || undefined,
    };
    if (modelId === "grok_imagine" && (lane === "scene" || lane === "film")) {
      if (outputMode === "animated" && targetEl) {
        fields.gen_target_sec = parseGrokDurationField(targetEl.value);
      }
      if (outputMode === "long_remix" && extendEl) {
        fields.gen_extend_sec = parseGrokDurationField(extendEl.value) ?? 0;
      }
    }
    return fields;
  }

  function syncGrokDurationFields(outputMode, modelId, lane, { targetField, targetEl, extendField, extendEl } = {}) {
    const sceneLane = lane === "scene" || lane === "film";
    const grokScene = modelId === "grok_imagine" && sceneLane;
    const showTarget = grokScene && outputMode === "animated";
    const showExtend = grokScene && outputMode === "long_remix";
    if (targetField) targetField.hidden = !showTarget;
    if (extendField) extendField.hidden = !showExtend;
    if (!showTarget && targetEl) targetEl.value = "0";
    if (!showExtend && extendEl) extendEl.value = "0";
  }

  function modelResolutions(modelId) {
    const resolutions = adapterInfo(modelId)?.resolutions;
    return Array.isArray(resolutions) ? resolutions : [];
  }

  function syncGenAdvancedField(fieldEl, resolutionEl, hintEl, outputMode, modelId, aspect) {
    const show = showsGrokResolution(outputMode, modelId);
    if (fieldEl) fieldEl.hidden = !show;
    if (!show || !resolutionEl) return;
    const allowed = modelResolutions(modelId);
    Array.from(resolutionEl.options).forEach((opt) => {
      const ok = allowed.includes(opt.value);
      opt.hidden = !ok;
      opt.disabled = !ok;
    });
    if (!allowed.includes(resolutionEl.value)) {
      resolutionEl.value = allowed[0] || "720p";
    }
    if (hintEl) {
      const aspectNote =
        aspect === "2.39:1"
          ? " Cinemascope (2.39:1) sends aspect_ratio 16:9 to Grok — widest landscape Grok supports."
          : "";
      hintEl.textContent = `720p/480p applies to Grok short video (/videos/generations).${aspectNote} Long remix inherits aspect from your mezzanine slice. Mezzanine clip mode does not use Grok.`;
    }
  }

  function modelOutputModes(modelId) {
    const modes = adapterInfo(modelId)?.output_modes;
    return Array.isArray(modes) ? modes : ["animated", "long_remix"];
  }

  function modelAspects(modelId, lane) {
    const aspects = adapterInfo(modelId)?.aspects || ["9:16", "16:9", "1:1", "4:5"];
    if ((lane === "scene" || lane === "film") && aspects.includes("2.39:1")) {
      return ["2.39:1", ...aspects.filter((a) => a !== "2.39:1")];
    }
    return aspects;
  }

  function seedStudioModels() {
    if (!els.studioModel) return;
    fillSelect(
      els.studioModel,
      [{ id: DEFAULT_MODEL_ID, label: "Grok Imagine" }],
      (a) => a.id,
      (a) => a.label
    );
    els.studioModel.value = DEFAULT_MODEL_ID;
    els.studioModel.disabled = true;
    els.studioModel.setAttribute("aria-busy", "true");
  }

  function populateStudioModels() {
    const chain = genCapabilities.fallback_chain || [];
    const adapters = genCapabilities.adapters || [];
    const withModes = adapters.filter((a) => modelOutputModes(a.id).length);
    const configured =
      genCapabilities.gen_mode === "stub"
        ? withModes
        : withModes.filter((a) => a.configured !== false);
    const pool = configured.length ? configured : withModes;
    const ordered = [
      ...chain.map((id) => pool.find((a) => a.id === id)).filter(Boolean),
      ...pool.filter((a) => !chain.includes(a.id)),
    ];
    const previous = els.studioModel?.value;
    fillSelect(
      els.studioModel,
      ordered.length ? ordered : [{ id: DEFAULT_MODEL_ID, label: "Grok Imagine" }],
      (a) => a.id,
      (a) => {
        const max = a.max_duration_sec ? ` · ≤${a.max_duration_sec}s` : "";
        return `${a.label || a.id}${max}`;
      }
    );
    const pick =
      (previous && ordered.some((a) => a.id === previous) && previous) || preferredAdapter();
    if (pick) els.studioModel.value = pick;
    els.studioModel.disabled = false;
    els.studioModel.removeAttribute("aria-busy");
  }

  function modelHint(modelId, outputMode) {
    const adapter = adapterInfo(modelId);
    const mode = genCapabilities.gen_mode || "stub";
    let hint = `${adapter?.label || modelId} selected. `;
    if (mode === "live" && adapter?.configured === false) {
      hint += "API key not configured — job will fall back to the next adapter in chain. ";
    }
    if (mode === "stub" && EXTERNAL_GEN_MODES.includes(outputMode)) {
      hint +=
        outputMode === "long_remix"
          ? "Stub mode returns a still preview until live mode + keys are set."
          : "Stub mode returns a still preview until live mode + keys are set.";
    } else if (modelId === "grok_imagine" && outputMode === "long_remix") {
      hint += "Reimagine your trimmed scene, then optionally add more seconds.";
    } else if (modelId === "kling" && outputMode === "long_remix") {
      hint += "Image-to-video from scene still, then Kling video extensions.";
    } else if (outputMode === "animated") {
      hint +=
        modelId === "grok_imagine"
          ? "Grok short remix — reimagine trimmed scene; optional output length. Still sources use animated photo."
          : "Gen short video — prompt and aspect apply. Source image from still or scene thumb.";
    } else if (outputMode === "long_remix") {
      hint += "Generative remix — prompt applies; resolution inherits from mezzanine slice.";
    } else if (outputMode === "short_video") {
      hint += "Mezzanine FFmpeg clip — retains original audio when supported. No Grok prompt or 720p.";
    } else {
      hint += "Platform rendering for static images.";
    }
    if (adapter?.max_duration_sec && isExternalGenOutput(outputMode)) {
      hint += ` Max ${adapter.max_duration_sec}s.`;
    }
    return hint;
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

  function syncVideoGenControls(outputMode, audioFieldEl, audioCheckboxEl, modelId) {
    if (audioCheckboxEl) {
      const adapterId = EXTERNAL_GEN_MODES.includes(outputMode) ? modelId : null;
      syncAudioRetain(audioCheckboxEl, audioFieldEl, outputMode, adapterId);
    } else {
      const isVideo = ["short_video", "long_remix"].includes(outputMode);
      audioFieldEl.hidden = !isVideo;
    }
  }

  async function ensureSceneCatalog() {
    if (scenesCatalogLoaded || catalogSource !== "api" || !API) return;
    if (scenesCatalogLoading) {
      await scenesCatalogLoading;
      return;
    }
    scenesCatalogLoading = (async () => {
      const data = await apiGet("/fan/assets?type=scene");
      catalog.assets.scenes = data.assets || [];
      scenesCatalogLoaded = true;
    })();
    try {
      await scenesCatalogLoading;
    } finally {
      scenesCatalogLoading = null;
    }
  }

  async function loadData() {
    if (!API) {
      await loadStaticData();
      scenesCatalogLoaded = true;
      return;
    }
    try {
      const [metaRes, templatesRes, genRes, stillsRes, onesheetsRes, quickScenesRes] =
        await Promise.all([
          apiGet("/fan/catalog?lite=1"),
          apiGet("/fan/templates"),
          apiGet("/fan/gen/capabilities").catch(() => ({ adapters: [], fallback_chain: [] })),
          apiGet("/fan/assets?type=still"),
          apiGet("/fan/assets?type=onesheet"),
          apiGet("/fan/assets?type=scene&quick=1"),
        ]);
      genCapabilities = genRes;
      if (!metaRes.assets) {
        throw new Error("/fan/catalog missing assets");
      }
      catalog = {
        assets: {
          stills: stillsRes.assets?.length ? stillsRes.assets : metaRes.assets.stills || [],
          onesheets: onesheetsRes.assets?.length
            ? onesheetsRes.assets
            : metaRes.assets.onesheets || [],
          scenes: quickScenesRes.assets || [],
          trailers: metaRes.assets.trailers || [],
          film: metaRes.assets.film,
        },
      };
      templates = templatesRes;
      catalogSource = "api";
      scenesCatalogLoaded = false;
    } catch (apiError) {
      console.warn("Studio API catalog failed, using static copy:", apiError);
      await loadStaticData();
      scenesCatalogLoaded = true;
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
    if (!select) return;
    select.innerHTML = "";
    options.forEach((option) => {
      const node = document.createElement("option");
      node.value = getValue(option);
      node.textContent = getLabel(option);
      select.appendChild(node);
    });
  }

  function aspectsForJob(template, outputMode, lane, modelId) {
    const templateAspects = template?.aspects || ["1:1"];
    const useModelAspects =
      VIDEO_OUTPUT_MODES.includes(outputMode) || lane === "scene" || lane === "film";
    const ids = useModelAspects
      ? modelAspects(modelId, lane)
      : templateAspects.filter((id) => modelAspects(modelId, lane).includes(id));
    const chosen = ids.length ? ids : modelAspects(modelId, lane);
    return chosen.map((id) => ({ id, name: ASPECT_LABELS[id] || id }));
  }

  function syncAspectSelect(selectEl, template, outputMode, preferred, lane, modelId) {
    if (!selectEl) return;
    const options = aspectsForJob(template, outputMode, lane, modelId);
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

  function outputModesForLane(lane, modelId) {
    const genModes = modelOutputModes(modelId);
    if (lane === "film") {
      return genModes.includes("long_remix") ? ["long_remix"] : [];
    }
    const allowed = ["static"];
    if (genModes.includes("animated")) {
      allowed.push("animated");
    }
    if ((lane === "scene" || lane === "film") && genModes.includes("long_remix")) {
      allowed.push("long_remix");
    }
    if (lane === "scene") {
      allowed.push("short_video");
    }
    return allowed;
  }

  function outputModeOptionLabel(value, modelId) {
    if (value === "animated") {
      if (modelId === "grok_imagine") return "Grok short remix (reimagine scene)";
      if (modelOutputModes(modelId).includes("animated")) return "Gen short video (prompt)";
      return "Animated photo";
    }
    if (value === "long_remix") {
      if (modelId === "grok_imagine") return "Grok extender (reimagine + add time)";
      return "Long remix (prompt)";
    }
    if (value === "short_video") return "Mezzanine clip (original audio, no AI)";
    return null;
  }

  function coerceGenFriendlyOutputMode(selectEl, lane, modelId) {
    if (!selectEl || lane !== "scene") return;
    const genModes = modelOutputModes(modelId);
    if (genModes.includes("animated") && selectEl.value === "short_video") {
      selectEl.value = "animated";
    }
  }

  function defaultSceneOutputMode(selectEl, lane, modelId) {
    if (!selectEl || lane !== "scene") return;
    const allowed = outputModesForLane(lane, modelId);
    if (allowed.includes("animated") && selectEl.value === "static") {
      selectEl.value = "animated";
    }
  }

  function updateOutputModes(selectEl, lane, audioFieldEl, audioCheckboxEl, modelId, { applyDefaults = false } = {}) {
    const allowed = outputModesForLane(lane, modelId);
    Array.from(selectEl.options).forEach((opt) => {
      const show = allowed.includes(opt.value);
      opt.hidden = !show;
      opt.disabled = !show;
      const customLabel = outputModeOptionLabel(opt.value, modelId);
      if (customLabel) opt.textContent = customLabel;
    });
    if (!allowed.includes(selectEl.value)) {
      selectEl.value = allowed.includes("animated") ? "animated" : allowed[0] || "static";
    }
    coerceGenFriendlyOutputMode(selectEl, lane, modelId);
    if (applyDefaults) {
      defaultSceneOutputMode(selectEl, lane, modelId);
    }
    if (audioFieldEl) {
      syncVideoGenControls(selectEl.value, audioFieldEl, audioCheckboxEl, modelId);
    }
  }

  function syncModelDrivenUI({ applySceneDefaults = false } = {}) {
    const quickModelId = quickModel();
    const customModelId = selectedModel();
    const ctx = activeStudioContext();
    const quickLane = activeQuickLane();
    const customLane =
      selectedCustomAsset?.source_type === "film" ? "film" : customSourceType;
    const quickTemplate = getTemplate(resolveStylePack(quickLane).template_id);
    const customTemplate = getTemplate(els.customTemplate.value);

    if (els.studioModelHint && els.customPanel && !els.customPanel.hidden) {
      els.studioModelHint.textContent = modelHint(customModelId, els.customOutputMode.value);
    }

    updateOutputModes(els.outputMode, quickLane, els.audioField, els.retainAudio, quickModelId, {
      applyDefaults: applySceneDefaults && ctx.panel === "quick",
    });
    updateOutputModes(
      els.customOutputMode,
      customLane,
      els.customAudioField,
      els.customRetainAudio,
      customModelId,
      { applyDefaults: applySceneDefaults && ctx.panel === "custom" && customLane === "scene" }
    );

    syncAspectSelect(
      els.quickAspect,
      quickTemplate,
      els.outputMode.value,
      resolveStylePack(quickLane).aspect,
      quickLane,
      quickModelId
    );
    if (customTemplate) {
      syncAspectSelect(
        els.customAspect,
        customTemplate,
        els.customOutputMode.value,
        els.customAspect.value,
        customLane,
        customModelId
      );
    }

    const quickAspect = els.quickAspect?.value;
    const customAspect = els.customAspect?.value;
    syncGenAdvancedField(
      els.quickGenAdvanced,
      els.quickResolution,
      els.quickGenAdvancedHint,
      els.outputMode.value,
      quickModelId,
      quickAspect
    );
    syncGenAdvancedField(
      els.customGenAdvanced,
      els.customResolution,
      els.customGenAdvancedHint,
      els.customOutputMode.value,
      customModelId,
      customAspect
    );
    syncGrokDurationFields(els.customOutputMode.value, customModelId, customLane, {
      targetField: els.customGrokTargetField,
      targetEl: els.customGrokTarget,
      extendField: els.customGrokExtendField,
      extendEl: els.customGrokExtend,
    });
    syncQuickTextField();
    syncCustomTextField();
    syncPreviewAspect();
    scheduleGrokPlanRefresh();
  }

  function syncTextOrPromptField(fieldEl, textareaEl, labelEl, hintEl, template, outputMode, modelId) {
    const userTextCfg = template?.userText;
    const genPrompt = usesGenPrompt(outputMode, modelId);
    const show = !!userTextCfg || genPrompt;
    fieldEl.hidden = !show;
    if (!show) {
      textareaEl.value = "";
      textareaEl.required = false;
      if (hintEl) {
        hintEl.hidden = true;
        hintEl.textContent = "";
      }
      return;
    }

    if (genPrompt && !userTextCfg) {
      if (labelEl) labelEl.textContent = "Prompt (gen model)";
      textareaEl.maxLength = promptMaxLength(modelId);
      textareaEl.required = false;
      if (outputMode === "long_remix") {
        textareaEl.placeholder = "Optional steer — mood, lighting, or look for reimagine + extend…";
      } else {
        textareaEl.placeholder = "Optional steer — mood, motion, or look for reimagine…";
      }
      if (hintEl) {
        hintEl.hidden = false;
        const styleNote =
          activeStudioContext().panel === "quick"
            ? "Style pack auto-crafts a remix prompt when blank."
            : "Template style auto-crafts a remix prompt when blank — add text to steer.";
        hintEl.textContent = `Optional — ${styleNote} Mezzanine clip mode does not use this field.`;
      }
      return;
    }

    if (userTextCfg && !genPrompt) {
      if (labelEl) labelEl.textContent = "Your text";
      textareaEl.maxLength = userTextCfg.maxLength || 180;
      textareaEl.required = !!userTextCfg.required;
      textareaEl.placeholder = userTextCfg.required
        ? "Required hook or quote…"
        : "Optional quote or hook…";
      if (hintEl) {
        hintEl.hidden = true;
        hintEl.textContent = "";
      }
      return;
    }

    if (genPrompt) {
      if (labelEl) labelEl.textContent = "Prompt";
      textareaEl.maxLength = Math.max(promptMaxLength(modelId), userTextCfg.maxLength || 180);
      textareaEl.required = false;
      textareaEl.placeholder =
        "Describe motion, mood, or style — also used as overlay text when applicable.";
      if (hintEl) {
        hintEl.hidden = false;
        hintEl.textContent =
          "Sent to the generative model. Also used for captions on static and short-video outputs.";
      }
    } else {
      if (labelEl) labelEl.textContent = "Your text";
      textareaEl.maxLength = userTextCfg.maxLength || 180;
      textareaEl.required = !!userTextCfg.required;
      textareaEl.placeholder = userTextCfg.required
        ? "Required hook or quote…"
        : "Optional quote or hook…";
      if (hintEl) {
        hintEl.hidden = true;
        hintEl.textContent = "";
      }
    }
  }

  function syncQuickTextField() {
    const lane = activeQuickLane();
    const resolved = resolveStylePack(lane);
    const template = getTemplate(resolved.template_id);
    syncTextOrPromptField(
      els.quickTextField,
      els.quickUserText,
      els.quickTextLabel,
      els.quickTextHint,
      template,
      els.outputMode.value,
      quickModel()
    );
  }

  function syncCustomTextField() {
    const template = getTemplate(els.customTemplate.value);
    syncTextOrPromptField(
      els.customTextField,
      els.customUserText,
      els.customTextLabel,
      els.customTextHint,
      template,
      els.customOutputMode.value,
      selectedModel()
    );
  }

  function syncQuickForm({ applySceneDefaults = false } = {}) {
    const lane = activeQuickLane();
    const resolved = resolveStylePack(lane);
    const template = getTemplate(resolved.template_id);
    syncModelDrivenUI({ applySceneDefaults });
    syncAspectSelect(
      els.quickAspect,
      template,
      els.outputMode.value,
      resolved.aspect,
      lane,
      quickModel()
    );
    syncQuickTextField();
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

  function activeAspectId() {
    if (!els.quickPanel.hidden) {
      return els.quickAspect?.value || "1:1";
    }
    if (els.guidedPanel && !els.guidedPanel.hidden) {
      return els.guidedAspect?.value || "2.39:1";
    }
    return els.customAspect?.value || "1:1";
  }

  function syncPreviewAspect() {
    const aspectId = activeAspectId();
    const css = PREVIEW_ASPECT_CSS[aspectId] || "1";
    if (els.preview) {
      els.preview.style.setProperty("--preview-aspect", css);
      els.preview.dataset.aspect = aspectId;
    }
    if (els.previewAspectLabel) {
      const label = ASPECT_LABELS[aspectId] || aspectId;
      els.previewAspectLabel.textContent = `Aspect preview · ${label}`;
    }
  }

  function hideFailureToast() {
    if (els.failureBackdrop) {
      els.failureBackdrop.hidden = true;
      els.failureBackdrop.setAttribute("aria-hidden", "true");
    }
    if (els.failureToast) els.failureToast.hidden = true;
    if (els.failureHints) els.failureHints.innerHTML = "";
  }

  function failureHintsForMessage(message, reason) {
    const lower = (message || "").toLowerCase();
    const hints = [];
    if (reason === "network") {
      hints.push("Long remix first prepares a mezzanine clip — this can take up to a minute on the server.");
      hints.push("Wait 30–60s, then refresh Studio and check if the job completed before retrying.");
    }
    if (reason === "timeout" || lower.includes("timed out") || lower.includes("timeout")) {
      hints.push("Try a shorter scene slice or a still instead of full-film remix.");
      hints.push("Simplify your prompt — long or detailed prompts need more time.");
      hints.push("For Grok Animated, try 480p resolution in advanced settings.");
    }
    if (lower.includes("prompt exceeds") || lower.includes("prompt")) {
      hints.push("Shorten your prompt to fit the model limit.");
    }
    if (
      lower.includes("too long") ||
      lower.includes("shortening your duration") ||
      lower.includes("capped extension")
    ) {
      hints.push("Try Short clip scope (~6s) in Guided — extension after the edit is still experimental.");
      hints.push("In Advanced, use Animated (short video) instead of Long remix unless you need extra runtime.");
    }
    if (lower.includes("grok") || lower.includes("kling") || lower.includes("adapter")) {
      if (
        !lower.includes("too long") &&
        !lower.includes("shortening your duration") &&
        !lower.includes("capped extension")
      ) {
        hints.push("Confirm API keys are saved in ops Integrations.");
      }
    }
    if (lower.includes("rate limit") || lower.includes("rate")) {
      hints.push("Check the remix quota meter above — fan jobs are limited per hour per IP.");
    }
    if (!hints.length) {
      hints.push("Try a simpler style pack, shorter clip, or different output mode.");
    }
    return hints;
  }

  function humanizeFailure(message, reason) {
    const raw = message || "Generation failed.";
    const lower = raw.toLowerCase();
    let title = "Generation didn't finish";
    if (reason === "network") {
      title = "Connection interrupted";
    } else if (reason === "timeout" || lower.includes("timed out")) {
      title = "Request timed out";
    } else if (lower.includes("too complex") || lower.includes("prompt exceeds")) {
      title = "Request was too complex";
    } else if (reason === "rate_limit" || lower.includes("rate limit")) {
      title = "Rate limit reached";
    }
    return {
      title,
      summary: raw,
      hints: failureHintsForMessage(raw, reason),
    };
  }

  function showFailureToast(title, message, hints) {
    if (!els.failureToast) return;
    if (els.failureTitle) els.failureTitle.textContent = title;
    if (els.failureCopy) els.failureCopy.textContent = message;
    if (els.failureHints) {
      els.failureHints.innerHTML = "";
      (hints || []).forEach((hint) => {
        const li = document.createElement("li");
        li.textContent = hint;
        els.failureHints.appendChild(li);
      });
    }
    if (els.failureBackdrop) {
      els.failureBackdrop.hidden = false;
      els.failureBackdrop.setAttribute("aria-hidden", "false");
    }
    els.failureToast.hidden = false;
  }

  function reportFailure(statusEl, message, reason = "failed") {
    const friendly = humanizeFailure(message, reason);
    setStatus(statusEl, friendly.summary);
    showFailureToast(friendly.title, friendly.summary, friendly.hints);
  }

  function clearPollTimer() {
    if (pollTimer) {
      window.clearTimeout(pollTimer);
      pollTimer = null;
    }
  }

  function customAssetCreateBlocked(asset = selectedCustomAsset) {
    if (!asset) return true;
    return asset.virtual && asset.source_type !== "film";
  }

  function syncCustomCreateState(message) {
    if (!els.customCreateBtn) return;
    const blocked = galleryLoading || customAssetCreateBlocked();
    els.customCreateBtn.disabled = blocked;
    if (message !== undefined && els.customStatus) {
      setStatus(els.customStatus, message);
    }
  }

  function ensureCustomGallery({ force = false } = {}) {
    if (customGalleryReady && !force) return customTabChain;
    if (force) customGalleryReady = false;
    return switchCustomTab(customSourceType || "still").catch((error) => {
      console.error("Studio gallery init failed:", error);
      setStatus(els.customStatus, "Gallery could not load — try refreshing the page.");
      throw error;
    });
  }

  async function refreshCustomGalleryIfOpen() {
    if (els.customPanel.hidden || !studioReady) return;
    await ensureCustomGallery({ force: true });
  }

  function activeStudioMode() {
    if (!els.quickPanel.hidden) return "quick";
    if (els.guidedPanel && !els.guidedPanel.hidden) return "guided";
    return "advanced";
  }

  function syncStudioModelBarVisibility() {
    const bar = els.studioModelBar;
    const mode = activeStudioMode();
    document.documentElement.dataset.studioMode = mode;
    if (!bar) return;
    const hideBar = mode === "quick" || mode === "guided";
    bar.hidden = hideBar;
    bar.setAttribute("aria-hidden", String(hideBar));
  }

  function setMode(mode) {
    const isQuick = mode === "quick";
    const isGuided = mode === "guided";
    const isCustom = mode === "custom";
    els.modeQuick.classList.toggle("active", isQuick);
    els.modeGuided?.classList.toggle("active", isGuided);
    els.modeCustom.classList.toggle("active", isCustom);
    els.modeQuick.setAttribute("aria-selected", String(isQuick));
    els.modeGuided?.setAttribute("aria-selected", String(isGuided));
    els.modeCustom.setAttribute("aria-selected", String(isCustom));
    els.quickPanel.hidden = !isQuick;
    if (els.guidedPanel) els.guidedPanel.hidden = !isGuided;
    els.customPanel.hidden = !isCustom;
    syncStudioModelBarVisibility();
    syncModelDrivenUI();
    syncPreviewAspect();
    if (isCustom) {
      ensureCustomGallery();
      syncCustomCreateState();
      window.MalibuStudioMobile?.onLeaveGuided?.();
      window.MalibuStudioMobile?.onEnterAdvanced?.();
    } else if (isGuided) {
      window.MalibuStudioMobile?.onLeaveAdvanced?.();
      window.MalibuStudioMobile?.onEnterGuided?.();
      setGuidedStep(guidedStep || "style");
    } else {
      window.MalibuStudioMobile?.onLeaveAdvanced?.();
      window.MalibuStudioMobile?.onLeaveGuided?.();
    }
  }

  async function loadGuidedPresets() {
    if (!API) {
      guidedCatalog = { layers: [], buckets: [], presets: [], scopes: [] };
      return;
    }
    try {
      guidedCatalog = await fetchJson(`${API}/fan/guided-remix/presets`, "guided presets");
    } catch (error) {
      console.warn("Guided presets unavailable:", error);
      guidedCatalog = { layers: [], buckets: [], presets: [], scopes: [] };
    }
  }

  function guidedScopeById(scopeId) {
    return (guidedCatalog.scopes || []).find((scope) => scope.id === scopeId) || null;
  }

  function guidedBucketById(bucketId) {
    return (guidedCatalog.buckets || []).find((bucket) => bucket.id === bucketId) || null;
  }

  function presetsForBucket(bucketId) {
    return (guidedCatalog.presets || []).filter((preset) => preset.bucket_id === bucketId);
  }

  function showGuidedBucketView() {
    if (els.guidedBucketView) els.guidedBucketView.hidden = false;
    if (els.guidedPresetView) els.guidedPresetView.hidden = true;
  }

  function showGuidedPresetView(bucket) {
    if (els.guidedBucketView) els.guidedBucketView.hidden = true;
    if (els.guidedPresetView) els.guidedPresetView.hidden = false;
    if (els.guidedBucketTitle) els.guidedBucketTitle.textContent = bucket?.label || "";
    if (els.guidedBucketDesc) els.guidedBucketDesc.textContent = bucket?.description || "";
  }

  function renderGuidedBucketGrid() {
    if (!els.guidedLayerStack) return;
    els.guidedLayerStack.replaceChildren();
    const layers = guidedCatalog.layers || [];
    const buckets = guidedCatalog.buckets || [];
    if (!layers.length || !buckets.length) {
      const empty = document.createElement("p");
      empty.className = "studio-hint";
      empty.textContent = API
        ? "Guided style buckets are loading — try refreshing."
        : "Connect API to load guided remix styles.";
      els.guidedLayerStack.appendChild(empty);
      return;
    }
    layers.forEach((layer) => {
      const layerBuckets = buckets
        .filter((bucket) => bucket.layer_id === layer.id)
        .sort((a, b) => a.grid_col - b.grid_col);
      if (!layerBuckets.length) return;

      const block = document.createElement("div");
      block.className = "guided-layer-block";
      block.dataset.layerId = layer.id;

      const label = document.createElement("h3");
      label.className = "guided-layer-label";
      label.textContent = layer.label;
      block.appendChild(label);

      const grid = document.createElement("div");
      grid.className = "guided-bucket-grid";
      grid.setAttribute("role", "listbox");
      grid.setAttribute("aria-label", `${layer.label} buckets`);

      layerBuckets.forEach((bucket) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "guided-bucket-card";
        btn.dataset.bucketId = bucket.id;
        btn.setAttribute("role", "option");
        btn.setAttribute("aria-selected", String(selectedGuidedBucket?.id === bucket.id));
        if (selectedGuidedBucket?.id === bucket.id) btn.classList.add("active");

        const title = document.createElement("span");
        title.className = "guided-bucket-card-title";
        title.textContent = bucket.short_label || bucket.label;
        btn.appendChild(title);

        const count = document.createElement("span");
        count.className = "guided-bucket-card-count";
        count.textContent = `${bucket.preset_count || presetsForBucket(bucket.id).length} styles`;
        btn.appendChild(count);

        btn.addEventListener("click", () => selectGuidedBucket(bucket));
        grid.appendChild(btn);
      });

      block.appendChild(grid);
      els.guidedLayerStack.appendChild(block);
    });
  }

  function selectGuidedBucket(bucket) {
    selectedGuidedBucket = bucket;
    selectedGuidedPreset = null;
    resetGuidedPrompt();
    showGuidedPresetView(bucket);
    renderGuidedBucketGrid();
    renderGuidedPresetCards();
    updateGuidedStepChrome();
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_guided_bucket_pick", { bucket_id: bucket.id });
    }
  }

  function backToGuidedBuckets() {
    selectedGuidedBucket = null;
    selectedGuidedPreset = null;
    resetGuidedPrompt();
    showGuidedBucketView();
    renderGuidedBucketGrid();
    renderGuidedPresetCards();
    updateGuidedStepChrome();
  }

  function renderGuidedStyleStep() {
    renderGuidedBucketGrid();
    if (selectedGuidedBucket) {
      showGuidedPresetView(selectedGuidedBucket);
      renderGuidedPresetCards();
    } else {
      showGuidedBucketView();
    }
  }

  function renderGuidedPresetCards() {
    if (!els.guidedPresetGrid) return;
    els.guidedPresetGrid.replaceChildren();
    const presets = selectedGuidedBucket
      ? presetsForBucket(selectedGuidedBucket.id)
      : guidedCatalog.presets || [];
    if (!presets.length) {
      const empty = document.createElement("p");
      empty.className = "studio-hint";
      empty.textContent = selectedGuidedBucket
        ? "No styles in this bucket yet."
        : API
          ? "Pick a bucket to browse styles."
          : "Connect API to load guided remix styles.";
      els.guidedPresetGrid.appendChild(empty);
      return;
    }
    presets.forEach((preset) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "guided-card";
      btn.dataset.presetId = preset.id;
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", String(selectedGuidedPreset?.id === preset.id));
      if (selectedGuidedPreset?.id === preset.id) btn.classList.add("active");

      const label = document.createElement("span");
      label.className = "guided-card-label";
      label.textContent = preset.label;
      btn.appendChild(label);

      const desc = document.createElement("p");
      desc.className = "guided-card-desc";
      desc.textContent = preset.description || "";
      btn.appendChild(desc);

      if (preset.decoder_only) {
        const badge = document.createElement("span");
        badge.className = "guided-card-badge";
        badge.textContent = "Decoder";
        btn.appendChild(badge);
      }

      btn.addEventListener("click", () => selectGuidedPreset(preset));
      els.guidedPresetGrid.appendChild(btn);
    });
    if (els.guidedStyleNext) {
      els.guidedStyleNext.disabled = !selectedGuidedPreset;
    }
  }

  function renderGuidedScopeCards() {
    if (!els.guidedScopeGrid) return;
    els.guidedScopeGrid.replaceChildren();
    const scopes = guidedCatalog.scopes || [];
    scopes.forEach((scope) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "guided-card";
      btn.dataset.scopeId = scope.id;
      btn.setAttribute("role", "option");
      const enabled = scope.enabled !== false;
      btn.disabled = !enabled;
      btn.setAttribute("aria-disabled", String(!enabled));
      btn.setAttribute("aria-selected", String(selectedGuidedScope === scope.id));
      if (selectedGuidedScope === scope.id) btn.classList.add("active");

      const label = document.createElement("span");
      label.className = "guided-card-label";
      label.textContent = scope.label;
      btn.appendChild(label);

      const desc = document.createElement("p");
      desc.className = "guided-card-desc";
      desc.textContent = enabled
        ? scope.description || ""
        : "Coming soon — async full-film remix is on the roadmap.";
      btn.appendChild(desc);

      if (!enabled) {
        const badge = document.createElement("span");
        badge.className = "guided-card-badge";
        badge.textContent = "Coming soon";
        btn.appendChild(badge);
      }

      if (enabled) {
        btn.addEventListener("click", () => selectGuidedScope(scope.id));
      }
      els.guidedScopeGrid.appendChild(btn);
    });
    if (els.guidedScopeNext) {
      els.guidedScopeNext.disabled = !selectedGuidedScope;
    }
  }

  function updateGuidedCreateSummary() {
    if (!els.guidedCreateSummary) return;
    const preset = selectedGuidedPreset;
    const scope = guidedScopeById(selectedGuidedScope);
    if (!preset || !scope) {
      els.guidedCreateSummary.textContent = "";
      return;
    }
    els.guidedCreateSummary.innerHTML = `You chose <strong>${preset.label}</strong> · ${scope.label}.`;
  }

  function resetGuidedScene() {
    guidedScenePick = null;
    if (guidedSceneController) {
      guidedSceneController.abort();
      guidedSceneController = null;
    }
    if (els.guidedScenePreview) els.guidedScenePreview.hidden = true;
    if (els.guidedSceneLoading) els.guidedSceneLoading.hidden = true;
    if (els.guidedSceneThumb) {
      els.guidedSceneThumb.removeAttribute("src");
      els.guidedSceneThumb.alt = "";
      els.guidedSceneThumb.classList.add("guided-scene-thumb--placeholder");
    }
    if (els.guidedSceneTitle) els.guidedSceneTitle.textContent = "";
    if (els.guidedSceneTrim) els.guidedSceneTrim.textContent = "";
    if (els.guidedSceneRefresh) els.guidedSceneRefresh.disabled = false;
    syncGuidedCreateState();
  }

  function showGuidedSceneLoading(visible) {
    if (els.guidedSceneLoading) els.guidedSceneLoading.hidden = !visible;
    if (els.guidedSceneRefresh) els.guidedSceneRefresh.disabled = visible;
    syncGuidedCreateState();
  }

  function renderGuidedScenePreview() {
    const pick = guidedScenePick;
    if (!pick || guidedStep !== "create") {
      if (els.guidedScenePreview) els.guidedScenePreview.hidden = true;
      syncGuidedCreateState();
      return;
    }
    if (els.guidedScenePreview) els.guidedScenePreview.hidden = false;
    if (els.guidedSceneTitle) els.guidedSceneTitle.textContent = pick.title || pick.scene_id;
    if (els.guidedSceneTrim) {
      const dur = Math.round((Number(pick.duration_sec) || 0) * 10) / 10;
      const trim = `${dur}s clip · ${pick.start_tc} → ${pick.end_tc}`;
      els.guidedSceneTrim.textContent = pick.preview_tc ? `${trim} · preview ${pick.preview_tc}` : trim;
    }
    if (els.guidedSceneThumb) {
      if (pick.thumb_url) {
        els.guidedSceneThumb.src = pick.thumb_url;
        els.guidedSceneThumb.alt = `${pick.title || pick.scene_id} scene preview`;
        els.guidedSceneThumb.classList.remove("guided-scene-thumb--placeholder");
      } else {
        els.guidedSceneThumb.removeAttribute("src");
        els.guidedSceneThumb.alt = "";
        els.guidedSceneThumb.classList.add("guided-scene-thumb--placeholder");
      }
    }
    syncGuidedCreateState();
  }

  async function fetchGuidedScene({ excludeSceneId, sceneId } = {}) {
    if (!API || !selectedGuidedPreset) return;
    const scope = selectedGuidedScope || selectedGuidedPreset.default_scope || "short";
    if (guidedSceneController) guidedSceneController.abort();
    guidedSceneController = new AbortController();
    showGuidedSceneLoading(true);

    try {
      const body = {
        preset_id: selectedGuidedPreset.id,
        scope_id: scope,
      };
      if (sceneId) body.scene_id = sceneId;
      else if (excludeSceneId) body.exclude_scene_ids = [excludeSceneId];

      const response = await fetch(`${API}/fan/guided-remix/scene`, {
        method: "POST",
        headers: apiHeaders(),
        credentials: "include",
        signal: guidedSceneController.signal,
        body: JSON.stringify(body),
      });
      let data = {};
      try {
        data = await response.json();
      } catch {
        throw new Error(`Invalid scene response (HTTP ${response.status})`);
      }
      if (!response.ok) {
        throw new Error(data.detail || "Could not pick a scene clip");
      }
      guidedScenePick = data;
      renderGuidedScenePreview();
      if (typeof window.maliburoadTrack === "function") {
        window.maliburoadTrack("fan_guided_scene_ready", {
          preset_id: selectedGuidedPreset.id,
          guided_scope: scope,
          scene_id: data.scene_id,
          refresh: Boolean(excludeSceneId),
        });
      }
    } catch (error) {
      if (error?.name === "AbortError") return;
      setStatus(els.guidedStatus, error?.message || "Could not pick a scene clip.");
    } finally {
      showGuidedSceneLoading(false);
      guidedSceneController = null;
    }
  }

  function ensureGuidedScene() {
    if (!selectedGuidedPreset || !selectedGuidedScope || guidedStep !== "create") return;
    if (guidedScenePick) {
      renderGuidedScenePreview();
      return;
    }
    void fetchGuidedScene();
  }

  function isGuidedMobileLayout() {
    return window.MalibuStudioMobile?.isMobile?.() ?? window.matchMedia("(max-width: 640px)").matches;
  }

  function guidedTweakValue() {
    return (els.guidedUserText?.value || "").trim();
  }

  function composeGuidedPromptLocal(base, tweak) {
    const seed = (base || "").trim();
    const extra = (tweak || "").trim();
    if (!seed) return "";
    if (!extra) return seed;
    return `${seed}. ${extra}`;
  }

  function resolvedGuidedPromptForDisplay() {
    const tweak = guidedTweakValue();
    const base = guidedPromptBase || guidedPromptText;
    if (!base) return "";
    if (tweak && tweak === guidedPromptSteerApplied && guidedPromptText) {
      return guidedPromptText;
    }
    return composeGuidedPromptLocal(base, tweak);
  }

  function resolvedGuidedPromptForJob() {
    const tweak = guidedTweakValue();
    if (tweak && tweak === guidedPromptSteerApplied && guidedPromptText) {
      return guidedPromptText;
    }
    return composeGuidedPromptLocal(guidedPromptBase || guidedPromptText, tweak);
  }

  function updateGuidedTweakHint() {
    if (!els.guidedTweakHint) return;
    const tweak = guidedTweakValue();
    const display = resolvedGuidedPromptForDisplay();
    if (!guidedPromptBase && !guidedPromptText) {
      els.guidedTweakHint.textContent = "Adds to your remix prompt as you type.";
      return;
    }
    if (tweak.length > GUIDED_TWEAK_MAX) {
      els.guidedTweakHint.textContent = `Tweak exceeds ${GUIDED_TWEAK_MAX} characters.`;
      return;
    }
    if (display.length > GUIDED_PROMPT_MAX) {
      els.guidedTweakHint.textContent = `Combined prompt is ${display.length}/${GUIDED_PROMPT_MAX} — shorten your tweak.`;
      return;
    }
    if (tweak && tweak !== guidedPromptSteerApplied) {
      els.guidedTweakHint.textContent = "Updating prompt with your steer…";
      return;
    }
    if (tweak) {
      els.guidedTweakHint.textContent = "Your steer is woven into the remix prompt.";
      return;
    }
    els.guidedTweakHint.textContent = "Adds to your remix prompt as you type.";
  }

  function scheduleGuidedPromptRefresh() {
    clearTimeout(guidedPromptDebounce);
    guidedPromptDebounce = window.setTimeout(() => {
      if (!selectedGuidedPreset) return;
      void fetchGuidedPrompt({
        presetId: selectedGuidedPreset.id,
        scopeId: selectedGuidedScope,
        userText: guidedTweakValue() || undefined,
      });
    }, GUIDED_TWEAK_DEBOUNCE_MS);
  }

  function onGuidedTweakInput() {
    renderGuidedPromptPreview();
    scheduleGuidedPromptRefresh();
  }

  function resetGuidedPrompt() {
    guidedPromptText = null;
    guidedPromptBase = null;
    guidedPromptSteerApplied = "";
    guidedPromptSource = null;
    resetGuidedScene();
    clearTimeout(guidedPromptDebounce);
    guidedPromptDebounce = null;
    if (guidedPromptController) {
      guidedPromptController.abort();
      guidedPromptController = null;
    }
    if (els.guidedUserText) els.guidedUserText.value = "";
    if (els.guidedPromptPreview) els.guidedPromptPreview.hidden = true;
    if (els.guidedPromptText) els.guidedPromptText.textContent = "";
    if (els.guidedPromptLoading) els.guidedPromptLoading.hidden = true;
    updateGuidedTweakHint();
    syncGuidedCreateState();
  }

  function showGuidedPromptLoading(visible) {
    if (els.guidedPromptLoading) els.guidedPromptLoading.hidden = !visible;
    syncGuidedCreateState();
  }

  function renderGuidedPromptPreview() {
    if (!els.guidedPromptPreview || !els.guidedPromptText) return;
    const display = resolvedGuidedPromptForDisplay();
    if (!display) {
      els.guidedPromptPreview.hidden = true;
      updateGuidedTweakHint();
      syncGuidedCreateState();
      return;
    }
    els.guidedPromptText.textContent = display;
    els.guidedPromptPreview.hidden = guidedStep !== "create";
    if (els.guidedPromptHint) {
      const steer = guidedTweakValue();
      let sourceNote =
        guidedPromptSource === "xai"
          ? "Fresh each time — refined with live web and X search."
          : "Using cached style seed — live search unavailable.";
      if (steer && steer === guidedPromptSteerApplied) {
        sourceNote += " Your tweak is woven in.";
      } else if (steer) {
        sourceNote += " Preview combines base prompt + your tweak.";
      }
      els.guidedPromptHint.textContent = sourceNote;
    }
    updateGuidedTweakHint();
    syncGuidedCreateState();
  }

  async function fetchGuidedPrompt({ presetId, scopeId, userText } = {}) {
    const preset = presetId || selectedGuidedPreset?.id;
    if (!API || !preset) return;
    const scope = scopeId || selectedGuidedScope || selectedGuidedPreset?.default_scope || "short";
    const steer = (userText ?? guidedTweakValue()).trim();

    if (guidedPromptController) guidedPromptController.abort();
    guidedPromptController = new AbortController();
    guidedPromptNonce =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `nonce-${Date.now()}-${Math.random().toString(16).slice(2)}`;

    showGuidedPromptLoading(true);
    renderGuidedPromptPreview();

    try {
      const response = await fetch(`${API}/fan/guided-remix/prompt`, {
        method: "POST",
        headers: apiHeaders(),
        credentials: "include",
        signal: guidedPromptController.signal,
        body: JSON.stringify({
          preset_id: preset,
          scope_id: scope,
          nonce: guidedPromptNonce,
          user_text: steer || undefined,
        }),
      });
      let data = {};
      try {
        data = await response.json();
      } catch {
        throw new Error(`Invalid prompt response (HTTP ${response.status})`);
      }
      if (!response.ok) {
        throw new Error(data.detail || "Could not craft style prompt");
      }
      guidedPromptText = data.prompt;
      guidedPromptSource = data.source;
      if (steer) {
        guidedPromptSteerApplied = steer;
      } else {
        guidedPromptBase = data.prompt;
        guidedPromptSteerApplied = "";
      }
      renderGuidedPromptPreview();
      if (typeof window.maliburoadTrack === "function") {
        window.maliburoadTrack("fan_guided_prompt_ready", {
          preset_id: preset,
          guided_scope: scope,
          source: data.source,
        });
      }
    } catch (error) {
      if (error?.name === "AbortError") return;
      setStatus(els.guidedStatus, error?.message || "Could not craft style prompt.");
    } finally {
      showGuidedPromptLoading(false);
      guidedPromptController = null;
      syncGuidedCreateState();
      window.MalibuStudioMobile?.refreshGuidedBar?.();
    }
  }

  function guidedSteerOutOfSync() {
    return guidedTweakValue() !== guidedPromptSteerApplied;
  }

  function syncGuidedCreateState() {
    const loading = Boolean(els.guidedPromptLoading && !els.guidedPromptLoading.hidden);
    const display = resolvedGuidedPromptForDisplay();
    const tweak = guidedTweakValue();
    const withinLimits =
      tweak.length <= GUIDED_TWEAK_MAX && display.length > 0 && display.length <= GUIDED_PROMPT_MAX;
    const sceneLoading = Boolean(els.guidedSceneLoading && !els.guidedSceneLoading.hidden);
    const canCreate =
      Boolean((guidedPromptBase || guidedPromptText) && display && withinLimits) &&
      Boolean(guidedScenePick?.scene_id) &&
      !loading &&
      !sceneLoading &&
      !guidedSteerOutOfSync();
    if (els.guidedCreateBtn) els.guidedCreateBtn.disabled = !canCreate;
    const actionPrimary = document.getElementById("studio-action-primary");
    if (actionPrimary && window.MalibuStudioMobile?.isMobile?.()) {
      const onGuidedCreate =
        guidedStep === "create" && els.guidedPanel && !els.guidedPanel.hidden;
      actionPrimary.disabled = onGuidedCreate ? !canCreate : false;
    }
    if (els.guidedStyleNext) els.guidedStyleNext.disabled = !selectedGuidedPreset;
    if (els.guidedScopeNext) els.guidedScopeNext.disabled = !selectedGuidedScope;
  }

  function updateGuidedStepChrome() {
    const idx = GUIDED_STEPS.indexOf(guidedStep);
    if (els.guidedStepLabel) {
      els.guidedStepLabel.textContent = `${idx + 1}/${GUIDED_STEPS.length} · ${GUIDED_STEP_LABELS[guidedStep]}`;
    }
    if (els.guidedStepBack) {
      els.guidedStepBack.hidden = idx === 0 || !isGuidedMobileLayout();
    }
    if (els.guidedStepProgress) {
      els.guidedStepProgress.querySelectorAll(".guided-step-dot").forEach((dot) => {
        const step = dot.dataset.step;
        const stepIdx = GUIDED_STEPS.indexOf(step);
        dot.classList.toggle("active", step === guidedStep);
        dot.classList.toggle("complete", stepIdx >= 0 && stepIdx < idx);
      });
    }
    renderGuidedPromptPreview();
    syncGuidedCreateState();
  }

  function selectGuidedPreset(preset) {
    selectedGuidedPreset = preset;
    if (preset.bucket_id) {
      selectedGuidedBucket = guidedBucketById(preset.bucket_id) || selectedGuidedBucket;
      showGuidedPresetView(selectedGuidedBucket);
    }
    resetGuidedPrompt();
    if (!selectedGuidedScope && preset.default_scope) {
      const scope = guidedScopeById(preset.default_scope);
      if (scope?.enabled !== false) selectedGuidedScope = preset.default_scope;
    }
    renderGuidedPresetCards();
    renderGuidedScopeCards();
    updateGuidedCreateSummary();
    updateGuidedStepChrome();
    void fetchGuidedPrompt({ presetId: preset.id, scopeId: selectedGuidedScope });
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_guided_preset_pick", { preset_id: preset.id });
    }
  }

  function selectGuidedScope(scopeId) {
    const scope = guidedScopeById(scopeId);
    if (!scope || scope.enabled === false) return;
    selectedGuidedScope = scopeId;
    renderGuidedScopeCards();
    updateGuidedCreateSummary();
    updateGuidedStepChrome();
    if (selectedGuidedPreset) {
      void fetchGuidedPrompt({
        presetId: selectedGuidedPreset.id,
        scopeId: scopeId,
        userText: guidedTweakValue() || undefined,
      });
    }
    if (guidedStep === "create") {
      resetGuidedScene();
      void fetchGuidedScene();
    }
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_guided_scope_pick", { guided_scope: scopeId });
    }
    window.MalibuStudioMobile?.refreshGuidedBar?.();
  }

  function applyGuidedStepVisibility() {
    if (!els.guidedPanel) return;
    GUIDED_STEPS.forEach((step) => {
      const section = els.guidedPanel.querySelector(`[data-guided-step="${step}"]`);
      if (!section) return;
      section.hidden = step !== guidedStep;
    });
    els.guidedPanel.dataset.guidedStep = guidedStep;
    updateGuidedCreateSummary();
    updateGuidedStepChrome();
  }

  function setGuidedStep(step) {
    if (!GUIDED_STEPS.includes(step)) return;
    guidedStep = step;
    applyGuidedStepVisibility();
    if (step === "style") renderGuidedStyleStep();
    if (step === "create") ensureGuidedScene();
    window.MalibuStudioMobile?.onGuidedStepChange?.();
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_guided_step", { step });
    }
  }

  function enterGuidedWithPreset(presetId, scopeId) {
    const preset = (guidedCatalog.presets || []).find((item) => item.id === presetId);
    if (!preset) return;
    setMode("guided");
    if (preset.bucket_id) {
      selectedGuidedBucket = guidedBucketById(preset.bucket_id);
      if (selectedGuidedBucket) showGuidedPresetView(selectedGuidedBucket);
    }
    selectGuidedPreset(preset);
    if (scopeId) selectGuidedScope(scopeId);
    if (scopeId || preset.default_scope) {
      setGuidedStep("create");
    } else {
      setGuidedStep("scope");
    }
  }

  function guidedLandingParams() {
    const params = new URLSearchParams(window.location.search);
    const hash = window.location.hash.replace(/^#/, "");
    if (hash.includes("=")) {
      for (const [key, value] of new URLSearchParams(hash)) {
        if (!params.has(key)) params.set(key, value);
      }
    }
    return params;
  }

  function applyGuidedUrlParams() {
    const params = guidedLandingParams();
    const mode = params.get("mode");
    const tab = params.get("tab");
    const preset = params.get("preset") || params.get("guided_preset");
    const fromDecoder = params.get("decoder") === "unlocked";
    if (preset) {
      enterGuidedWithPreset(preset, params.get("scope") || params.get("guided_scope"));
      return;
    }
    if (mode === "guided" || tab === "guided" || fromDecoder) {
      setMode("guided");
    }
  }

  function onGuidedCreate() {
    if (!selectedGuidedPreset) {
      setStatus(els.guidedStatus, "Pick a remix style first.");
      setGuidedStep("style");
      return;
    }
    if (!selectedGuidedScope) {
      setStatus(els.guidedStatus, "Pick a scope first.");
      setGuidedStep("scope");
      return;
    }
    const scope = guidedScopeById(selectedGuidedScope);
    if (!scope || scope.enabled === false) {
      setStatus(els.guidedStatus, "That scope is not available yet.");
      return;
    }

    if (guidedSteerOutOfSync()) {
      setStatus(els.guidedStatus, "Still weaving your tweak into the prompt — wait a moment.");
      return;
    }

    const finalPrompt = resolvedGuidedPromptForJob();
    if (!finalPrompt) {
      setStatus(els.guidedStatus, "Still crafting your style prompt — wait a moment.");
      return;
    }
    const tweak = guidedTweakValue();
    if (tweak.length > GUIDED_TWEAK_MAX) {
      setStatus(els.guidedStatus, `Optional tweak exceeds ${GUIDED_TWEAK_MAX} characters.`);
      return;
    }
    if (!finalPrompt || finalPrompt.length > GUIDED_PROMPT_MAX) {
      setStatus(els.guidedStatus, "Prompt plus tweak exceeds Grok limit — shorten your tweak.");
      return;
    }
    if (!guidedScenePick?.scene_id) {
      setStatus(els.guidedStatus, "Still picking a scene clip — wait a moment.");
      return;
    }

    startJob(
      {
        workflow: "guided",
        guided_preset_id: selectedGuidedPreset.id,
        guided_scope: selectedGuidedScope,
        scene_id: guidedScenePick.scene_id,
        guided_prompt: finalPrompt,
        aspect: els.guidedAspect?.value || "2.39:1",
        gen_resolution: els.guidedResolution?.value || "720p",
      },
      els.guidedStatus,
      els.guidedCreateBtn
    );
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
    resetPreviewClip();
  }

  function previewClipKey(assetId, startTc, endTc) {
    return `${assetId}|${startTc}|${endTc}`;
  }

  function setPreviewClipStatus(message, { visible = true } = {}) {
    if (!els.timelinePreviewStatus) return;
    if (!visible || !message) {
      els.timelinePreviewStatus.hidden = true;
      els.timelinePreviewStatus.textContent = "";
      return;
    }
    els.timelinePreviewStatus.hidden = false;
    els.timelinePreviewStatus.textContent = message;
  }

  function setPreviewClipWrapState(state) {
    if (!els.timelinePreviewWrap) return;
    els.timelinePreviewWrap.classList.remove(
      "timeline-preview-wrap--loading",
      "timeline-preview-wrap--error"
    );
    if (state) els.timelinePreviewWrap.classList.add(`timeline-preview-wrap--${state}`);
  }

  function resetPreviewClip() {
    previewClipGen += 1;
    if (previewClipTimer) window.clearTimeout(previewClipTimer);
    previewClipTimer = null;
    previewClipDragging = false;
    previewClipLastKey = "";
    if (els.timelinePreviewWrap) els.timelinePreviewWrap.hidden = true;
    if (els.timelinePreview) {
      els.timelinePreview.pause?.();
      els.timelinePreview.removeAttribute("src");
      els.timelinePreview.load?.();
    }
    setPreviewClipWrapState(null);
    setPreviewClipStatus("", { visible: false });
  }

  function showPreviewClipShell() {
    if (!els.timelinePreviewWrap || !timelineData || customSourceType !== "scene") return;
    els.timelinePreviewWrap.hidden = false;
  }

  function bindTimelinePreview() {
    if (!els.timelinePreview) return;
    els.timelinePreview.addEventListener("loadeddata", () => {
      if (!els.timelinePreview?.src && !els.timelinePreview?.currentSrc) return;
      setPreviewClipWrapState(null);
      setPreviewClipStatus("", { visible: false });
      document.dispatchEvent(new CustomEvent("maliburoad:trim-preview-ready"));
    });
    els.timelinePreview.addEventListener("error", () => {
      setPreviewClipWrapState("error");
      setPreviewClipStatus("Preview could not play — adjust trim or try again.");
    });
  }

  function applyPreviewClip(data) {
    if (!els.timelinePreview) return;
    const url = data?.url;
    if (!url) {
      setPreviewClipWrapState("error");
      setPreviewClipStatus("Preview unavailable — try again.");
      return;
    }
    setPreviewClipWrapState("loading");
    setPreviewClipStatus("Loading trim preview…");
    const video = els.timelinePreview;
    const prevSrc = video.getAttribute("src") || "";
    const retrySameUrl = els.timelinePreviewWrap?.classList.contains(
      "timeline-preview-wrap--error"
    );
    if (prevSrc !== url || retrySameUrl) {
      video.src = url;
      video.load();
      document.dispatchEvent(new CustomEvent("maliburoad:trim-preview-src"));
    }
    const playPromise = video.play?.();
    if (playPromise?.catch) playPromise.catch(() => {});
  }

  async function refreshPreviewClip() {
    if (
      !timelineData ||
      !selectedCustomAsset ||
      customSourceType !== "scene" ||
      !API ||
      !els.timelinePreview
    ) {
      resetPreviewClip();
      return;
    }

    const assetId = selectedCustomAsset.id;
    const startTc = formatTc(sliceInSec);
    const endTc = formatTc(sliceOutSec);
    const key = previewClipKey(assetId, startTc, endTc);
    const hasSrc =
      els.timelinePreview.getAttribute("src") || els.timelinePreview.currentSrc;
    if (key === previewClipLastKey && hasSrc) return;

    const gen = ++previewClipGen;
    showPreviewClipShell();
    setPreviewClipWrapState("loading");
    setPreviewClipStatus("Loading trim preview…");

    try {
      const params = new URLSearchParams({ start_tc: startTc, end_tc: endTc });
      const response = await fetch(
        `${API}/fan/assets/${encodeURIComponent(assetId)}/preview-clip?${params}`,
        fetchOpts()
      );
      let data = {};
      try {
        data = await response.json();
      } catch {
        data = {};
      }
      if (gen !== previewClipGen || selectedCustomAsset?.id !== assetId) return;
      if (!response.ok) {
        const detail = data.detail || `Preview unavailable (${response.status})`;
        setPreviewClipWrapState("error");
        setPreviewClipStatus(detail);
        return;
      }
      previewClipLastKey = key;
      applyPreviewClip(data);
    } catch {
      if (gen !== previewClipGen) return;
      setPreviewClipWrapState("error");
      setPreviewClipStatus("Preview unavailable — try again.");
    }
  }

  function schedulePreviewClipRefresh() {
    if (!timelineData || customSourceType !== "scene" || previewClipDragging) return;
    showPreviewClipShell();
    const pendingKey = previewClipKey(
      selectedCustomAsset?.id || "",
      formatTc(sliceInSec),
      formatTc(sliceOutSec)
    );
    if (pendingKey !== previewClipLastKey || !els.timelinePreview?.src) {
      setPreviewClipWrapState("loading");
      setPreviewClipStatus("Loading trim preview…");
    }
    if (previewClipTimer) window.clearTimeout(previewClipTimer);
    previewClipTimer = window.setTimeout(() => {
      previewClipTimer = null;
      void refreshPreviewClip();
    }, PREVIEW_CLIP_DEBOUNCE_MS);
  }

  function updateTimelineMeta() {
    if (!els.timelineMeta) return;
    const dur = Math.max(0, sliceOutSec - sliceInSec);
    els.timelineMeta.textContent = `${Math.round(dur * 10) / 10}s · ${formatTc(sliceInSec)} → ${formatTc(sliceOutSec)}`;
    scheduleGrokPlanRefresh();
  }

  function updateTimelineHandleAria() {
    if (!timelineData) return;
    const boundsStart = parseTc(timelineData.bounds.start_tc);
    const boundsEnd = parseTc(timelineData.bounds.end_tc);
    const minSec = Math.floor(boundsStart);
    const maxSec = Math.floor(boundsEnd);
    if (els.timelineHandleIn) {
      els.timelineHandleIn.setAttribute("aria-valuemin", String(minSec));
      els.timelineHandleIn.setAttribute("aria-valuemax", String(maxSec));
      els.timelineHandleIn.setAttribute("aria-valuenow", String(Math.floor(sliceInSec)));
    }
    if (els.timelineHandleOut) {
      els.timelineHandleOut.setAttribute("aria-valuemin", String(minSec));
      els.timelineHandleOut.setAttribute("aria-valuemax", String(maxSec));
      els.timelineHandleOut.setAttribute("aria-valuenow", String(Math.floor(sliceOutSec)));
    }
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
    updateTimelineHandleAria();
  }

  function timelineMaxSliceSec() {
    if (!timelineData || customSourceType !== "scene") return MAX_SLICE_SEC;
    const outputMode = els.customOutputMode?.value || "static";
    if (outputMode === "animated" && selectedModel() === "grok_imagine") {
      const grokMax = timelineData.grok_short_video_max_sec ?? GROK_SHORT_VIDEO_MAX_SEC;
      return Math.min(MAX_SLICE_SEC, grokMax);
    }
    return MAX_SLICE_SEC;
  }

  function reclampTimelineSliceForOutputMode() {
    if (!timelineData) return;
    const next = clampSlice(sliceInSec, sliceOutSec);
    sliceInSec = next.inSec;
    sliceOutSec = next.outSec;
    renderTimelineRange();
    schedulePreviewClipRefresh();
  }

  function clampSlice(inSec, outSec) {
    if (!timelineData) return { inSec, outSec };
    const maxSliceSec = timelineMaxSliceSec();
    const boundsStart = parseTc(timelineData.bounds.start_tc);
    const boundsEnd = parseTc(timelineData.bounds.end_tc);
    let start = Math.max(boundsStart, Math.min(inSec, boundsEnd - MIN_SLICE_SEC));
    let end = Math.min(boundsEnd, Math.max(outSec, boundsStart + MIN_SLICE_SEC));
    if (end - start > maxSliceSec) {
      if (timelineDrag === "in") end = start + maxSliceSec;
      else start = end - maxSliceSec;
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

  function nudgeSlice(handle, deltaSec) {
    if (!timelineData) return;
    timelineDrag = handle;
    if (handle === "in") {
      const next = clampSlice(sliceInSec + deltaSec, sliceOutSec);
      sliceInSec = next.inSec;
      sliceOutSec = next.outSec;
    } else {
      const next = clampSlice(sliceInSec, sliceOutSec + deltaSec);
      sliceInSec = next.inSec;
      sliceOutSec = next.outSec;
    }
    timelineDrag = null;
    renderTimelineRange();
    schedulePreviewClipRefresh();
  }

  function bindTimelineNudge() {
    const pairs = [
      [els.timelineNudgeInMinus, "in", -1],
      [els.timelineNudgeInPlus, "in", 1],
      [els.timelineNudgeOutMinus, "out", -1],
      [els.timelineNudgeOutPlus, "out", 1],
    ];
    for (const [btn, handle, delta] of pairs) {
      btn?.addEventListener("click", () => nudgeSlice(handle, delta));
    }
  }

  function bindTimelineDrag() {
    if (!els.timelineHandleIn || !els.timelineHandleOut) return;

    const onPointerDown = (handle) => (event) => {
      if (!timelineData) return;
      timelineDrag = handle;
      previewClipDragging = true;
      if (previewClipTimer) window.clearTimeout(previewClipTimer);
      previewClipTimer = null;
      showPreviewClipShell();
      setPreviewClipWrapState("loading");
      setPreviewClipStatus("Adjusting trim…");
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
      if (!timelineDrag) return;
      timelineDrag = null;
      previewClipDragging = false;
      schedulePreviewClipRefresh();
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
    const gen = ++timelineLoadGen;
    try {
      const data = await apiGet(`/fan/assets/${assetId}/timeline`);
      if (gen !== timelineLoadGen || selectedCustomAsset?.id !== assetId) return;
      timelineData = data;
      sliceInSec = parseTc(data.default.start_tc);
      sliceOutSec = parseTc(data.default.end_tc);
      els.timelinePanel.hidden = false;
      renderTimelineRange();
      schedulePreviewClipRefresh();
    } catch {
      if (gen !== timelineLoadGen || selectedCustomAsset?.id !== assetId) return;
      hideTimeline();
    }
  }

  async function prefetchThumbUrls(assetIds) {
    const missing = assetIds.filter((id) => id && !thumbCache.has(id));
    if (!missing.length || !API) return;
    for (let offset = 0; offset < missing.length; offset += THUMB_BATCH_SIZE) {
      const chunk = missing.slice(offset, offset + THUMB_BATCH_SIZE);
      try {
        const data = await apiGet(`/fan/assets/thumbs?ids=${chunk.join(",")}`);
        for (const thumb of data.thumbs || []) {
          if (thumb.url) thumbCache.set(thumb.asset_id, thumb.url);
        }
      } catch {
        await Promise.all(
          chunk.map(async (id) => {
            if (!thumbCache.has(id)) await thumbUrl(id);
          })
        );
      }
    }
  }

  async function thumbUrlsForAssets(assets) {
    const ids = assets.filter((asset) => !asset.virtual).map((asset) => asset.id);
    await prefetchThumbUrls(ids);
    return assets.map((asset) => (asset.virtual ? null : thumbCache.get(asset.id) || null));
  }

  async function thumbUrl(assetId) {
    if (thumbCache.has(assetId)) return thumbCache.get(assetId);
    if (!API) return null;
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
    if (type === "scene") {
      await ensureSceneCatalog();
    }
    const local = collectionForType(type);
    if (catalog?.assets && (local.length || type !== "scene")) {
      customAssets = local;
    } else if (API) {
      try {
        const data = await apiGet(`/fan/assets?type=${type}`);
        customAssets = data.assets?.length ? data.assets : local;
      } catch (err) {
        console.warn(`Studio assets fallback for ${type}:`, err);
        customAssets = local;
      }
    } else {
      customAssets = local;
    }
    if (type === "scene") {
      const full = filmFullCard();
      if (full) customAssets = [full, ...customAssets];
    }
  }

  function galleryPageCount() {
    return Math.max(1, Math.ceil(customAssets.length / GALLERY_PAGE_SIZE));
  }

  function initMovieBrowse() {
    if (!window.MalibuStudioBrowse || els._movieBrowseReady) return;
    window.MalibuStudioBrowse.init({
      apiBase: API,
      fetchOpts,
      decoderUnlocked,
      thumbUrl,
      thumbUrlsForAssets,
      prefetchThumbUrls,
      getThumbFromCache: (id) => thumbCache.get(id) || null,
      assetLabel,
      onSelectAsset: selectCustomAsset,
      getSelectedAssetId: () => selectedCustomAsset?.id || null,
      els: {
        root: els.movieBrowse,
        matrix: els.movieBrowseMatrix,
        mobile: els.movieBrowseMobile,
        label: els.movieBrowseLabel,
        count: els.movieBrowseCount,
        search: els.movieBrowseSearch,
        filterChips: els.movieBrowseChips,
        actTabs: els.movieBrowseActTabs,
        segChips: els.movieBrowseSegChips,
        assetGallery: els.assetGallery,
        galleryNav: els.galleryNav,
      },
    });
    els._movieBrowseReady = true;
  }

  function applyGalleryThumb(img, url) {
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

  function hydrateGalleryThumbs(pageItems, thumbUrls, gen) {
    if (gen !== galleryRenderGen) return;
    pageItems.forEach((asset, index) => {
      if (asset.virtual) return;
      const card = els.assetGallery.querySelector(`[data-asset-id="${asset.id}"] img`);
      applyGalleryThumb(card, thumbUrls[index]);
    });
    galleryLoading = false;
    syncCustomCreateState("");
  }

  async function renderGallery() {
    const gen = ++galleryRenderGen;
    if (customSourceType === "scene" && window.MalibuStudioBrowse) {
      galleryLoading = true;
      syncCustomCreateState("Loading gallery…");
      initMovieBrowse();
      window.MalibuStudioBrowse.show(true);
      try {
        await window.MalibuStudioBrowse.refresh(customAssets);
      } finally {
        if (gen === galleryRenderGen) {
          galleryLoading = false;
          syncCustomCreateState("");
        }
      }
      return;
    }
    if (els._movieBrowseReady && window.MalibuStudioBrowse) {
      window.MalibuStudioBrowse.show(false);
    }

    const totalPages = galleryPageCount();
    if (galleryPage >= totalPages) galleryPage = totalPages - 1;
    if (galleryPage < 0) galleryPage = 0;

    const start = galleryPage * GALLERY_PAGE_SIZE;
    const pageItems = customAssets.slice(start, start + GALLERY_PAGE_SIZE);
    galleryLoading = true;
    syncCustomCreateState("Loading gallery…");

    if (!pageItems.length) {
      if (gen !== galleryRenderGen) return;
      els.assetGallery.innerHTML = '<p class="gallery-empty">No assets in this category yet.</p>';
      els.galleryNav.hidden = true;
      selectedCustomAsset = null;
      galleryLoading = false;
      syncCustomCreateState("No assets in this category yet.");
      return;
    }

    const isMobile = window.matchMedia("(max-width: 640px)").matches;
    els.assetGallery.classList.toggle("carousel", isMobile);

    els.assetGallery.innerHTML = "";
    pageItems.forEach((asset) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "asset-card";
      btn.dataset.assetId = asset.id;
      btn.setAttribute("aria-label", assetLabel(asset));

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
    });

    if (gen !== galleryRenderGen) {
      galleryLoading = false;
      return;
    }

    const keepSelection = pageItems.find((a) => a.id === selectedCustomAsset?.id);
    if (keepSelection) {
      const card = els.assetGallery.querySelector(`[data-asset-id="${keepSelection.id}"]`);
      if (card) selectCustomAsset(keepSelection, card);
    } else if (pageItems[0]) {
      const firstCard = els.assetGallery.querySelector(".asset-card");
      selectCustomAsset(pageItems[0], firstCard);
    } else {
      syncCustomCreateState("");
    }

    try {
      const thumbUrls = await thumbUrlsForAssets(pageItems);
      if (gen !== galleryRenderGen) return;
      hydrateGalleryThumbs(pageItems, thumbUrls, gen);
    } catch {
      if (gen !== galleryRenderGen) return;
      galleryLoading = false;
      syncCustomCreateState("");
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
      syncModelDrivenUI();
      syncCustomCreateState(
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
      syncCustomCreateState("This asset is not available for creation yet.");
      return;
    }
    syncCustomCreateState("");

    const compatible = templatesForAsset(asset);
    fillSelect(els.customTemplate, compatible, (t) => t.id, (t) => t.name);
    if (compatible[0]) {
      els.customTemplate.value = compatible[0].id;
      syncCustomTemplateFields();
    }
    syncModelDrivenUI();
    if (customSourceType === "scene") {
      loadTimeline(asset.id);
    } else {
      hideTimeline();
    }
    window.MalibuStudioMobile?.onPickRefresh?.();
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
      els.customAspect.value || (template.aspects || ["1:1"])[0],
      selectedCustomAsset?.source_type === "film" ? "film" : customSourceType,
      selectedModel()
    );
    syncCustomTextField();
  }

  function previewIsVideo(url, job) {
    if (/\.(png|jpe?g|webp|gif)(\?|$)/i.test(url)) return false;
    return job.output_type === "video" || /\.(mp4|webm|mov)(\?|$)/i.test(url);
  }

  function isSafePreviewUrl(url) {
    try {
      const parsed = new URL(url);
      if (parsed.protocol !== "https:") return false;
      const host = parsed.hostname.toLowerCase();
      return (
        host.endsWith(".amazonaws.com") ||
        host === "montgomerymarkland.com" ||
        host.endsWith(".montgomerymarkland.com")
      );
    } catch {
      return false;
    }
  }

  function renderPreviewMedia(url, job) {
    if (!els.preview) return;
    els.preview.replaceChildren();
    if (!isSafePreviewUrl(url)) {
      const note = document.createElement("p");
      note.className = "gallery-empty";
      note.textContent = "Preview URL blocked — refresh or try again.";
      els.preview.appendChild(note);
      return;
    }
    const isVideo = previewIsVideo(url, job);
    if (isVideo) {
      const video = document.createElement("video");
      video.src = url;
      video.controls = true;
      video.playsInline = true;
      els.preview.appendChild(video);
      return;
    }
    const img = document.createElement("img");
    img.src = url;
    img.alt = "Fan creation preview";
    els.preview.appendChild(img);
  }

  function clearPreview() {
    if (!els.preview) return;
    els.preview.replaceChildren();
    const placeholder = document.createElement("div");
    placeholder.className = "preview-placeholder";
    placeholder.textContent = "Your creation appears here";
    els.preview.appendChild(placeholder);
  }

  function showPreview(url, job) {
    hideFailureToast();

    const template = getTemplate(job.template_id);
    const shareUrl = normalizeShareUrl(job);
    const aspectId = job.aspect || activeAspectId();

    if (
      window.MalibuShareSheet?.openResultSheet?.({
        shareUrl: shareUrl || "",
        previewUrl: url,
        templateName: template?.name,
        templateId: job.template_id,
        jobId: job.fan_job_id,
        outputType: job.output_type,
        aspect: aspectId,
      })
    ) {
      if (typeof window.maliburoadTrack === "function") {
        window.maliburoadTrack("fan_job_complete", {
          template_id: job.template_id,
          segment: job.style_id,
          workflow: job.workflow || "quick",
          scene_id: job.scene_id,
          output_mode: job.output_mode,
          guided_preset_id: job.guided_preset_id,
        });
      }
      if (API) {
        fetch(`${API}/fan/events`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({
            event_type: "fan_job_complete",
            fan_job_id: job.fan_job_id,
            template_id: job.template_id,
            workflow: job.workflow,
            scene_id: job.scene_id,
            output_mode: job.output_mode,
            guided_preset_id: job.guided_preset_id,
            ...utmParams(),
          }),
          keepalive: true,
        }).catch(() => {});
      }
      return;
    }

    if (job.aspect && els.preview) {
      const css = PREVIEW_ASPECT_CSS[aspectId] || "1";
      els.preview.style.setProperty("--preview-aspect", css);
      els.preview.dataset.aspect = aspectId;
      if (els.previewAspectLabel) {
        const label = ASPECT_LABELS[aspectId] || aspectId;
        els.previewAspectLabel.textContent = `Aspect preview · ${label}`;
      }
    } else {
      syncPreviewAspect();
    }
    renderPreviewMedia(url, job);
    els.shareSheet.classList.add("visible");

    if (window.MalibuShareSheet && url) {
      window.MalibuShareSheet.renderShareButtons(els.shareGrid, {
        shareUrl: shareUrl || "",
        previewUrl: url,
        templateName: template?.name,
        templateId: job.template_id,
        jobId: job.fan_job_id,
        outputType: job.output_type,
        workflow: job.workflow || "quick",
        sceneId: job.scene_id,
        guidedPresetId: job.guided_preset_id,
        outputMode: job.output_mode,
      });
    }
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_job_complete", {
        template_id: job.template_id,
        segment: job.style_id,
        workflow: job.workflow || "quick",
        scene_id: job.scene_id,
        output_mode: job.output_mode,
        guided_preset_id: job.guided_preset_id,
      });
    }
    if (API) {
      fetch(`${API}/fan/events`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          event_type: "fan_job_complete",
          fan_job_id: job.fan_job_id,
          template_id: job.template_id,
          workflow: job.workflow,
          scene_id: job.scene_id,
          output_mode: job.output_mode,
          guided_preset_id: job.guided_preset_id,
          ...utmParams(),
        }),
        keepalive: true,
      }).catch(() => {});
    }
  }

  function friendlyFetchError(error, responseDetail) {
    const msg = error?.message || "";
    if (msg === "Failed to fetch" || responseDetail === "Failed to fetch") {
      if (activeJobMeta?.output_mode === "short_video") {
        return "Lost contact with the API while your clip was preparing (mezzanine extract can take up to a minute). The job may still be running — wait 30s and click Create again or refresh. Rate limit is 50 jobs per hour.";
      }
      return "Lost contact with the API. Your job may still be running — wait a moment and try again, or refresh the page.";
    }
    if (responseDetail && responseDetail !== "Failed to fetch") return responseDetail;
    return msg || "Request failed.";
  }

  function pollStatusMessage(job) {
    if (job.grok_progress?.current_label) {
      const label = job.grok_progress.current_label;
      const step = job.grok_progress.current_step;
      const total = job.grok_progress.step_count;
      if (step != null && total) return `${label} (step ${step}/${total})…`;
      return `${label}…`;
    }
    if (job.message) return job.message;
    const outputMode = job.output_mode || activeJobMeta?.output_mode;
    if (outputMode === "short_video") {
      if (job.status === "queued") return "Queued — extracting scene clip from mezzanine…";
      if (job.status === "running") return "Extracting scene clip from mezzanine…";
    }
    if (job.status === "queued") {
      return "Queued — preparing your creation on the server…";
    }
    if (job.status === "running") {
      return "Preparing your creation on the server…";
    }
    if (job.status === "queued_external") {
      const adapterNote = job.gen_adapter ? ` (${job.gen_adapter})` : "";
      const timeoutNote = job.external_timeout_sec
        ? ` · up to ${Math.round(job.external_timeout_sec / 60)} min`
        : "";
      return `Queued on gen adapter${adapterNote}${timeoutNote}…`;
    }
    return "Generating your creation…";
  }

  async function pollJob(jobId, statusEl, createBtn, attempt = 0) {
    if (!API) {
      setStatus(statusEl, "API not configured — run with deploy or dev:api.");
      createBtn.disabled = false;
      return;
    }
    if (activePollJobId !== jobId) return;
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
        if (job.external_deadline_at && Date.now() >= Date.parse(job.external_deadline_at)) {
          reportFailure(
            statusEl,
            job.message ||
              "Generation timed out — the request was too complex or the adapter took too long.",
            "timeout"
          );
          activePollJobId = null;
          activeGrokPolling = false;
          scheduleGrokPlanRefresh();
          createBtn.disabled = false;
          return;
        }
        if (job.grok_progress?.applicable) {
          activeGrokPolling = true;
          renderGrokProgress(job.grok_progress, { active: true });
        }
        setStatus(statusEl, pollStatusMessage(job));
        clearPollTimer();
        pollTimer = window.setTimeout(() => pollJob(jobId, statusEl, createBtn, 0), 2000);
        return;
      }
      if (job.status === "failed") {
        const reason = (job.message || "").toLowerCase().includes("timed out") ? "timeout" : "failed";
        reportFailure(statusEl, job.message || "Generation failed.", reason);
        activePollJobId = null;
        activeGrokPolling = false;
        scheduleGrokPlanRefresh();
        createBtn.disabled = false;
        return;
      }
      activePollJobId = null;
      activeGrokPolling = false;
      if (job.grok_progress?.applicable) {
        renderGrokProgress(job.grok_progress, { active: true });
      } else {
        scheduleGrokPlanRefresh();
      }
      setStatus(statusEl, job.message || "Ready to share.");
      createBtn.disabled = false;
      if (job.preview_url) showPreview(job.preview_url, job);
    } catch (error) {
      if (activePollJobId !== jobId) return;
      if (attempt < POLL_NETWORK_RETRIES) {
        setStatus(
          statusEl,
          `Server still preparing… reconnecting (${attempt + 1}/${POLL_NETWORK_RETRIES})`
        );
        clearPollTimer();
        pollTimer = window.setTimeout(
          () => pollJob(jobId, statusEl, createBtn, attempt + 1),
          3000
        );
        return;
      }
      reportFailure(statusEl, friendlyFetchError(error), "network");
      activePollJobId = null;
      activeGrokPolling = false;
      scheduleGrokPlanRefresh();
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

    if (isRateLimitExhausted()) {
      const reset = formatResetsIn(rateLimitState?.resets_at);
      setStatus(
        statusEl,
        reset ? `Hourly limit reached — more ${reset}` : "Hourly limit reached — try again later."
      );
      return;
    }

    clearPollTimer();
    activePollJobId = null;
    createBtn.disabled = true;
    setStatus(statusEl, "Starting fan job…");
    hideFailureToast();
    els.shareSheet.classList.remove("visible");
    clearPreview();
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
        if (response.status === 429) void refreshRateLimit();
        throw new Error(detail);
      }
      void refreshRateLimit();
      remixHistoryLoaded = false;
      if (data.grok_progress?.applicable) {
        activeGrokPolling = true;
        renderGrokProgress(data.grok_progress, { active: true });
      }
      if (
        data.status === "queued_external" ||
        data.status === "queued" ||
        data.status === "running"
      ) {
        activePollJobId = data.fan_job_id;
        setStatus(statusEl, pollStatusMessage(data));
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
        reportFailure(statusEl, data.message || "Generation failed.");
        createBtn.disabled = false;
        return;
      }
      activePollJobId = data.fan_job_id;
      setStatus(statusEl, pollStatusMessage(data));
      pollJob(data.fan_job_id, statusEl, createBtn);
    } catch (error) {
      const message = friendlyFetchError(error, error.message);
      const reason = /rate limit/i.test(message) ? "rate_limit" : "network";
      if (reason === "rate_limit") void refreshRateLimit();
      reportFailure(statusEl, message, reason);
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
    const outputMode = els.outputMode.value;
    if (
      template?.userText?.required &&
      !isExternalGenOutput(outputMode) &&
      !els.quickUserText.value.trim()
    ) {
      setStatus(els.quickStatus, "Add your text for this style pack.");
      return;
    }

    startJob(
      {
        workflow: "quick",
        source_type: lane,
        asset_id: assetId,
        template_id: resolved.template_id,
        style_id: resolved.style_id,
        aspect: els.quickAspect.value || resolved.aspect,
        output_mode: outputMode,
        audio_mode: audioModeFromCheckbox(els.retainAudio.checked),
        ...buildGenJobFields(outputMode, els.quickResolution, els.quickUserText, quickModel()),
      },
      els.quickStatus,
      els.quickCreateBtn
    );
  }

  function onCustomSubmit(event) {
    event.preventDefault();
    if (galleryLoading) {
      setStatus(els.customStatus, "Gallery is still loading — wait a moment.");
      return;
    }
    if (!selectedCustomAsset) {
      setStatus(els.customStatus, "Select an asset from the gallery.");
      return;
    }
    if (customAssetCreateBlocked(selectedCustomAsset)) {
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
    const outputMode = els.customOutputMode.value;
    if (
      template?.userText?.required &&
      !isExternalGenOutput(outputMode) &&
      !els.customUserText.value.trim()
    ) {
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
        output_mode: outputMode,
        audio_mode: audioModeFromCheckbox(els.customRetainAudio.checked),
        ...buildGenJobFields(outputMode, els.customResolution, els.customUserText, selectedModel(), {
          targetEl: els.customGrokTarget,
          extendEl: els.customGrokExtend,
          lane: sourceType,
        }),
        ...currentSlicePayload(),
      },
      els.customStatus,
      els.customCreateBtn
    );
  }

  function switchCustomTab(type) {
    customSourceType = type;
    const run = async () => {
      galleryPage = 0;
      if (type !== "scene") {
        hideTimeline();
        if (els._movieBrowseReady && window.MalibuStudioBrowse) {
          window.MalibuStudioBrowse.show(false);
        }
      }
      els.sourceTabs.forEach((tab) => {
        const active = tab.dataset.type === type;
        tab.classList.toggle("active", active);
        tab.setAttribute("aria-selected", String(active));
      });
      try {
        await loadCustomAssets(type);
        await renderGallery();
        customGalleryReady = true;
        syncModelDrivenUI({ applySceneDefaults: type === "scene" });
      } catch (err) {
        console.warn(`Studio tab ${type} failed:`, err);
        selectedCustomAsset = null;
        galleryLoading = false;
        customAssets = [];
        els.assetGallery.innerHTML = '<p class="gallery-empty">Could not load assets.</p>';
        els.galleryNav.hidden = true;
        syncCustomCreateState("Could not load assets — try refreshing.");
      }
      window.MalibuStudioMobile?.onSourceTypeChange?.();
      window.MalibuStudioMobile?.onPickRefresh?.();
    };
    customTabChain = customTabChain.then(run, run);
    return customTabChain;
  }

  function bindEvents() {
    els.modeQuick.addEventListener("click", () => {
      if (!studioReady) return;
      setMode("quick");
    });
    els.modeGuided?.addEventListener("click", () => {
      if (!studioReady) return;
      setMode("guided");
    });
    els.modeCustom.addEventListener("click", () => {
      if (!studioReady) return;
      setMode("custom");
    });

    els.guidedBucketBack?.addEventListener("click", backToGuidedBuckets);
    els.guidedStyleNext?.addEventListener("click", () => {
      if (!selectedGuidedPreset) {
        setStatus(els.guidedStatus, "Pick a bucket, then a style preset.");
        return;
      }
      setGuidedStep("scope");
    });
    els.guidedStepBack?.addEventListener("click", () => {
      const idx = GUIDED_STEPS.indexOf(guidedStep);
      if (idx > 0) setGuidedStep(GUIDED_STEPS[idx - 1]);
    });
    els.guidedScopeBack?.addEventListener("click", () => {
      setGuidedStep("style");
      renderGuidedStyleStep();
    });
    els.guidedScopeNext?.addEventListener("click", () => {
      if (!selectedGuidedScope) {
        setStatus(els.guidedStatus, "Pick a scope first.");
        return;
      }
      setGuidedStep("create");
    });
    els.guidedCreateBack?.addEventListener("click", () => setGuidedStep("scope"));
    els.guidedCreateBtn?.addEventListener("click", onGuidedCreate);
    els.guidedUserText?.addEventListener("input", onGuidedTweakInput);
    els.guidedSceneRefresh?.addEventListener("click", () => {
      if (!selectedGuidedPreset || !selectedGuidedScope) return;
      const exclude = guidedScenePick?.scene_id;
      resetGuidedScene();
      void fetchGuidedScene({ excludeSceneId: exclude });
      if (typeof window.maliburoadTrack === "function") {
        window.maliburoadTrack("fan_guided_scene_refresh", {
          preset_id: selectedGuidedPreset.id,
          excluded_scene_id: exclude,
        });
      }
    });

    document.querySelectorAll(".guided-pick-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const presetId = chip.dataset.preset;
        if (!presetId) return;
        enterGuidedWithPreset(presetId, "short");
        if (typeof window.maliburoadTrack === "function") {
          window.maliburoadTrack("fan_guided_quick_pick", { preset_id: presetId });
        }
      });
    });

    document.querySelectorAll('input[name="quick-lane"]').forEach((radio) => {
      radio.addEventListener("change", () => syncQuickForm({ applySceneDefaults: true }));
    });
    els.stylePack.addEventListener("change", syncQuickForm);
    els.outputMode.addEventListener("change", syncModelDrivenUI);
    els.customOutputMode.addEventListener("change", () => {
      syncCustomTemplateFields();
      syncModelDrivenUI();
      reclampTimelineSliceForOutputMode();
    });
    els.customGrokTarget?.addEventListener("change", scheduleGrokPlanRefresh);
    els.customGrokExtend?.addEventListener("change", scheduleGrokPlanRefresh);
    els.studioModel?.addEventListener("change", () => {
      coerceGenFriendlyOutputMode(els.outputMode, activeQuickLane(), quickModel());
      coerceGenFriendlyOutputMode(
        els.customOutputMode,
        selectedCustomAsset?.source_type === "film" ? "film" : customSourceType,
        selectedModel()
      );
      syncModelDrivenUI();
      reclampTimelineSliceForOutputMode();
    });
    els.quickAspect.addEventListener("change", () => {
      els.quickAspect.dataset.last = els.quickAspect.value;
      syncPreviewAspect();
    });
    els.customAspect.addEventListener("change", () => {
      els.customAspect.dataset.last = els.customAspect.value;
      syncPreviewAspect();
    });
    els.guidedAspect?.addEventListener("change", syncPreviewAspect);
    els.failureDismiss?.addEventListener("click", hideFailureToast);
    els.failureBackdrop?.addEventListener("click", hideFailureToast);
    bindRemixHistoryEvents();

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
    els.sourceTabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        if (!studioReady) return;
        switchCustomTab(tab.dataset.type);
      });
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
      if (els.customPanel.hidden) return;
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(() => {
        if (customSourceType === "scene" && window.MalibuStudioBrowse?.onResize) {
          window.MalibuStudioBrowse.onResize();
        } else if (customSourceType === "scene" && window.MalibuStudioBrowse) {
          void window.MalibuStudioBrowse.refresh(customAssets);
        } else {
          renderGallery();
        }
      }, 150);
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
      syncStudioModelBarVisibility();
      seedStudioModels();
      await loadData();
      await refreshRateLimit();
      scheduleRateLimitRefresh();
      await loadGuidedPresets();
      renderGuidedStyleStep();
      renderGuidedScopeCards();
      populateStudioModels();
      populateStylePacks();
      populateQuickLanes();
      initMovieBrowse();
      bindEvents();
      syncStudioModelBarVisibility();
      syncQuickForm({ applySceneDefaults: activeQuickLane() === "scene" });
      syncModelDrivenUI();
      syncPreviewAspect();
      bindTimelineDrag();
      bindTimelineNudge();
      bindTimelinePreview();
      window.__studioCatalogSource = catalogSource;
      window.__studioRemixHistoryPath = REMIX_HISTORY_PATH;
      window.__studioMobileHooks = {
        getSelectedAssetId: () => selectedCustomAsset?.id || null,
        getSelectedAsset: () => selectedCustomAsset,
        getCustomSourceType: () => customSourceType,
        selectCustomTab: (type) => switchCustomTab(type),
        getAssetLabel: assetLabel,
        isGalleryLoading: () => galleryLoading,
        validateOutputStep: () => {
          const template = getTemplate(els.customTemplate.value);
          const outputMode = els.customOutputMode.value;
          if (!template) return "Choose a template.";
          if (!outputMode) return "Choose an output mode.";
          if (
            template?.userText?.required &&
            !isExternalGenOutput(outputMode) &&
            !els.customUserText.value.trim()
          ) {
            return "Add your text for this template.";
          }
          return null;
        },
        submitCustom: () => {
          if (typeof els.customForm?.requestSubmit === "function") {
            els.customForm.requestSubmit();
          } else {
            els.customCreateBtn?.click();
          }
        },
        refreshCustomPanel: () => {
          if (customSourceType === "scene" && window.MalibuStudioBrowse) {
            window.MalibuStudioBrowse.show(true);
          } else if (window.MalibuStudioBrowse) {
            window.MalibuStudioBrowse.show(false);
          }
          syncCustomTemplateFields();
          syncModelDrivenUI();
          if (timelineData && customSourceType === "scene" && els.timelinePanel) {
            els.timelinePanel.hidden = false;
          }
        },
        onPickRefresh: () => window.MalibuStudioMobile?.onPickRefresh?.(),
        onTrimStepActive: () => {
          if (timelineData && customSourceType === "scene") {
            schedulePreviewClipRefresh();
          }
        },
        isTrimPreviewReady: () => {
          const video = els.timelinePreview;
          const wrap = els.timelinePreviewWrap;
          if (!wrap || wrap.hidden || !video) return false;
          const src = video.getAttribute("src") || video.currentSrc;
          if (!src) return false;
          if (wrap.classList.contains("timeline-preview-wrap--error")) return false;
          return video.readyState >= 2;
        },
      };
      window.__studioGuidedHooks = {
        getSelectedPreset: () => selectedGuidedPreset,
        getSelectedScope: () => selectedGuidedScope,
        setGuidedStep,
        submitGuided: onGuidedCreate,
        validateGuidedStep: (step) => {
          if (step === "style" && !selectedGuidedPreset) return "Pick a remix style to continue.";
          if (step === "scope" && !selectedGuidedScope) return "Pick a scope to continue.";
          if (step === "create") {
            if (!guidedPromptText) return "Crafting your style prompt — wait a moment.";
            if (guidedSteerOutOfSync()) return "Still weaving your tweak — wait a moment.";
            if (!guidedScenePick?.scene_id) return "Picking a scene clip — wait a moment.";
            const display = resolvedGuidedPromptForDisplay();
            if (!display || display.length > GUIDED_PROMPT_MAX) {
              return "Prompt plus tweak exceeds Grok limit — shorten your tweak.";
            }
          }
          return null;
        },
        isGuidedPromptReady: () => Boolean(guidedPromptText),
      };
      if (window.MalibuStudioMobile) {
        window.MalibuStudioMobile.init({
          quickCreateBtn: els.quickCreateBtn,
          quickStatus: els.quickStatus,
          customCreateBtn: els.customCreateBtn,
          customStatus: els.customStatus,
          guidedCreateBtn: els.guidedCreateBtn,
          guidedStatus: els.guidedStatus,
          modeQuick: els.modeQuick,
          modeGuided: els.modeGuided,
          modeCustom: els.modeCustom,
          customPanel: els.customPanel,
          guidedPanel: els.guidedPanel,
          hooks: window.__studioMobileHooks,
          guidedHooks: window.__studioGuidedHooks,
        });
      }
      applyGuidedUrlParams();
      studioReady = true;
      window.__studioReady = true;
      await refreshCustomGalleryIfOpen();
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

    showDecoderToast();
  });

  window.addEventListener("beforeunload", () => {
    clearPollTimer();
    if (rateLimitRefreshTimer) window.clearInterval(rateLimitRefreshTimer);
    if (grokPlanTimer) window.clearTimeout(grokPlanTimer);
    if (previewClipTimer) window.clearTimeout(previewClipTimer);
  });
})();