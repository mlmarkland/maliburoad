/**
 * Makato AVN Desk v1 — Studio | Operator modes, Reel / Presence / Health.
 * Spec: docs/superpowers/specs/2026-07-11-avn-desk-v1-design.md
 */
(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = (cfg.apiBase || "").replace(/\/$/, "");
  const TOKEN_KEY = "maliburoad_operator_token";
  const MODE_KEY = "makato_avn_desk_mode";
  const PANES = ["reel", "presence", "identity", "health", "missions", "versions"];

  const $ = (id) => document.getElementById(id);

  let mode = "studio";
  let scenes = [];
  let selectedId = null;
  let lastHealth = null;

  function showError(msg) {
    const el = $("error-banner");
    if (!el) return;
    el.textContent = msg;
    el.style.display = "block";
    setTimeout(() => {
      el.style.display = "none";
    }, 7000);
  }

  function showSuccess(msg) {
    const el = $("success-banner");
    if (!el) return;
    el.textContent = msg;
    el.style.display = "block";
    setTimeout(() => {
      el.style.display = "none";
    }, 4000);
  }

  function token() {
    return (sessionStorage.getItem(TOKEN_KEY) || cfg.operatorToken || "").trim();
  }

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatDetail(detail, status) {
    if (detail == null || detail === "") return `Request failed (${status})`;
    if (typeof detail === "string") return detail;
    try {
      return JSON.stringify(detail);
    } catch {
      return `Request failed (${status})`;
    }
  }

  async function api(path, options = {}) {
    if (!API) throw new Error("Ops API URL missing — rebuild ops with MALIBUROAD_API_URL.");
    if (/localhost|127\.0\.0\.1/.test(API)) {
      throw new Error(
        `Ops points at ${API} — rebuild with MALIBUROAD_API_URL=https://api.montgomerymarkland.com`
      );
    }
    const { headers: optHeaders, ...rest } = options;
    let res;
    try {
      res = await fetch(`${API}${path}`, {
        ...rest,
        headers: {
          "Content-Type": "application/json",
          ...(optHeaders || {}),
        },
      });
    } catch (e) {
      if ((e && e.message) === "Failed to fetch") {
        throw new Error(`Could not reach ${API} (network or CORS).`);
      }
      throw e;
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(formatDetail(err.detail, res.status));
    }
    return res.json();
  }

  async function authed(path, options = {}) {
    const t = token();
    if (!t) throw new Error("Not signed in — save a session token above.");
    return api(path, {
      ...options,
      headers: {
        "X-Markland-Operator-Token": t,
        ...(options.headers || {}),
      },
    });
  }

  function setMode(next) {
    mode = next === "operator" ? "operator" : "studio";
    localStorage.setItem(MODE_KEY, mode);
    document.documentElement.classList.toggle("avn-mode-studio", mode === "studio");
    document.documentElement.classList.toggle("avn-mode-operator", mode === "operator");
    $("mode-studio")?.classList.toggle("active", mode === "studio");
    $("mode-operator")?.classList.toggle("active", mode === "operator");
  }

  function updateSessionUi() {
    const has = !!token();
    const badge = $("avn-session-status");
    if (badge) {
      badge.textContent = has ? "Session signed in" : "Not signed in";
      badge.className = "status-badge" + (has ? " ok" : " warn");
    }
    const card = $("avn-session-card");
    if (card) card.hidden = has;
  }

  function showPane(name) {
    const pane = PANES.includes(name) ? name : "reel";
    document.querySelectorAll(".avn-pane-nav button").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-pane") === pane);
    });
    document.querySelectorAll(".avn-pane").forEach((el) => {
      el.classList.toggle("active", el.getAttribute("data-pane") === pane);
    });
    if (location.hash !== "#" + pane) {
      history.replaceState(null, "", "#" + pane);
    }
  }

  function presenceChipsHtml(p) {
    if (!p) return "";
    const chips = [];
    for (const n of p.both || []) {
      chips.push(
        `<span class="avn-chip avn-chip-both" title="Face + voice">${escapeHtml(n)} · both</span>`
      );
    }
    for (const n of p.face || []) {
      chips.push(
        `<span class="avn-chip avn-chip-face" title="Face present">${escapeHtml(n)} · face</span>`
      );
    }
    for (const n of p.voice || []) {
      chips.push(
        `<span class="avn-chip avn-chip-voice" title="Voice present">${escapeHtml(n)} · voice</span>`
      );
    }
    return chips.length ? `<div class="avn-presence-line">${chips.join("")}</div>` : "";
  }

  function renderHealth(data) {
    lastHealth = data;
    const metrics = $("avn-health-metrics");
    const example = $("avn-health-example");
    if (data.swarm && $("avn-doctrine")) $("avn-doctrine").textContent = data.swarm;

    if (metrics) {
      const bind =
        data.bind_rate_pct != null
          ? `${data.bind_rate_pct}%`
          : data.bind_rate != null
            ? `${Math.round(Number(data.bind_rate) * 1000) / 10}%`
            : "—";
      const speakers =
        data.speakers_bound != null
          ? `${data.speakers_bound}/${data.speakers_total ?? "?"}`
          : "—";
      const enroll = data.speakers_enrolled != null ? String(data.speakers_enrolled) : "—";
      const job = data.voice_job_status || "—";
      const jobAt = data.voice_job_at ? ` · ${data.voice_job_at}` : "";
      const en = data.last_enrich || {};
      const enrichLine =
        en.scenes_tagged != null
          ? `${en.scenes_tagged}/${en.scenes_total ?? "?"}` +
            (en.coverage != null ? ` · ${Math.round(Number(en.coverage) * 1000) / 10}%` : "")
          : "—";
      metrics.innerHTML = `
        <div class="metric-row"><span>Speaker bind</span><strong>${escapeHtml(bind)}</strong></div>
        <div class="metric-row"><span>Speakers bound</span><strong>${escapeHtml(speakers)}</strong></div>
        <div class="metric-row"><span>Voice bank enrolls</span><strong>${escapeHtml(enroll)}</strong></div>
        <div class="metric-row"><span>Last voice mission</span><strong>${escapeHtml(job)}${escapeHtml(jobAt)}</strong></div>
        <div class="metric-row"><span>Last scene enrich</span><strong>${escapeHtml(enrichLine)}</strong></div>
      `;
    }

    if (example) {
      const p = data.example_scene;
      if (p && p.summary) {
        example.hidden = false;
        example.innerHTML =
          `<strong>Example ${escapeHtml(p.scene_id || "scene-054")}</strong>` +
          `<div class="scene-presence-meta">${escapeHtml(p.summary)}</div>` +
          presenceChipsHtml(p);
      } else {
        example.hidden = true;
      }
    }

    // Identity — A+V+N framing (voice enroll is A only; swarm uses full stack)
    const idOut = $("avn-identity-out");
    if (idOut) {
      const enroll = data.speakers_enrolled != null ? String(data.speakers_enrolled) : "—";
      const check =
        data.voice_self_check === true
          ? "passed"
          : data.voice_self_check === false
            ? "missed"
            : "—";
      const mods = data.modalities || {};
      const modLine = [
        mods.audio !== false ? "Audio" : null,
        mods.visual !== false ? "Visual" : null,
        mods.narrative !== false ? "Narrative" : null,
      ]
        .filter(Boolean)
        .join(" · ");
      const chars = Array.isArray(data.characters) ? data.characters : [];
      let charHtml = "";
      if (chars.length) {
        charHtml =
          '<div style="grid-column:1/-1;margin-top:0.5rem;"><strong>Enrolled (A)</strong><div class="avn-presence-line">' +
          chars
            .map(
              (c) =>
                `<span class="avn-chip avn-chip-voice">${escapeHtml(
                  c.display_name || c.id || "?"
                )}</span>`
            )
            .join("") +
          "</div></div>";
      }
      idOut.innerHTML = `
        <div class="metric-row"><span>Modalities</span><strong>${escapeHtml(modLine || "A · V · N")}</strong></div>
        <div class="metric-row"><span>Voice enrolls (A)</span><strong>${escapeHtml(enroll)}</strong></div>
        <div class="metric-row"><span>Voice self-check</span><strong>${escapeHtml(check)}</strong></div>
        <div class="metric-row"><span>Speaker bind (A+V)</span><strong>${escapeHtml(
          data.bind_rate_pct != null ? data.bind_rate_pct + "%" : "—"
        )}</strong></div>
        ${charHtml}
        <p class="placeholder" style="grid-column:1/-1;margin:0.5rem 0 0;">
          Identity memory is multi-modal: voice enrolls (A), face/character refs (V), dialogue and scene meaning (N).
          Swarm improves all three. Studio corrects Presence mistakes; Operator may request missions.
        </p>
      `;
    }

    // Missions — Stage 2 swarm proposals + humanized A / V / N outcomes
    const mOut = $("avn-missions-out");
    if (mOut) {
      const props = Array.isArray(data.swarm_proposals) ? data.swarm_proposals : [];
      const list = Array.isArray(data.missions) ? data.missions : null;
      let html = "";
      if (props.length) {
        html +=
          `<div style="margin-bottom:0.75rem;"><strong>Stage 2 proposals</strong></div>` +
          props
            .map((p) => {
              const tier = escapeHtml(p.risk_tier || "propose_only");
              const act = p.auto_act_class
                ? ` · auto: ${escapeHtml(p.auto_act_class)}`
                : "";
              const st = p.status ? ` · ${escapeHtml(p.status)}` : "";
              return (
                `<div style="margin-bottom:0.75rem;">` +
                `<strong>${escapeHtml(p.title || p.id || "proposal")}</strong>` +
                `<div class="scene-presence-meta">[${tier}]${act}${st}</div>` +
                (p.detail
                  ? `<div class="scene-presence-meta">${escapeHtml(p.detail)}</div>`
                  : "") +
                `</div>`
              );
            })
            .join("");
      }
      if (list && list.length) {
        html +=
          (html
            ? `<div style="margin:0.85rem 0 0.5rem;"><strong>Modality outcomes</strong></div>`
            : "") +
          list
            .map((m) => {
              const mod = escapeHtml(m.modality || "?");
              const title = escapeHtml(m.title || "Mission");
              const st = escapeHtml(m.status || "—");
              const outcome = escapeHtml(m.outcome || "");
              const at = m.at ? escapeHtml(m.at) : "";
              return (
                `<div style="margin-bottom:0.75rem;">` +
                `<strong>[${mod}] ${title}</strong>` +
                `<div class="scene-presence-meta">Status: ${st}${at ? " · " + at : ""}</div>` +
                (outcome ? `<div class="scene-presence-meta">${outcome}</div>` : "") +
                `</div>`
              );
            })
            .join("");
      }
      if (!html) {
        const st = data.voice_job_status || "unknown";
        const at = data.voice_job_at || "";
        const enroll = data.speakers_enrolled != null ? data.speakers_enrolled : "?";
        const en = data.last_enrich || {};
        html = `
          <div style="margin-bottom:0.75rem;">
            <strong>[A] Voice identity</strong>
            <div class="scene-presence-meta">Status: ${escapeHtml(st)}${at ? " · " + escapeHtml(at) : ""}</div>
            <div class="scene-presence-meta">Outcome: ${escapeHtml(String(enroll))} speakers enrolled</div>
          </div>
          <div style="margin-bottom:0.75rem;">
            <strong>[V+N] Scene enrich</strong>
            <div class="scene-presence-meta">Outcome: ${escapeHtml(
              en.scenes_tagged != null
                ? `${en.scenes_tagged}/${en.scenes_total ?? "?"} tagged`
                : "—"
            )}</div>
          </div>
          <div>
            <strong>[A+V] Speaker bind</strong>
            <div class="scene-presence-meta">Outcome: ${escapeHtml(
              data.bind_rate_pct != null ? data.bind_rate_pct + "% bound" : "—"
            )}</div>
          </div>
        `;
      }
      mOut.innerHTML = html;
    }
  }

  async function loadHealth() {
    if (!token()) {
      const metrics = $("avn-health-metrics");
      if (metrics) {
        metrics.innerHTML = '<p class="placeholder">Sign in to load film health.</p>';
      }
      return;
    }
    const data = await authed("/ops/catalog/avn/status");
    renderHealth(data);
  }

  function renderSceneList() {
    const list = $("avn-scene-list");
    if (!list) return;
    const q = ($("avn-scene-filter")?.value || "").trim().toLowerCase();
    list.innerHTML = "";
    const filtered = scenes.filter((s) => {
      if (!q) return true;
      const id = (s.id || "").toLowerCase();
      const title = (s.title || "").toLowerCase();
      return id.includes(q) || title.includes(q);
    });
    if (!filtered.length) {
      list.innerHTML = '<li class="placeholder" style="padding:0.75rem;">No scenes match.</li>';
      return;
    }
    for (const s of filtered) {
      const li = document.createElement("li");
      if (s.id === selectedId) li.classList.add("selected");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.innerHTML = `<span class="sid">${escapeHtml(s.id)}</span> · ${escapeHtml(
        s.title || "Untitled"
      )}`;
      btn.addEventListener("click", () => selectScene(s.id));
      li.appendChild(btn);
      list.appendChild(li);
    }
  }

  async function loadScenes() {
    // Public catalog list — no operator token required
    const data = await api("/ops/catalog/assets?type=scene&limit=80&offset=0");
    scenes = data.assets || [];
    renderSceneList();
    const prefer =
      scenes.find((s) => s.id === "scene-054") ||
      scenes.find((s) => (s.id || "").includes("054")) ||
      scenes[0];
    if (prefer && !selectedId) {
      await selectScene(prefer.id);
    } else if (selectedId) {
      renderSceneList();
    }
  }

  async function selectScene(sceneId) {
    selectedId = sceneId;
    if ($("avn-selected-scene")) $("avn-selected-scene").textContent = sceneId || "—";
    renderSceneList();
    const out = $("avn-presence-out");
    if (!token()) {
      if (out) {
        out.innerHTML =
          '<span class="placeholder">Sign in to load face / voice presence for this scene.</span>';
      }
      return;
    }
    if (out) out.innerHTML = '<span class="placeholder">Loading presence…</span>';
    try {
      const data = await authed(
        `/ops/catalog/avn/presence/${encodeURIComponent(sceneId)}`
      );
      const p = data.presence || data;
      if (out) {
        out.innerHTML =
          `<strong>${escapeHtml(p.scene_id || sceneId)}</strong>` +
          `<div class="scene-presence-meta">${escapeHtml(p.summary || "No face/voice tags yet")}</div>` +
          presenceChipsHtml(p);
      }
    } catch (e) {
      if (out) out.innerHTML = `<span class="placeholder">Error: ${escapeHtml(e.message)}</span>`;
      throw e;
    }
  }

  async function runVoiceMission() {
    if (mode !== "operator") {
      showError("Voice enroll mission is Operator mode only.");
      return;
    }
    const data = await authed("/ops/catalog/avn/voice-identity/run", {
      method: "POST",
      body: JSON.stringify({ dry_run: false, max_clip_sec: 4 }),
    });
    const job = data.job || {};
    showSuccess(
      `Voice mission ${job.status || "done"} — enrolls: ${job.enroll_count != null ? job.enroll_count : "?"}`
    );
    await loadHealth();
  }

  function bindEvents() {
    $("mode-studio")?.addEventListener("click", () => setMode("studio"));
    $("mode-operator")?.addEventListener("click", () => setMode("operator"));

    document.querySelectorAll(".avn-pane-nav button").forEach((btn) => {
      btn.addEventListener("click", () => showPane(btn.getAttribute("data-pane")));
    });

    $("avn-token-save")?.addEventListener("click", async () => {
      const input = $("avn-token-input");
      const val = (input && input.value || "").trim();
      if (!val) {
        showError("Paste a session token first.");
        return;
      }
      sessionStorage.setItem(TOKEN_KEY, val);
      if (input) input.value = "";
      updateSessionUi();
      showSuccess("Session saved for this browser.");
      try {
        await loadHealth();
        if (selectedId) await selectScene(selectedId);
      } catch (e) {
        showError(e.message);
      }
    });

    $("avn-health-refresh")?.addEventListener("click", () => {
      loadHealth().catch((e) => showError(e.message));
    });
    $("avn-scenes-refresh")?.addEventListener("click", () => {
      loadScenes().catch((e) => showError(e.message));
    });
    $("avn-scene-filter")?.addEventListener("input", () => renderSceneList());
    $("avn-voice-run")?.addEventListener("click", () => {
      runVoiceMission().catch((e) => showError(e.message));
    });

    window.addEventListener("hashchange", () => {
      const h = (location.hash || "#reel").replace(/^#/, "");
      showPane(h);
    });
  }

  async function init() {
    bindEvents();
    setMode(localStorage.getItem(MODE_KEY) || "studio");
    updateSessionUi();
    const h = (location.hash || "#reel").replace(/^#/, "");
    showPane(PANES.includes(h) ? h : "reel");
    try {
      await loadScenes();
      if (token()) await loadHealth();
    } catch (e) {
      showError(e.message || "Could not load AVN Desk");
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
