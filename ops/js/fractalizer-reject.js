/**
 * Shared fractalizer reject modal — structured + NLP + correction intent preview.
 */
(function (global) {
  const POV_OPTIONS = ["ludic", "audience", "scene", "directorial", "all"];

  function parseStructuredFromForm(root) {
    const pov = root.querySelector("[data-fractalizer-pov]")?.value || "";
    const correctionType = root.querySelector("[data-fractalizer-correction-type]")?.value || "";
    const subject = (root.querySelector("[data-fractalizer-subject]")?.value || "").trim();
    if (!pov && !correctionType && !subject) return null;
    return {
      correction_type: correctionType || "demote",
      targets: {
        ...(pov ? { pov } : {}),
        ...(subject ? { subject } : {}),
      },
    };
  }

  function renderIntentPreview(container, payload) {
    if (!container) return;
    const intent = payload?.correction_intent;
    const policy = payload?.correction_policy;
    const preview = payload?.counterfactual_preview;
    if (!intent && !policy) {
      container.hidden = true;
      return;
    }
    container.hidden = false;
    const lines = [];
    if (intent?.pov) lines.push(`POV: ${intent.pov}`);
    if (intent?.confidence != null) lines.push(`Confidence: ${intent.confidence}`);
    if (policy?.blast_radius_entity_ids?.length) {
      lines.push(`Blast radius: ${policy.blast_radius_entity_ids.length} scene(s)`);
    }
    if (preview?.all != null) lines.push(`Counterfactual (all POVs): ${preview.all}`);
    container.textContent = lines.join(" · ") || "Intent compiled.";
  }

  async function submitFractalizerReject(api, body) {
    return api("/ops/film/reject", {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  function buildRejectBody({
    slot,
    entityId,
    artifactType,
    reason,
    structured,
    agentRunId,
  }) {
    const body = {
      slot: slot || "rank.hitl",
      entity_id: entityId,
      artifact_type: artifactType || "hero_candidate",
      reason: reason || "",
    };
    if (structured) body.structured = structured;
    if (agentRunId) body.agent_run_id = agentRunId;
    return body;
  }

  global.MALIBU_FRACTALIZER_REJECT = {
    POV_OPTIONS,
    parseStructuredFromForm,
    renderIntentPreview,
    submitFractalizerReject,
    buildRejectBody,
  };
})(typeof window !== "undefined" ? window : globalThis);