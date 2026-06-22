(function () {
  let deps = null;

  function $() {
    return deps?.$?.apply(null, arguments);
  }

  function renderCandidates() {
    const wrap = $("character-candidates");
    if (!wrap) return;
    wrap.innerHTML = "";
    const sheet = deps.getSheet();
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
    const selectedId = deps.getSelectedId();
    if (!selectedId || !candidate?.source_key) return;
    try {
      const sheet = await deps.api(`/ops/catalog/characters/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({
          action: "assign_anchor",
          slot_id: slotId,
          source_key: candidate.source_key,
          scene_id: candidate.scene_id,
          timecode: candidate.timecode,
        }),
      });
      deps.setSheet(sheet);
      await deps.refreshList();
      deps.renderTierGrid("character-tier-a-grid", "A");
      renderCandidates();
      deps.showSuccess(`Anchor assigned from mining candidate: ${slotId}`);
    } catch (err) {
      deps.showError(err.message || String(err));
    }
  }

  async function linkScenes() {
    const selectedId = deps.getSelectedId();
    if (!selectedId) return;
    const raw = $("character-source-scenes")?.value || "";
    const scenes = raw.split(",").map((s) => s.trim()).filter(Boolean);
    try {
      const sheet = await deps.api(`/ops/catalog/characters/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({ action: "link_scenes", source_scenes: scenes }),
      });
      deps.setSheet(sheet);
      await deps.refreshList();
      deps.showSuccess(`Linked ${scenes.length} scene(s)`);
    } catch (err) {
      deps.showError(err.message || String(err));
    }
  }

  function updateTierBActionButtons() {
    const genB = $("character-generate-b");
    const approveB = $("character-approve-b");
    const sheet = deps.getSheet();
    const anchorsComplete = !!sheet?.character?.anchors_complete;
    if (genB) genB.disabled = !anchorsComplete;
    if (approveB) {
      const tierB = deps.tierSlots("B");
      const allPendingWithKey = tierB.length > 0 && tierB.every((s) => s.status === "synthetic_pending" && s.view?.source_key);
      approveB.disabled = !allPendingWithKey;
    }
  }

  async function generateTierB() {
    const selectedId = deps.getSelectedId();
    if (!selectedId) return;
    try {
      const data = await deps.api(`/ops/catalog/characters/${selectedId}/generate-synthetics`, {
        method: "POST",
        body: JSON.stringify({ tier: "B" }),
      });
      deps.setSheet(data.sheet || (await deps.api(`/ops/catalog/characters/${selectedId}`)));
      deps.renderTierGrid("character-tier-b-grid", "B");
      updateTierBActionButtons();
      deps.showSuccess(`Queued ${data.queued_count} Tier B synthetic slot(s) — run character-ref-synth.mjs`);
    } catch (err) {
      deps.showError(err.message || String(err));
    }
  }

  async function approveTierB() {
    const selectedId = deps.getSelectedId();
    if (!selectedId) return;
    try {
      const sheet = await deps.api(`/ops/catalog/characters/${selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({ action: "approve_synthetic_tier", tier: "B" }),
      });
      deps.setSheet(sheet);
      deps.renderTierGrid("character-tier-b-grid", "B");
      updateTierBActionButtons();
      deps.showSuccess("Tier B synthetic batch approved");
    } catch (err) {
      deps.showError(err.message || String(err));
    }
  }

  function bindEvents() {
    $("character-link-scenes")?.addEventListener("click", () => void linkScenes().catch((e) => deps.showError(e.message)));
    $("character-generate-b")?.addEventListener("click", () => void generateTierB().catch((e) => deps.showError(e.message)));
    $("character-approve-b")?.addEventListener("click", () => void approveTierB().catch((e) => deps.showError(e.message)));
  }

  window.MalibuOpsCharactersMining = {
    init(nextDeps) {
      deps = nextDeps;
      bindEvents();
    },
    renderCandidates,
    updateTierBActionButtons,
  };
})();