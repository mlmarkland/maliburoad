(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = cfg.apiBase || "";

  const $ = (id) => document.getElementById(id);

  let channels = { social: [], private: [] };
  let bundles = [];
  let selectedId = null;
  let currentBundle = null;

  let fanJobs = [];
  let fanJobsCursor = null;
  let selectedFanJobId = null;
  let fanPreview = null;

  function showError(msg) {
    const el = $("error-banner");
    if (!el) return;
    el.textContent = msg;
    el.style.display = "block";
    setTimeout(() => { el.style.display = "none"; }, 6000);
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

  function formatDuration(sec) {
    if (!sec && sec !== 0) return "—";
    const s = Math.round(sec);
    const m = Math.floor(s / 60);
    const r = s % 60;
    return m ? `${m}:${String(r).padStart(2, "0")}` : `${r}s`;
  }

  function renderMediaViewport(container, { url, kind, poster, hasAudio }) {
    if (!container || !url) return;
    container.hidden = false;
    container.replaceChildren();
    if (kind === "video") {
      const video = document.createElement("video");
      video.src = url;
      video.controls = true;
      video.playsInline = true;
      video.preload = "metadata";
      if (poster) video.poster = poster;
      if (hasAudio === false) video.muted = true;
      video.className = "viewport-media";
      container.appendChild(video);
    } else {
      const img = document.createElement("img");
      img.src = url;
      img.alt = "Preview";
      img.className = "viewport-media";
      container.appendChild(img);
    }
  }

  function primaryAsset(bundle) {
    return (bundle?.assets || [])[0] || null;
  }

  function payloadsFromBundle(bundle) {
    const cp = bundle.channel_payloads || {};
    const captions = bundle.captions || {};
    return {
      x: cp.x || { text: captions.x || "", media_asset_id: primaryAsset(bundle)?.asset_id },
      telegram: cp.telegram || { text: captions.telegram || "", media_asset_id: primaryAsset(bundle)?.asset_id },
      email: cp.email || {
        subject: "Malibu Road",
        body_text: captions.email || "",
        body_html: "",
        format: "enriched",
      },
    };
  }

  function updateXCounter() {
    const ta = document.querySelector("#compose-x-text");
    const counter = $("x-char-counter");
    if (!ta || !counter) return;
    const len = ta.value.length;
    counter.textContent = `${len}/280`;
    counter.classList.toggle("over-limit", len > 280);
  }

  function renderComposeFields(bundle) {
    const container = $("compose-fields");
    if (!container) return;
    const payloads = payloadsFromBundle(bundle);
    const asset = primaryAsset(bundle);
    const assetNote = asset
      ? `${asset.kind} · ${asset.aspect || "—"}${asset.has_audio ? " · audio" : ""}`
      : "No media attached";

    container.innerHTML = `
      <p class="compose-asset-note">Media: ${assetNote}</p>
      <div class="compose-channel" data-channel="x">
        <label class="field-label">X — text (280)
          <textarea id="compose-x-text" rows="3" maxlength="320">${payloads.x.text || ""}</textarea>
          <span id="x-char-counter" class="char-counter">0/280</span>
        </label>
      </div>
      <div class="compose-channel" data-channel="telegram">
        <label class="field-label">Telegram — caption
          <textarea id="compose-telegram-text" rows="3">${payloads.telegram.text || ""}</textarea>
        </label>
      </div>
      <div class="compose-channel" data-channel="email">
        <label class="field-label">Email — subject
          <input type="text" id="compose-email-subject" value="${(payloads.email.subject || "").replace(/"/g, "&quot;")}">
        </label>
        <label class="field-label">Email — plain body
          <textarea id="compose-email-text" rows="3">${payloads.email.body_text || ""}</textarea>
        </label>
        <label class="field-label">Email — HTML (enriched)
          <textarea id="compose-email-html" rows="4">${payloads.email.body_html || ""}</textarea>
        </label>
        <label class="field-label">Email format
          <select id="compose-email-format">
            <option value="enriched" ${payloads.email.format === "enriched" ? "selected" : ""}>enriched (multipart)</option>
            <option value="basic" ${payloads.email.format === "basic" ? "selected" : ""}>basic (plain only)</option>
          </select>
        </label>
      </div>`;

    $("compose-x-text")?.addEventListener("input", updateXCounter);
    updateXCounter();
  }

  function renderChannelEditor(bundle) {
    const box = $("channel-checkboxes");
    if (!box) return;
    box.innerHTML = "";

    const selected = new Set([...(bundle.social_channels || []), ...(bundle.private_channels || [])]);

    for (const ch of [...channels.social, ...channels.private]) {
      const label = document.createElement("label");
      label.className = "channel-chip";
      const checked = selected.has(ch.id) ? "checked" : "";
      label.innerHTML = `<input type="checkbox" data-channel="${ch.id}" data-kind="${ch.kind}" ${checked}> ${ch.name}`;
      box.appendChild(label);
    }

    renderComposeFields(bundle);
  }

  function renderAttribution(bundle) {
    const block = $("attribution-block");
    const toggle = $("attribution-toggle");
    if (!block || !toggle) return;
    const show = bundle.provenance === "fan_curated" || bundle.attribution;
    block.hidden = !show;
    if (!show) return;
    toggle.checked = bundle.attribution?.display_enabled !== false;
  }

  function renderBundleMedia(bundle) {
    const viewport = $("bundle-media-viewport");
    if (!viewport) return;
    const asset = primaryAsset(bundle);
    if (!asset?.preview_url) {
      viewport.hidden = true;
      viewport.replaceChildren();
      return;
    }
    renderMediaViewport(viewport, {
      url: asset.preview_url,
      kind: asset.kind,
      poster: asset.poster_url,
      hasAudio: asset.has_audio,
    });
  }

  function collectEdits() {
    const social = [];
    const privateCh = [];
    document.querySelectorAll("#channel-checkboxes input[data-channel]").forEach((input) => {
      if (!input.checked) return;
      if (input.dataset.kind === "private") privateCh.push(input.dataset.channel);
      else social.push(input.dataset.channel);
    });

    const assetId = primaryAsset(currentBundle)?.asset_id || null;
    const xText = ($("compose-x-text")?.value || "").trim().slice(0, 280);
    const telegramText = ($("compose-telegram-text")?.value || "").trim();
    const emailSubject = ($("compose-email-subject")?.value || "").trim();
    const emailText = ($("compose-email-text")?.value || "").trim();
    const emailHtml = ($("compose-email-html")?.value || "").trim();
    const emailFormat = $("compose-email-format")?.value || "enriched";

    const channel_payloads = {
      x: { text: xText, media_asset_id: assetId },
      telegram: { text: telegramText, media_asset_id: assetId },
      email: {
        subject: emailSubject,
        body_text: emailText,
        body_html: emailHtml,
        format: emailFormat,
      },
    };

    const captions = {
      x: xText,
      telegram: telegramText,
      email: emailText,
    };

    const payload = {
      social_channels: social,
      private_channels: privateCh,
      channel_payloads,
      captions,
    };

    const attrBlock = $("attribution-block");
    if (attrBlock && !attrBlock.hidden) {
      payload.attribution = {
        display_enabled: $("attribution-toggle")?.checked !== false,
        display: "via a fan",
        label: "Fan Generated",
      };
    }

    return payload;
  }

  function bundleEditable(bundle) {
    const results = bundle.placement_results || {};
    const hasPlacementErrors = Object.values(results).some(
      (value) => typeof value === "string" && value.includes(":error:")
    );
    const canRetry =
      (bundle.status === "committed" || bundle.status === "placed") &&
      (!Object.keys(results).length || hasPlacementErrors);
    return bundle.status === "pending_review" || bundle.status === "draft" || canRetry;
  }

  function expectedChannels(bundle) {
    return [...(bundle.social_channels || []), ...(bundle.private_channels || [])];
  }

  function pendingChannels(bundle) {
    const results = bundle.placement_results || {};
    return expectedChannels(bundle).filter((channelId) => !results[channelId]);
  }

  function placementPollComplete(bundle, priorResults = null) {
    if (bundle.status === "placed") {
      if (!priorResults) return true;
      return placementResultsChanged(priorResults, bundle.placement_results);
    }
    if (bundle.placement_workflow_execution_arn) return false;
    return pendingChannels(bundle).length === 0;
  }

  function placementPlacingNote(bundle, attempt, max) {
    if (bundle.status === "placed") return null;
    const pending = pendingChannels(bundle);
    if (pending.length) {
      return `committed · placing ${pending.join(", ")} (${attempt}/${max})`;
    }
    if (bundle.placement_workflow_execution_arn) {
      return `committed · finalizing (${attempt}/${max})`;
    }
    return `committed · placing (${attempt}/${max})`;
  }

  function placementResultsPayload(bundle, { placingNote = null } = {}) {
    const pending = pendingChannels(bundle);
    const payload = {
      placement_results: bundle.placement_results || {},
      placement_workflow_execution_arn: bundle.placement_workflow_execution_arn || null,
      placement_workflow_started_at: bundle.placement_workflow_started_at || null,
    };
    if (placingNote) payload.placing = placingNote;
    if (pending.length && bundle.status !== "placed") payload.pending_channels = pending;
    return payload;
  }

  function renderPlacementResults(bundle, { placingNote = null } = {}) {
    const results = bundle.placement_results || {};
    const hasResults = Object.keys(results).length > 0;
    const panel = $("placement-results");
    const pre = $("results-pre");
    if (!panel || !pre) return;
    panel.hidden = !hasResults && !bundle.placement_workflow_execution_arn && !placingNote;
    pre.textContent = JSON.stringify(placementResultsPayload(bundle, { placingNote }), null, 2);
    if (placingNote) {
      const statusEl = $("detail-status");
      if (statusEl) statusEl.textContent = placingNote;
    } else if ($("detail-status")) {
      $("detail-status").textContent = bundle.status;
    }
  }

  function placementResultsChanged(before, after) {
    return JSON.stringify(before || {}) !== JSON.stringify(after || {});
  }

  function needsPlacementPoll(bundle, priorResults) {
    return !placementPollComplete(bundle, priorResults);
  }

  async function pollBundlePlacement(
    bundleId,
    { attempts = 45, intervalMs = 2000, priorResults = null, onUpdate = null } = {}
  ) {
    for (let i = 0; i < attempts; i += 1) {
      await new Promise((resolve) => setTimeout(resolve, intervalMs));
      const bundle = await api(`/place/bundles/${bundleId}`);
      const placingNote = placementPlacingNote(bundle, i + 1, attempts);
      if (onUpdate) onUpdate(bundle, i + 1, attempts);
      else renderPlacementResults(bundle, { placingNote });

      if (placementPollComplete(bundle, priorResults)) return bundle;
    }
    return api(`/place/bundles/${bundleId}`);
  }

  function isRetry(bundle) {
    const results = bundle.placement_results || {};
    const hasPlacementErrors = Object.values(results).some(
      (value) => typeof value === "string" && value.includes(":error:")
    );
    return (
      (bundle.status === "committed" || bundle.status === "placed") &&
      (!Object.keys(results).length || hasPlacementErrors)
    );
  }

  async function selectBundle(bundleId) {
    selectedId = bundleId;
    renderBundleList();
    try {
      const bundle = await api(`/place/bundles/${bundleId}`);
      currentBundle = bundle;
      $("no-selection").hidden = true;
      $("detail-panel").hidden = false;
      $("detail-id").textContent = bundle.bundle_id;
      $("detail-status").textContent = bundle.status;
      $("detail-created").textContent = (bundle.created_at || "").replace("T", " ").slice(0, 19);
      $("detail-provenance").textContent = bundle.provenance || "—";
      $("detail-jobs").textContent = (bundle.creative_job_ids || []).join(", ") || "—";

      renderBundleMedia(bundle);
      renderAttribution(bundle);
      renderChannelEditor(bundle);

      const editable = bundleEditable(bundle);
      const retry = isRetry(bundle);
      $("review-actions").hidden = !editable;
      const approveBtn = $("approve-btn");
      if (approveBtn) approveBtn.textContent = retry ? "Retry Push" : "Approve & Push";
      $("save-btn").hidden = retry;

      renderPlacementResults(bundle);
      $("rejection-block").hidden = bundle.status !== "rejected";
      $("rejection-text").textContent = bundle.rejection_reason || "";
    } catch (e) {
      showError(e.message);
    }
  }

  function renderBundleList() {
    const list = $("bundle-list");
    if (!list) return;
    list.innerHTML = "";
    if (!bundles.length) {
      list.innerHTML = '<li class="placeholder">No bundles in queue</li>';
      return;
    }
    for (const bundle of bundles) {
      const li = document.createElement("li");
      li.className = `bundle-item${bundle.bundle_id === selectedId ? " selected" : ""}`;
      const channelCount = (bundle.social_channels?.length || 0) + (bundle.private_channels?.length || 0);
      const prov = bundle.provenance ? `<span class="provenance-pill">${bundle.provenance}</span>` : "";
      li.innerHTML = `
        <button type="button" data-id="${bundle.bundle_id}">
          <span class="status-pill ${bundle.status}">${bundle.status}</span>
          ${prov}
          <code>${bundle.bundle_id.slice(0, 8)}…</code>
          <span class="bundle-meta">${channelCount} channels · ${(bundle.created_at || "").slice(0, 10)}</span>
        </button>`;
      li.querySelector("button").addEventListener("click", () => selectBundle(bundle.bundle_id));
      list.appendChild(li);
    }
  }

  function fanJobThumbMarkup(job) {
    const thumbPath = job.thumb_api_path || `/ops/fan-jobs/${encodeURIComponent(job.fan_job_id)}/thumb`;
    const thumbSrc = `${API}${thumbPath}`;
    return `<img src="${thumbSrc}" alt="" class="fan-thumb" loading="lazy">`;
  }

  function renderFanJobList() {
    const list = $("fan-job-list");
    if (!list) return;
    list.innerHTML = "";
    if (!fanJobs.length) {
      list.innerHTML = '<li class="placeholder">No fan jobs in gallery (last 30 days)</li>';
      return;
    }
    for (const job of fanJobs) {
      const li = document.createElement("li");
      li.className = `fan-job-card${job.fan_job_id === selectedFanJobId ? " selected" : ""}`;
      const thumb = fanJobThumbMarkup(job);
      const badge = job.output_type === "video" ? "▶" : "◻";
      li.innerHTML = `
        <button type="button" data-id="${job.fan_job_id}">
          ${thumb}
          <span class="fan-job-meta">
            <code>${job.fan_job_id.slice(0, 8)}…</code>
            <span>${badge} ${(job.created_at || "").slice(0, 10)}</span>
          </span>
        </button>`;
      li.querySelector("button").addEventListener("click", () => selectFanJob(job.fan_job_id));
      list.appendChild(li);
    }
  }

  async function selectFanJob(fanJobId) {
    selectedFanJobId = fanJobId;
    renderFanJobList();
    try {
      fanPreview = await api(`/ops/fan-jobs/${fanJobId}/preview`);
      const panel = $("fan-viewport-panel");
      if (panel) panel.hidden = false;
      $("fan-viewport-id").textContent = fanPreview.fan_job_id;
      $("fan-viewport-type").textContent = fanPreview.output_type || "—";
      $("fan-viewport-duration").textContent = formatDuration(fanPreview.duration_sec);
      $("fan-viewport-audio").textContent = fanPreview.has_audio ? "yes" : "no";

      const viewport = $("fan-viewport");
      renderMediaViewport(viewport, {
        url: fanPreview.media_url || fanPreview.preview_url,
        kind: fanPreview.output_type === "video" ? "video" : "image",
        poster: fanPreview.poster_url,
        hasAudio: fanPreview.has_audio,
      });
    } catch (e) {
      showError(e.message);
    }
  }

  async function loadFanJobs(append = false) {
    const qs = new URLSearchParams({ days: "30", limit: "20" });
    if (append && fanJobsCursor) qs.set("cursor", fanJobsCursor);
    const data = await api(`/ops/fan-jobs?${qs}`);
    fanJobsCursor = data.next_cursor || null;
    fanJobs = append ? [...fanJobs, ...(data.jobs || [])] : (data.jobs || []);
    $("load-more-fan-jobs").hidden = !fanJobsCursor;
    renderFanJobList();
  }

  async function featureFanJob() {
    if (!selectedFanJobId) return;
    if (!confirm("Feature this fan job for official push?")) return;
    try {
      const created = await api("/place/bundles/from-fan-job", {
        method: "POST",
        body: JSON.stringify({ fan_job_id: selectedFanJobId }),
      });
      showSuccess("Fan job featured — bundle created.");
      $("status-filter").value = "pending_review";
      await loadBundles({ keepSelection: true });
      await selectBundle(created.bundle_id);
      document.getElementById("bundle-detail")?.scrollIntoView({ behavior: "smooth" });
    } catch (e) {
      showError(e.message);
    }
  }

  function placementSummary(results) {
    const values = Object.values(results || {});
    const channels = Object.keys(results || {}).length;
    const live = values.filter(
      (v) => typeof v === "string" && (v.includes(":posted:") || v.includes(":sent:"))
    ).length;
    const dry = values.filter((v) => typeof v === "string" && v.includes(":dry-run:")).length;
    const errors = values.filter((v) => typeof v === "string" && v.includes(":error:")).length;
    return { channels, live, dry, errors };
  }

  async function loadBundles({ keepSelection = false } = {}) {
    const status = $("status-filter")?.value || "";
    const qs = status ? `?status=${encodeURIComponent(status)}&limit=50` : "?limit=50";
    const data = await api(`/place/bundles${qs}`);
    bundles = data.bundles || [];
    renderBundleList();
    if (!keepSelection && selectedId && !bundles.find((b) => b.bundle_id === selectedId)) {
      selectedId = null;
      currentBundle = null;
      $("no-selection").hidden = false;
      $("detail-panel").hidden = true;
    }
  }

  function renderCreateChannels() {
    const container = $("create-channels");
    if (!container) return;
    container.innerHTML = "";
    for (const group of [channels.social.slice(0, 6), channels.private]) {
      for (const ch of group) {
        const label = document.createElement("label");
        label.className = "channel-chip";
        label.innerHTML = `<input type="checkbox" name="create-ch" value="${ch.id}" ${ch.id === "x" || ch.id === "email" ? "checked" : ""}> ${ch.name}`;
        container.appendChild(label);
      }
    }
  }

  async function loadChannels() {
    channels = await api("/place/channels");
    renderCreateChannels();
  }

  async function loadHarnessInbox() {
    const list = $("harness-inbox-list");
    if (!list) return;
    try {
      const data = await api("/ops/connectivity/harness-inbox");
      list.innerHTML = "";
      const items = data.items || [];
      if (!items.length) {
        const li = document.createElement("li");
        li.className = "bundle-item placeholder";
        li.textContent = data.note || "No pending Harness HITL missions.";
        list.appendChild(li);
        return;
      }
      for (const item of items) {
        const li = document.createElement("li");
        li.className = "bundle-item";
        li.innerHTML = `<strong>${item.mission_id?.slice(0, 8) || "—"}</strong> · ${item.intent || item.status}<br><small>HITL: ${(item.hitl_required || []).join(", ") || "—"}</small>`;
        list.appendChild(li);
      }
    } catch (e) {
      list.innerHTML = `<li class="bundle-item placeholder">${e.message}</li>`;
    }
  }

  async function loadAdapterStatus() {
    const status = await api("/place/adapters/status");
    $("placement-mode").textContent = status.placement_mode || "stub";
    const badges = $("adapter-badges");
    if (!badges) return;
    badges.innerHTML = "";
    for (const [id, info] of Object.entries(status.channels || {})) {
      if (!info.live_capable) continue;
      const span = document.createElement("span");
      span.className = `channel-chip adapter-${info.mode}`;
      span.textContent = `${id}: ${info.mode}${info.configured ? "" : " (no creds)"}`;
      badges.appendChild(span);
    }
  }

  document.addEventListener("DOMContentLoaded", async () => {
    if (!API) {
      showError("API not configured.");
      return;
    }
    try {
      await loadChannels();
      await loadAdapterStatus();
      await loadHarnessInbox();
      await loadBundles();
      await loadFanJobs();
    } catch (e) {
      showError(e.message);
    }

    $("refresh-harness-inbox")?.addEventListener("click", () => loadHarnessInbox());
    $("refresh-fan-jobs")?.addEventListener("click", () => loadFanJobs().catch((e) => showError(e.message)));
    $("load-more-fan-jobs")?.addEventListener("click", () => loadFanJobs(true).catch((e) => showError(e.message)));
    $("feature-fan-job")?.addEventListener("click", () => featureFanJob());
    $("status-filter")?.addEventListener("change", () => loadBundles().catch((e) => showError(e.message)));
    $("refresh-bundles")?.addEventListener("click", () => loadBundles().catch((e) => showError(e.message)));

    $("save-btn")?.addEventListener("click", async () => {
      if (!selectedId) return;
      try {
        const edits = collectEdits();
        await api(`/place/bundles/${selectedId}`, { method: "PATCH", body: JSON.stringify(edits) });
        showSuccess("Bundle saved.");
        await loadBundles();
        await selectBundle(selectedId);
      } catch (e) {
        showError(e.message);
      }
    });

    $("approve-btn")?.addEventListener("click", async () => {
      if (!selectedId) return;
      const bundleId = selectedId;
      const retry = currentBundle && isRetry(currentBundle);
      const msg = retry
        ? "Retry push for failed channels?"
        : "Approve & Push this bundle to all selected channels?";
      if (!confirm(msg)) return;
      try {
        if (!retry) {
          const edits = collectEdits();
          await api(`/place/bundles/${bundleId}`, { method: "PATCH", body: JSON.stringify(edits) });
        }
        const priorResults = retry ? { ...(currentBundle?.placement_results || {}) } : null;
        const result = await api(`/place/bundles/${bundleId}/approve`, { method: "POST" });
        let final = result;
        currentBundle = final;
        renderPlacementResults(final, { placingNote: "committed · placing…" });
        if (needsPlacementPoll(final, priorResults)) {
          if (final.placement_workflow_execution_arn) {
            showSuccess("Placement workflow started — waiting for channel results…");
          } else {
            showSuccess(retry ? "Retry in progress…" : "Placement in progress…");
          }
          final = await pollBundlePlacement(bundleId, {
            priorResults,
            onUpdate: (bundle, attempt, max) => {
              currentBundle = bundle;
              renderPlacementResults(bundle, {
                placingNote: placementPlacingNote(bundle, attempt, max),
              });
            },
          });
          currentBundle = final;
        }
        const summary = placementSummary(final.placement_results);
        const stillPending = pendingChannels(final);
        if (stillPending.length && final.status !== "placed") {
          showSuccess(
            `Placement still running (${stillPending.join(", ")} pending). Refresh or wait — results update automatically.`
          );
        } else if (summary.dry > 0 && summary.live === 0) {
          showSuccess(
            `Dry-run only (${summary.dry} channel${summary.dry === 1 ? "" : "s"}). ` +
              "Set PLACEMENT_MODE=live on API to publish."
          );
        } else if (summary.errors > 0) {
          showSuccess(
            `Placed ${summary.live} live · ${summary.errors} error${summary.errors === 1 ? "" : "s"}. See results.`
          );
        } else {
          showSuccess(`Live placement on ${summary.live || summary.channels} channel(s).`);
        }
        if ($("status-filter")?.value === "pending_review") {
          $("status-filter").value = "placed";
        }
        await loadBundles({ keepSelection: true });
        await selectBundle(bundleId);
      } catch (e) {
        showError(e.message);
      }
    });

    $("reject-btn")?.addEventListener("click", async () => {
      if (!selectedId) return;
      const reason = prompt("Rejection reason:");
      if (!reason?.trim()) return;
      try {
        await api(`/place/bundles/${selectedId}/reject`, {
          method: "POST",
          body: JSON.stringify({ reason: reason.trim() }),
        });
        showSuccess("Bundle rejected.");
        await loadBundles();
        await selectBundle(selectedId);
      } catch (e) {
        showError(e.message);
      }
    });

    $("create-bundle-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const caption = $("default-caption")?.value?.trim() || "";
      const social = [];
      const privateCh = [];
      const captions = {};
      document.querySelectorAll('input[name="create-ch"]:checked').forEach((input) => {
        const id = input.value;
        const ch = [...channels.social, ...channels.private].find((c) => c.id === id);
        if (ch?.kind === "private") privateCh.push(id);
        else social.push(id);
        if (caption) captions[id] = caption;
      });
      try {
        const created = await api("/place/bundles", {
          method: "POST",
          body: JSON.stringify({ social_channels: social, private_channels: privateCh, captions }),
        });
        showSuccess("Bundle created.");
        $("status-filter").value = "pending_review";
        await loadBundles();
        await selectBundle(created.bundle_id);
      } catch (err) {
        showError(err.message);
      }
    });
  });
})();