(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = cfg.apiBase || "";
  const $ = (id) => document.getElementById(id);

  let characters = [];
  let selectedId = null;
  let sheet = null;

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

  function statusBadge(status) {
    const cls = status === "live" ? "status-pill approved" : status === "anchors_complete" ? "status-pill pending" : "status-pill draft";
    return `<span class="${cls}">${status || "draft"}</span>`;
  }

  function renderList() {
    const list = $("character-list");
    if (!list) return;
    list.innerHTML = "";
    if (!characters.length) {
      list.innerHTML = '<li class="placeholder">No characters — bootstrap from catalog scene metadata.</li>';
      return;
    }
    for (const row of characters) {
      const li = document.createElement("li");
      li.className = "bundle-item" + (row.id === selectedId ? " selected" : "");
      const actor = row.actor_name ? `<span class="placeholder">${row.actor_name}</span>` : "";
      const scenes = (row.source_scenes || []).length;
      li.innerHTML = `
        <button type="button" class="bundle-link" data-id="${row.id}">
          <strong>${row.display_name || row.id}</strong>
          ${actor}
          ${statusBadge(row.status)}
          <span class="placeholder">${row.anchors_approved_count}/${row.tier_a_required} Tier A · ${scenes} scenes</span>
        </button>`;
      li.querySelector("button").addEventListener("click", () => selectCharacter(row.id));
      list.appendChild(li);
    }
  }

  function tierSlots(tier) {
    return (sheet?.slots || []).filter((s) => s.tier === tier);
  }

  function renderTierGrid(gridId, tier) {
    const grid = $(gridId);
    if (!grid) return;
    grid.innerHTML = "";
    if (!sheet) {
      grid.innerHTML = '<p class="placeholder">Select a character.</p>';
      return;
    }
    for (const slot of tierSlots(tier)) {
      const cell = document.createElement("div");
      cell.className = "char-ref-cell";
      const view = slot.view;
      const status = slot.status || "empty";
      const source = view?.source_key ? `<code>${view.source_key.split("/").pop()}</code>` : "—";
      cell.innerHTML = `
        <div class="char-ref-cell-head">
          <strong>${slot.label || slot.slot_id}</strong>
          <span class="placeholder">${status}</span>
        </div>
        <div class="char-ref-thumb">${source}</div>
        ${tier === "A" ? `<input type="file" accept="image/jpeg,image/jpg" data-slot="${slot.slot_id}" class="char-ref-upload" ${view?.status === "anchor_approved" ? "disabled" : ""}>` : ""}
      `;
      if (tier === "A") {
        const input = cell.querySelector("input");
        input.addEventListener("change", (ev) => void uploadAnchor(slot.slot_id, ev.target));
      }
      grid.appendChild(cell);
    }
  }

  function renderCandidates() {
    const wrap = $("character-candidates");
    if (!wrap) return;
    wrap.innerHTML = "";
    if (!sheet?.pipeline?.candidates_by_slot) {
      wrap.innerHTML = '<p class="placeholder">No pipeline candidates yet.</p>';
      return;
    }
    const entries = Object.entries(sheet.pipeline.candidates_by_slot);
    if (!entries.length) {
      wrap.innerHTML = '<p class="placeholder">No pipeline candidates yet.</p>';
      return;
    }
    for (const [slotId, candidates] of entries) {
      const block = document.createElement("div");
      block.innerHTML = `<strong>${slotId}</strong>`;
      for (const cand of candidates.slice(0, 3)) {
        const row = document.createElement("div");
        row.className = "char-ref-candidate";
        row.innerHTML = `
          <div class="char-ref-candidate-meta">score ${cand.score ?? "—"} · ${cand.scene_id || "—"} @ ${cand.timecode || "—"}</div>
          <code>${(cand.source_key || "").split("/").pop() || "—"}</code>
          <button type="button" class="btn btn-ghost btn-sm" data-use-candidate>Use this</button>
        `;
        row.querySelector("button").addEventListener("click", () => void useCandidate(slotId, cand));
        block.appendChild(row);
      }
      wrap.appendChild(block);
    }
  }

  async function useCandidate(slotId, candidate) {
    if (!selectedId || !candidate?.source_key) return;
    try {
      sheet = await api(`/ops/catalog/characters/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({
          action: "assign_anchor",
          slot_id: slotId,
          source_key: candidate.source_key,
          scene_id: candidate.scene_id,
          timecode: candidate.timecode,
        }),
      });
      await refreshList();
      renderTierGrid("character-tier-a-grid", "A");
      renderCandidates();
      showSuccess(`Anchor assigned from mining candidate: ${slotId}`);
    } catch (err) {
      showError(err.message || String(err));
    }
  }

  async function linkScenes() {
    if (!selectedId) return;
    const raw = $("character-source-scenes")?.value || "";
    const scenes = raw.split(",").map((s) => s.trim()).filter(Boolean);
    try {
      sheet = await api(`/ops/catalog/characters/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({ action: "link_scenes", source_scenes: scenes }),
      });
      await refreshList();
      showSuccess(`Linked ${scenes.length} scene(s)`);
    } catch (err) {
      showError(err.message || String(err));
    }
  }

  async function uploadAnchor(slotId, input) {
    const file = input.files && input.files[0];
    if (!file || !selectedId) return;
    try {
      const presign = await api(`/ops/catalog/characters/${selectedId}/presign-upload`, {
        method: "POST",
        body: JSON.stringify({ slot_id: slotId, content_type: file.type || "image/jpeg" }),
      });
      const put = await fetch(presign.upload_url, {
        method: "PUT",
        headers: { "Content-Type": presign.content_type },
        body: file,
      });
      if (!put.ok) throw new Error(`S3 upload failed (${put.status})`);
      sheet = await api(`/ops/catalog/characters/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({
          action: "assign_anchor",
          slot_id: slotId,
          source_key: presign.source_key,
        }),
      });
      await refreshList();
      renderTierGrid("character-tier-a-grid", "A");
      showSuccess(`Anchor saved for ${slotId}`);
    } catch (err) {
      showError(err.message || String(err));
    } finally {
      input.value = "";
    }
  }

  function updateActionButtons() {
    const publishBtn = $("character-publish");
    if (publishBtn) {
      publishBtn.disabled = sheet?.character?.status === "live" || sheet?.anchors_approved_count < sheet?.prove_required_slots?.length;
    }
    const genB = $("character-generate-b");
    const approveB = $("character-approve-b");
    const anchorsComplete = !!sheet?.character?.anchors_complete;
    if (genB) genB.disabled = !anchorsComplete;
    if (approveB) {
      const tierB = tierSlots("B");
      const allPendingWithKey = tierB.length > 0 && tierB.every((s) => s.status === "synthetic_pending" && s.view?.source_key);
      approveB.disabled = !allPendingWithKey;
    }
  }

  async function selectCharacter(id) {
    selectedId = id;
    $("no-character").hidden = true;
    $("character-form").hidden = false;
    sheet = await api(`/ops/catalog/characters/${id}`);
    const scenesInput = $("character-source-scenes");
    if (scenesInput) scenesInput.value = (sheet.character.source_scenes || []).join(", ");
    renderList();
    renderTierGrid("character-tier-a-grid", "A");
    renderTierGrid("character-tier-b-grid", "B");
    renderCandidates();
    updateActionButtons();
    const summary = $("character-sheet-summary");
    if (summary) {
      summary.textContent = `${sheet.character.display_name} · ${sheet.anchors_approved_count}/${sheet.prove_required_slots.length} required anchors`;
    }
  }

  async function refreshList() {
    const data = await api("/ops/catalog/characters");
    characters = data.characters || [];
    renderList();
  }

  async function bootstrap() {
    const data = await api("/ops/catalog/characters/bootstrap", { method: "POST" });
    showSuccess(`Bootstrap complete — ${data.created} new, ${data.total} total`);
    characters = data.characters || [];
    renderList();
  }

  async function importBible() {
    const data = await api("/ops/catalog/characters/import-bible?replace=true", { method: "POST" });
    showSuccess(`Cast bible imported — ${data.total} characters (${data.removed || 0} stubs removed)`);
    characters = data.characters || [];
    renderList();
  }

  async function publishCharacter() {
    if (!selectedId) return;
    try {
      sheet = await api(`/ops/catalog/characters/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({ action: "publish_character" }),
      });
      await refreshList();
      renderTierGrid("character-tier-a-grid", "A");
      updateActionButtons();
      showSuccess(`${selectedId} is live`);
    } catch (err) {
      showError(err.message || String(err));
    }
  }

  async function generateTierB() {
    if (!selectedId) return;
    try {
      const data = await api(`/ops/catalog/characters/${selectedId}/generate-synthetics`, {
        method: "POST",
        body: JSON.stringify({ tier: "B" }),
      });
      sheet = data.sheet || (await api(`/ops/catalog/characters/${selectedId}`));
      renderTierGrid("character-tier-b-grid", "B");
      updateActionButtons();
      showSuccess(`Queued ${data.queued_count} Tier B synthetic slot(s) — run character-ref-synth.mjs`);
    } catch (err) {
      showError(err.message || String(err));
    }
  }

  async function approveTierB() {
    if (!selectedId) return;
    try {
      sheet = await api(`/ops/catalog/characters/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({ action: "approve_synthetic_tier", tier: "B" }),
      });
      renderTierGrid("character-tier-b-grid", "B");
      updateActionButtons();
      showSuccess("Tier B synthetic batch approved");
    } catch (err) {
      showError(err.message || String(err));
    }
  }

  window.MalibuOpsCharacters = {
    refresh: refreshList,
    bootstrap,
    importBible,
    publishCharacter,
    selectCharacter,
  };

  document.addEventListener("DOMContentLoaded", () => {
    $("character-import-bible")?.addEventListener("click", () => void importBible().catch((e) => showError(e.message)));
    $("character-bootstrap")?.addEventListener("click", () => void bootstrap());
    $("refresh-characters")?.addEventListener("click", () => void refreshList().catch((e) => showError(e.message)));
    $("character-publish")?.addEventListener("click", () => void publishCharacter());
    $("character-link-scenes")?.addEventListener("click", () => void linkScenes().catch((e) => showError(e.message)));
    $("character-generate-b")?.addEventListener("click", () => void generateTierB().catch((e) => showError(e.message)));
    $("character-approve-b")?.addEventListener("click", () => void approveTierB().catch((e) => showError(e.message)));
  });
})();