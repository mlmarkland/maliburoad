/**
 * Global ops busy / progress surface.
 * Any fetch to apiBase auto-shows a top progress bar + "Working on it…" banner.
 * Call OpsBusy.begin/end/run for non-fetch work.
 */
(function () {
  const MIN_MS = 320;
  let depth = 0;
  let hideTimer = null;
  let shownAt = 0;
  let root = null;
  let labelEl = null;
  let barEl = null;

  function ensureDom() {
    if (root) return;
    root = document.createElement("div");
    root.id = "ops-busy-root";
    root.className = "ops-busy-root";
    root.hidden = true;
    root.setAttribute("role", "status");
    root.setAttribute("aria-live", "polite");
    root.innerHTML = [
      '<div class="ops-busy-bar" aria-hidden="true"><div class="ops-busy-bar-indeterminate"></div></div>',
      '<div class="ops-busy-banner">',
      '  <span class="ops-busy-spinner" aria-hidden="true"></span>',
      '  <span class="ops-busy-label">Working on it…</span>',
      "</div>",
    ].join("");
    document.body.appendChild(root);
    barEl = root.querySelector(".ops-busy-bar");
    labelEl = root.querySelector(".ops-busy-label");
  }

  function defaultLabel(url) {
    const u = String(url || "");
    if (/voice-identity\/run/.test(u)) return "Running voice identity…";
    if (/voice-identity\/status/.test(u)) return "Loading voice status…";
    if (/\/ops\/film\/status/.test(u)) return "Refreshing film status…";
    if (/\/ops\/film\/search|scene/.test(u)) return "Searching scenes…";
    if (/reject/.test(u)) return "Submitting reject…";
    if (/sympathy/.test(u)) return "Loading sympathy map…";
    if (/\/ops\/catalog\/?(\?|$)/.test(u) && !/avn/.test(u)) return "Loading inventory…";
    if (/scorecard/.test(u)) return "Loading scorecard…";
    if (/character/.test(u)) return "Working on characters…";
    if (/hero|enrich/.test(u)) return "Updating scenes…";
    return "Working on it…";
  }

  function show(message) {
    ensureDom();
    if (hideTimer) {
      clearTimeout(hideTimer);
      hideTimer = null;
    }
    if (labelEl) labelEl.textContent = message || "Working on it…";
    root.hidden = false;
    document.documentElement.classList.add("ops-is-busy");
    if (depth === 1) shownAt = Date.now();
  }

  function hideNow() {
    if (!root) return;
    root.hidden = true;
    document.documentElement.classList.remove("ops-is-busy");
  }

  function scheduleHide() {
    const elapsed = Date.now() - shownAt;
    const wait = Math.max(0, MIN_MS - elapsed);
    if (hideTimer) clearTimeout(hideTimer);
    hideTimer = setTimeout(() => {
      hideTimer = null;
      if (depth === 0) hideNow();
    }, wait);
  }

  function begin(message) {
    depth += 1;
    show(message || "Working on it…");
  }

  function end() {
    depth = Math.max(0, depth - 1);
    if (depth === 0) scheduleHide();
  }

  async function run(message, fn) {
    begin(message);
    try {
      return await fn();
    } finally {
      end();
    }
  }

  function shouldTrack(url) {
    const api = (window.MALIBUROAD_OPS_CONFIG || {}).apiBase || "";
    if (!api || !url) return false;
    const s = String(url);
    return s.startsWith(api) || s.startsWith("/ops/") || s.includes("montgomerymarkland.com");
  }

  const origFetch = window.fetch.bind(window);
  window.fetch = function opsBusyFetch(input, init) {
    const url =
      typeof input === "string"
        ? input
        : input && typeof input.url === "string"
          ? input.url
          : "";
    const track = shouldTrack(url);
    if (track) begin(defaultLabel(url));
    return Promise.resolve(origFetch(input, init)).finally(() => {
      if (track) end();
    });
  };

  // Immediate feedback on control activation (before async work starts).
  // Pairs with a delayed end(); in-flight fetch() holds the bar longer.
  document.addEventListener(
    "click",
    (ev) => {
      const t = ev.target;
      if (!t || !t.closest) return;
      const btn = t.closest("button, input[type=submit], a.btn, .btn");
      if (!btn || btn.disabled || btn.getAttribute("aria-disabled") === "true") return;
      if (btn.tagName === "A" && !btn.classList.contains("btn")) return;
      const msg =
        btn.getAttribute("data-busy-label") ||
        (btn.textContent || "").trim().slice(0, 48) ||
        "Working on it…";
      begin(msg);
      setTimeout(end, 700);
    },
    true
  );

  window.OpsBusy = { begin, end, run, defaultLabel };
})();
