(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = cfg.apiBase || "";

  const $ = (id) => document.getElementById(id);

  let channels = { social: [], private: [] };
  let bundles = [];
  let selectedId = null;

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

  async function api(path, options = {}) {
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

  function allChannelIds() {
    return [...channels.social, ...channels.private].map((c) => c.id);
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
      li.innerHTML = `
        <button type="button" data-id="${bundle.bundle_id}">
          <span class="status-pill ${bundle.status}">${bundle.status}</span>
          <code>${bundle.bundle_id.slice(0, 8)}…</code>
          <span class="bundle-meta">${channelCount} channels · ${(bundle.created_at || "").slice(0, 10)}</span>
        </button>`;
      li.querySelector("button").addEventListener("click", () => selectBundle(bundle.bundle_id));
      list.appendChild(li);
    }
  }

  function renderChannelEditor(bundle) {
    const box = $("channel-checkboxes");
    const captions = $("caption-fields");
    if (!box || !captions) return;
    box.innerHTML = "";
    captions.innerHTML = "";

    const selected = new Set([...(bundle.social_channels || []), ...(bundle.private_channels || [])]);

    for (const ch of [...channels.social, ...channels.private]) {
      const label = document.createElement("label");
      label.className = "channel-chip";
      const checked = selected.has(ch.id) ? "checked" : "";
      label.innerHTML = `<input type="checkbox" data-channel="${ch.id}" data-kind="${ch.kind}" ${checked}> ${ch.name}`;
      box.appendChild(label);

      const capLabel = document.createElement("label");
      capLabel.className = "caption-field";
      capLabel.innerHTML = `Caption — ${ch.name}<textarea data-caption="${ch.id}" rows="2">${bundle.captions?.[ch.id] || ""}</textarea>`;
      captions.appendChild(capLabel);
    }
  }

  function collectEdits() {
    const social = [];
    const privateCh = [];
    const captions = {};
    document.querySelectorAll("#channel-checkboxes input[data-channel]").forEach((input) => {
      if (!input.checked) return;
      if (input.dataset.kind === "private") privateCh.push(input.dataset.channel);
      else social.push(input.dataset.channel);
    });
    document.querySelectorAll("#caption-fields textarea[data-caption]").forEach((ta) => {
      if (ta.value.trim()) captions[ta.dataset.caption] = ta.value.trim();
    });
    return { social_channels: social, private_channels: privateCh, captions };
  }

  async function selectBundle(bundleId) {
    selectedId = bundleId;
    renderBundleList();
    try {
      const bundle = await api(`/place/bundles/${bundleId}`);
      $("no-selection").hidden = true;
      $("detail-panel").hidden = false;
      $("detail-id").textContent = bundle.bundle_id;
      $("detail-status").textContent = bundle.status;
      $("detail-created").textContent = (bundle.created_at || "").replace("T", " ").slice(0, 19);
      $("detail-jobs").textContent = (bundle.creative_job_ids || []).join(", ") || "—";

      renderChannelEditor(bundle);

      const hasPlacementErrors = Object.values(bundle.placement_results || {}).some(
        (value) => typeof value === "string" && value.includes(":error:")
      );
      const canRetry = bundle.status === "committed" && (
        !bundle.placement_results || !Object.keys(bundle.placement_results).length || hasPlacementErrors
      );
      const editable = bundle.status === "pending_review" || bundle.status === "draft" || canRetry;
      $("review-actions").hidden = !editable;
      const approveBtn = $("approve-btn");
      if (approveBtn) {
        approveBtn.textContent = canRetry ? "Retry Push" : "Approve & Push";
      }
      $("placement-results").hidden = !bundle.placement_results || !Object.keys(bundle.placement_results).length;
      $("results-pre").textContent = JSON.stringify(bundle.placement_results || {}, null, 2);
      $("rejection-block").hidden = bundle.status !== "rejected";
      $("rejection-text").textContent = bundle.rejection_reason || "";
    } catch (e) {
      showError(e.message);
    }
  }

  async function loadBundles() {
    const status = $("status-filter")?.value || "";
    const qs = status ? `?status=${encodeURIComponent(status)}&limit=50` : "?limit=50";
    const data = await api(`/place/bundles${qs}`);
    bundles = data.bundles || [];
    renderBundleList();
    if (selectedId && !bundles.find((b) => b.bundle_id === selectedId)) {
      selectedId = null;
      $("no-selection").hidden = false;
      $("detail-panel").hidden = true;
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
    $("refresh-harness-inbox")?.addEventListener("click", () => loadHarnessInbox());
    } catch (e) {
      showError(e.message);
    }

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
      if (!confirm("Approve & Push this bundle to all selected channels?")) return;
      try {
        const edits = collectEdits();
        await api(`/place/bundles/${selectedId}`, { method: "PATCH", body: JSON.stringify(edits) });
        const result = await api(`/place/bundles/${selectedId}/approve`, { method: "POST" });
        showSuccess(`Placed to ${Object.keys(result.placement_results || {}).length} channels.`);
        await loadBundles();
        await selectBundle(selectedId);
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