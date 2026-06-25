(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = (cfg.apiBase || "").replace(/\/$/, "");
  const TOKEN_KEY = "maliburoad_operator_token";
  const OPERATOR_HEADER = "X-Markland-Operator-Token";

  const $ = (id) => document.getElementById(id);

  let selectedHit = null;
  let statusPayload = null;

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

  async function refreshStatus() {
    const button = $("refresh-status");
    setButtonBusy(button, true, { busyLabel: "Refreshing…" });
    try {
      const data = await api("/ops/film/status");
      renderStatus(data);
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

  function renderSceneResults(hits) {
    const list = $("scene-results");
    if (!list) return;
    list.replaceChildren();
    if (!hits.length) {
      const empty = document.createElement("li");
      empty.className = "placeholder";
      empty.textContent = "No matching scenes.";
      list.appendChild(empty);
      return;
    }

    for (const hit of hits) {
      const item = document.createElement("li");
      item.className = "scene-result-item";

      const body = document.createElement("div");
      body.className = "scene-result-body";

      const thumb = document.createElement("div");
      thumb.className = "scene-thumb-wrap";
      loadSceneThumb(thumb, hit.scene_id);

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
      renderSceneResults(data.hits || []);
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
  }

  function clearRejectSelection() {
    selectedHit = null;
    const noSel = $("no-scene-selection");
    const form = $("reject-form");
    if (noSel) noSel.hidden = false;
    if (form) form.hidden = true;
  }

  async function submitReject() {
    if (!selectedHit) {
      showError("Select a scene first.");
      return;
    }
    const reason = ($("reject-reason")?.value || "").trim();
    if (!reason) {
      showError("Rejection reason is required.");
      return;
    }
    const slot = $("reject-slot")?.value || "rank.hitl";
    const artifactType = $("reject-artifact-type")?.value || "hero_candidate";
    const agentRunId = statusPayload?.intel?.last_run_id || statusPayload?.eval_run_id || null;
    const body = {
      slot,
      entity_id: selectedHit.scene_id,
      artifact_type: artifactType,
      reason,
    };
    if (agentRunId) body.agent_run_id = agentRunId;

    try {
      await api("/ops/film/reject", {
        method: "POST",
        body: JSON.stringify(body),
      });
      showSuccess(`Rejected ${selectedHit.scene_id}.`);
      clearRejectSelection();
    } catch (error) {
      showError(error.message);
    }
  }

  function bindEvents() {
    $("save-operator-token")?.addEventListener("click", saveToken);
    $("refresh-status")?.addEventListener("click", refreshStatus);
    $("search-scenes")?.addEventListener("click", searchScenes);
    $("scene-query")?.addEventListener("keydown", (event) => {
      if (event.key === "Enter") searchScenes();
    });
    $("submit-reject")?.addEventListener("click", submitReject);
    $("cancel-reject")?.addEventListener("click", clearRejectSelection);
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