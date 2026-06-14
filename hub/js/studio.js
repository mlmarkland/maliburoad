(function () {
  const cfg = window.MALIBUROAD_CONFIG || {};
  const API = cfg.apiBase || "";

  const els = {
    templateList: document.getElementById("template-list"),
    form: document.getElementById("studio-form"),
    sourceField: document.getElementById("source-field"),
    sceneField: document.getElementById("scene-field"),
    textField: document.getElementById("text-field"),
    sourceId: document.getElementById("source-id"),
    sceneId: document.getElementById("scene-id"),
    styleId: document.getElementById("style-id"),
    aspect: document.getElementById("aspect"),
    userText: document.getElementById("user-text"),
    status: document.getElementById("studio-status"),
    preview: document.getElementById("preview-frame"),
    shareSheet: document.getElementById("share-sheet"),
    shareGrid: document.getElementById("share-grid"),
    createBtn: document.getElementById("create-btn"),
  };

  let catalog = { templates: [] };
  let scenes = [];
  let selectedTemplate = null;
  let pollTimer = null;

  function utmParams() {
    const params = new URLSearchParams(window.location.search);
    return {
      utm_source: params.get("utm_source") || "fan_studio",
      utm_medium: params.get("utm_medium") || "organic",
      utm_campaign: params.get("utm_campaign") || "",
    };
  }

  async function loadCatalog() {
    if (API) {
      const [templatesRes, scenesRes] = await Promise.all([
        fetch(`${API}/fan/templates`),
        fetch(`${API}/fan/scenes`),
      ]);
      catalog = await templatesRes.json();
      const scenesData = await scenesRes.json();
      scenes = scenesData.scenes || [];
      return;
    }
    const [templates, sceneData] = await Promise.all([
      fetch("/data/fan-templates.json").then((r) => r.json()),
      fetch("/data/fan-scenes.json").then((r) => r.json()),
    ]);
    catalog = templates;
    scenes = sceneData.scenes || [];
  }

  function setStatus(message) {
    els.status.textContent = message || "";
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

  function selectTemplate(template) {
    selectedTemplate = template;
    document.querySelectorAll(".template-card").forEach((card) => {
      card.classList.toggle("active", card.dataset.templateId === template.id);
    });

    const hasSources = (template.sources || []).length > 0;
    const needsScene = !!template.requiresScene;
    els.sourceField.hidden = !hasSources;
    els.sceneField.hidden = !needsScene;

    if (hasSources) {
      fillSelect(
        els.sourceId,
        template.sources,
        (s) => s.id,
        (s) => s.name
      );
    }

    if (needsScene) {
      fillSelect(
        els.sceneId,
        scenes,
        (s) => s.id,
        (s) => `${s.title} (${s.duration_sec}s)`
      );
    }

    fillSelect(
      els.styleId,
      template.styles || [],
      (s) => s.id,
      (s) => s.name
    );
    fillSelect(
      els.aspect,
      (template.aspects || ["1:1"]).map((a) => ({ id: a, name: a })),
      (a) => a.id,
      (a) => a.name
    );

    const userTextCfg = template.userText;
    els.textField.hidden = !userTextCfg;
    if (userTextCfg) {
      els.userText.maxLength = userTextCfg.maxLength || 180;
      els.userText.required = !!userTextCfg.required;
      if (!userTextCfg.required) {
        const defaultSource = (template.sources || [])[0];
        els.userText.placeholder =
          defaultSource?.default_quote || "Optional quote or hook…";
      }
    }
  }

  function renderTemplates() {
    els.templateList.innerHTML = "";
    catalog.templates.forEach((template) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "template-card";
      btn.dataset.templateId = template.id;
      btn.innerHTML = `<strong>${template.name}</strong><span>${template.description}</span>`;
      btn.addEventListener("click", () => selectTemplate(template));
      els.templateList.appendChild(btn);
    });
    if (catalog.templates[0]) selectTemplate(catalog.templates[0]);
  }

  function showPreview(url, job) {
    els.preview.innerHTML = `<img src="${url}" alt="Fan creation preview" />`;
    els.shareSheet.classList.add("visible");
    if (window.MalibuShareSheet && job.share_url) {
      window.MalibuShareSheet.renderShareButtons(els.shareGrid, {
        shareUrl: job.share_url,
        previewUrl: url,
        templateName: selectedTemplate?.name,
        templateId: job.template_id,
        jobId: job.fan_job_id,
      });
    }
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_job_complete", {
        template_id: job.template_id,
        segment: job.style_id,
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
          ...utmParams(),
        }),
        keepalive: true,
      }).catch(() => {});
    }
  }

  async function pollJob(jobId) {
    if (!API) {
      setStatus("API not configured — run with deploy or dev:api.");
      return;
    }
    const response = await fetch(`${API}/fan/jobs/${jobId}`);
    const job = await response.json();
    if (job.status === "queued" || job.status === "running") {
      setStatus("Generating your creation…");
      pollTimer = window.setTimeout(() => pollJob(jobId), 2000);
      return;
    }
    if (job.status === "failed") {
      setStatus(job.message || "Generation failed.");
      els.createBtn.disabled = false;
      return;
    }
    setStatus(job.message || "Ready to share.");
    els.createBtn.disabled = false;
    if (job.preview_url) showPreview(job.preview_url, job);
  }

  async function onSubmit(event) {
    event.preventDefault();
    if (!selectedTemplate) return;
    if (!API) {
      setStatus("Connect API to create fan jobs (npm run dev:api).");
      return;
    }

    els.createBtn.disabled = true;
    setStatus("Starting fan job…");
    els.shareSheet.classList.remove("visible");

    const payload = {
      template_id: selectedTemplate.id,
      style_id: els.styleId.value,
      aspect: els.aspect.value,
      ...utmParams(),
    };
    if (!els.sourceField.hidden) payload.source_id = els.sourceId.value;
    if (!els.sceneField.hidden) payload.scene_id = els.sceneId.value;
    if (!els.textField.hidden) payload.user_text = els.userText.value.trim();

    try {
      const response = await fetch(`${API}/fan/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Could not start fan job");
      }
      pollJob(data.fan_job_id);
    } catch (error) {
      setStatus(error.message || "Request failed.");
      els.createBtn.disabled = false;
    }
  }

  document.addEventListener("DOMContentLoaded", async () => {
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_studio_visit");
    }
    if (API) {
      fetch(`${API}/fan/events`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ event_type: "fan_studio_visit", ...utmParams() }),
        keepalive: true,
      }).catch(() => {});
    }
    try {
      await loadCatalog();
      renderTemplates();
      els.form.addEventListener("submit", onSubmit);
    } catch (error) {
      setStatus("Could not load studio catalog.");
    }
  });

  window.addEventListener("beforeunload", () => {
    if (pollTimer) window.clearTimeout(pollTimer);
  });
})();