(function () {
  const STEPS = ["source", "pick", "trim", "output", "create"];
  const GUIDED_STEPS = ["style", "scope", "create"];
  const STORAGE_KEY = "maliburoad_studio_mobile_step";
  const GUIDED_STORAGE_KEY = "maliburoad_studio_guided_step";
  const STEP_LABELS = {
    source: "Source",
    pick: "Pick",
    trim: "Trim",
    output: "Style & output",
    create: "Create",
  };
  const GUIDED_STEP_LABELS = {
    style: "Pick style",
    scope: "Pick scope",
    create: "Create",
  };
  const MQ = window.matchMedia("(max-width: 640px)");

  let currentStep = "source";
  let guidedStep = "style";
  let inAdvanced = false;
  let inGuided = false;
  let hooks = {};
  let guidedHooks = {};
  let ui = {};
  let core = null;
  let resultSheetVisible = false;

  function isMobile() {
    return MQ.matches;
  }

  function stepIndex(step) {
    return STEPS.indexOf(step);
  }

  function persistStep(step) {
    try {
      sessionStorage.setItem(STORAGE_KEY, step);
    } catch {
      /* ignore */
    }
  }

  function loadStep() {
    try {
      const saved = sessionStorage.getItem(STORAGE_KEY);
      if (STEPS.includes(saved)) return saved;
    } catch {
      /* ignore */
    }
    return "source";
  }

  function shouldSkipTrim() {
    const type = hooks.getCustomSourceType?.() || "still";
    return type === "still" || type === "onesheet";
  }

  function nextStep(from) {
    let next = STEPS[stepIndex(from) + 1];
    if (next === "trim" && shouldSkipTrim()) next = "output";
    return next || null;
  }

  function prevStep(from) {
    let prev = STEPS[stepIndex(from) - 1];
    if (prev === "trim" && shouldSkipTrim()) prev = "pick";
    return prev || null;
  }

  function isQuickMode() {
    if (ui.guidedPanel && !ui.guidedPanel.hidden) return false;
    if (ui.customPanel) return ui.customPanel.hidden;
    return core?.modeQuick?.classList.contains("active") ?? true;
  }

  function isGuidedMode() {
    return Boolean(ui.guidedPanel && !ui.guidedPanel.hidden);
  }

  function guidedStepIndex(step) {
    return GUIDED_STEPS.indexOf(step);
  }

  function persistGuidedStep(step) {
    try {
      sessionStorage.setItem(GUIDED_STORAGE_KEY, step);
    } catch {
      /* ignore */
    }
  }

  function loadGuidedStep() {
    try {
      const saved = sessionStorage.getItem(GUIDED_STORAGE_KEY);
      if (GUIDED_STEPS.includes(saved)) return saved;
    } catch {
      /* ignore */
    }
    return "style";
  }

  function setBarVisible(visible) {
    if (!ui.actionBar) return;
    ui.actionBar.hidden = !visible;
    document.body.classList.toggle("studio-action-bar-visible", visible && isMobile());
  }

  function syncQuickStatus() {
    const source = isQuickMode() ? core?.quickStatus : core?.customStatus;
    if (ui.actionStatus) ui.actionStatus.textContent = source?.textContent || "";
  }

  function updateWizardChrome() {
    const showAdvancedWizard = isMobile() && inAdvanced;
    const showGuidedWizard = isMobile() && inGuided;

    if (showGuidedWizard) {
      const idx = guidedStepIndex(guidedStep);
      if (ui.guidedStepHeader) ui.guidedStepHeader.hidden = false;
      if (ui.stepHeader) ui.stepHeader.hidden = true;
      if (ui.guidedStepBack) ui.guidedStepBack.hidden = true;
      if (ui.actionBack) ui.actionBack.hidden = idx === 0;
      if (ui.actionPrimary) {
        ui.actionPrimary.textContent = guidedStep === "create" ? "Create" : "Next";
      }
      if (ui.guidedPanel) {
        ui.guidedPanel.dataset.mobileWizard = "on";
        ui.guidedPanel.dataset.guidedStep = guidedStep;
      }
      if (ui.customPanel) {
        ui.customPanel.dataset.mobileWizard = "off";
        delete ui.customPanel.dataset.mobileStep;
      }
      return;
    }

    if (ui.guidedStepHeader) ui.guidedStepHeader.hidden = true;
    if (ui.guidedPanel) {
      ui.guidedPanel.dataset.mobileWizard = "off";
      delete ui.guidedPanel.dataset.guidedStep;
    }

    const idx = stepIndex(currentStep);
    const showWizard = showAdvancedWizard;

    if (ui.stepHeader) ui.stepHeader.hidden = !showWizard;
    if (ui.stepLabel) {
      ui.stepLabel.textContent = `${idx + 1}/${STEPS.length} ${STEP_LABELS[currentStep]}`;
      ui.stepLabel.setAttribute("aria-current", "step");
    }
    if (ui.stepBack) ui.stepBack.hidden = idx === 0;
    if (ui.actionBack) ui.actionBack.hidden = !showWizard || idx === 0;
    if (ui.actionPrimary) {
      ui.actionPrimary.textContent = currentStep === "create" ? "Create" : "Next";
    }

    if (ui.customPanel) {
      ui.customPanel.dataset.mobileWizard = showWizard ? "on" : "off";
      if (showWizard) ui.customPanel.dataset.mobileStep = currentStep;
      else delete ui.customPanel.dataset.mobileStep;
    }
  }

  function applyStepVisibility() {
    if (!ui.customPanel || ui.customPanel.dataset.mobileWizard !== "on") return;

    const step = currentStep;
    const sourceType = hooks.getCustomSourceType?.() || "still";
    const isScene = sourceType === "scene";

    if (ui.sourceTabs) ui.sourceTabs.hidden = step !== "source";

    if (ui.movieBrowse) {
      ui.movieBrowse.hidden = step !== "pick" || !isScene;
    }
    if (ui.galleryWrap) ui.galleryWrap.hidden = step !== "pick";

    if (ui.timelinePanel) {
      if (step === "trim" && !shouldSkipTrim()) {
        ui.timelinePanel.hidden = false;
        hooks.onTrimStepActive?.();
      } else {
        ui.timelinePanel.hidden = true;
      }
    }

    if (ui.customForm) {
      const showForm = step === "output" || step === "create";
      ui.customForm.hidden = !showForm;

      ui.customForm.querySelectorAll(".studio-field").forEach((field) => {
        if (step === "create") {
          field.hidden = true;
        } else if (step === "output") {
          field.hidden = field.id === "custom-text-field" ? field.hidden : false;
          hooks.refreshCustomPanel?.();
        } else {
          field.hidden = true;
        }
      });

      const actions = ui.customForm.querySelector(".studio-actions");
      if (actions) actions.hidden = true;

      if (ui.customStatus) {
        ui.customStatus.hidden = step !== "create";
      }
    }

    if (ui.createSummary) ui.createSummary.hidden = step !== "create";

    if (ui.galleryNav && step !== "pick") {
      ui.galleryNav.hidden = true;
    }
  }

  function restoreDesktopVisibility() {
    if (ui.sourceTabs) ui.sourceTabs.hidden = false;
    if (ui.galleryWrap) ui.galleryWrap.hidden = false;
    if (ui.customForm) {
      ui.customForm.hidden = false;
      const actions = ui.customForm.querySelector(".studio-actions");
      if (actions) actions.hidden = false;
    }
    if (ui.createSummary) ui.createSummary.hidden = true;
    if (ui.customStatus) ui.customStatus.hidden = false;
    if (ui.stepHeader) ui.stepHeader.hidden = true;
    if (ui.customPanel) {
      ui.customPanel.dataset.mobileWizard = "off";
      delete ui.customPanel.dataset.mobileStep;
    }
    hooks.refreshCustomPanel?.();
  }

  function grokDurationSummary() {
    const outputMode = document.getElementById("custom-output-mode")?.value;
    const targetField = document.getElementById("custom-grok-target-field");
    const extendField = document.getElementById("custom-grok-extend-field");
    const target = document.getElementById("custom-grok-target");
    const extend = document.getElementById("custom-grok-extend");
    if (outputMode === "animated" && targetField && !targetField.hidden && target) {
      const label = target.selectedOptions?.[0]?.textContent?.trim() || "";
      if (label && !/^match trim/i.test(label)) return ` · ${label}`;
    }
    if (outputMode === "long_remix" && extendField && !extendField.hidden && extend) {
      const val = extend.value;
      const label = extend.selectedOptions?.[0]?.textContent?.trim() || "";
      if (val && val !== "0" && label) return ` · ${label}`;
      if (label) return ` · ${label}`;
    }
    return "";
  }

  function updateCreateSummary() {
    const asset = hooks.getSelectedAsset?.();
    if (!asset || !ui.createSummary) return;

    const assetEl = document.getElementById("mobile-create-summary-asset");
    const outputEl = document.getElementById("mobile-create-summary-output");
    const thumbEl = document.getElementById("mobile-create-summary-thumb");

    if (assetEl) {
      let label = hooks.getAssetLabel?.(asset) || asset.id;
      if (asset.duration_sec) label += ` · ${Math.round(asset.duration_sec)}s`;
      assetEl.textContent = label;
    }

    const outputSelect = document.getElementById("custom-output-mode");
    const outputMode =
      outputSelect?.selectedOptions?.[0]?.textContent?.trim() || outputSelect?.value || "";
    if (outputEl) outputEl.textContent = `${outputMode}${grokDurationSummary()}`;

    if (thumbEl) {
      thumbEl.replaceChildren();
      const cardImg = document.querySelector(".asset-card.active .asset-thumb");
      if (cardImg?.src && !cardImg.classList.contains("asset-thumb--placeholder")) {
        const img = document.createElement("img");
        img.src = cardImg.src;
        img.alt = "";
        thumbEl.appendChild(img);
      }
    }
  }

  function validateStep(step) {
    if (step === "pick") {
      const asset = hooks.getSelectedAsset?.();
      if (hooks.isGalleryLoading?.() && !asset) {
        return "Gallery is still loading — wait a moment.";
      }
      if (!asset) return "Select an asset to continue.";
      if (asset.virtual && asset.source_type !== "film") {
        return "This asset is not available for creation yet.";
      }
      return null;
    }
    if (step === "output") {
      return hooks.validateOutputStep?.() || null;
    }
    return null;
  }

  function scrollWizardToTop() {
    const panel =
      inGuided && ui.guidedPanel
        ? ui.guidedPanel
        : inAdvanced && ui.customPanel
          ? ui.customPanel
          : null;
    const target = panel || document.querySelector(".studio-main") || document.body;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    target.scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" });
  }

  function showStep(stepName) {
    if (!STEPS.includes(stepName)) return;
    currentStep = stepName;
    persistStep(stepName);
    updateWizardChrome();
    applyStepVisibility();
    if (currentStep === "create") updateCreateSummary();
    updateBar();
    scrollWizardToTop();

    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_studio_mobile_step", { step: stepName });
    }
  }

  function onWizardBack() {
    if (ui.actionStatus) ui.actionStatus.textContent = "";
    const prev = prevStep(currentStep);
    if (prev) showStep(prev);
  }

  function onWizardNext() {
    if (currentStep === "create") {
      hooks.submitCustom?.();
      return;
    }

    const err = validateStep(currentStep);
    if (err) {
      if (ui.actionStatus) ui.actionStatus.textContent = err;
      return;
    }
    if (ui.actionStatus) ui.actionStatus.textContent = "";

    const next = nextStep(currentStep);
    if (next) showStep(next);
  }

  function applyGuidedStepVisibility() {
    if (!ui.guidedPanel || ui.guidedPanel.dataset.mobileWizard !== "on") return;
    guidedHooks.setGuidedStep?.(guidedStep);
  }

  function showGuidedStep(stepName) {
    if (!GUIDED_STEPS.includes(stepName)) return;
    guidedStep = stepName;
    persistGuidedStep(stepName);
    updateWizardChrome();
    applyGuidedStepVisibility();
    updateBar();
    scrollWizardToTop();
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_studio_mobile_guided_step", { step: stepName });
    }
  }

  function onGuidedWizardBack() {
    if (ui.guidedStatus) ui.guidedStatus.textContent = "";
    const prev = GUIDED_STEPS[guidedStepIndex(guidedStep) - 1];
    if (prev) showGuidedStep(prev);
  }

  function onGuidedWizardNext() {
    if (guidedStep === "create") {
      guidedHooks.submitGuided?.();
      return;
    }
    const err = guidedHooks.validateGuidedStep?.(guidedStep);
    if (err) {
      if (ui.actionStatus) ui.actionStatus.textContent = err;
      return;
    }
    if (ui.actionStatus) ui.actionStatus.textContent = "";
    const next = GUIDED_STEPS[guidedStepIndex(guidedStep) + 1];
    if (next) showGuidedStep(next);
  }

  function onEnterGuided() {
    if (!isMobile()) {
      guidedHooks.setGuidedStep?.(guidedStep || "style");
      if (ui.guidedStepHeader) ui.guidedStepHeader.hidden = false;
      updateBar();
      return;
    }
    inGuided = true;
    inAdvanced = false;
    guidedStep = loadGuidedStep();
    showGuidedStep(guidedStep);
  }

  function onLeaveGuided() {
    inGuided = false;
    guidedStep = "style";
    persistGuidedStep("style");
    if (ui.guidedPanel) {
      ui.guidedPanel.dataset.mobileWizard = "off";
      delete ui.guidedPanel.dataset.guidedStep;
    }
    if (ui.guidedStepHeader) ui.guidedStepHeader.hidden = true;
    updateBar();
  }

  function onGuidedStepChange() {
    if (!inGuided || !isMobile()) return;
    guidedStep = ui.guidedPanel?.dataset.guidedStep || guidedStep;
    updateWizardChrome();
    updateBar();
  }

  function refreshGuidedBar() {
    if (!inGuided || !isMobile()) return;
    updateBar();
  }

  function onEnterAdvanced() {
    if (!isMobile()) return;
    inAdvanced = true;
    inGuided = false;
    currentStep = loadStep();
    if (currentStep === "trim" && shouldSkipTrim()) currentStep = "output";
    showStep(currentStep);
  }

  function onLeaveAdvanced() {
    inAdvanced = false;
    currentStep = "source";
    persistStep("source");
    restoreDesktopVisibility();
    updateBar();
  }

  function onPickRefresh() {
    if (!inAdvanced || !isMobile()) return;
    applyStepVisibility();
    if (currentStep === "create") updateCreateSummary();
  }

  function onSourceTypeChange() {
    if (!inAdvanced || !isMobile()) return;
    if (currentStep === "trim" && shouldSkipTrim()) showStep("output");
    else applyStepVisibility();
  }

  function syncGuidedStatus() {
    const source = core?.guidedStatus;
    if (ui.actionStatus) ui.actionStatus.textContent = source?.textContent || "";
  }

  function updateBar() {
    if (!isMobile() || resultSheetVisible) {
      setBarVisible(false);
      return;
    }

    if (inGuided && ui.guidedPanel && !ui.guidedPanel.hidden) {
      setBarVisible(true);
      updateWizardChrome();
      if (ui.actionPrimary) {
        if (guidedStep === "create" && core?.guidedCreateBtn) {
          ui.actionPrimary.disabled = core.guidedCreateBtn.disabled;
        } else {
          ui.actionPrimary.disabled = false;
        }
      }
      if (guidedStep === "create") syncGuidedStatus();
      return;
    }

    if (inAdvanced && ui.customPanel && !ui.customPanel.hidden) {
      setBarVisible(true);
      updateWizardChrome();
      if (currentStep === "create") syncQuickStatus();
      return;
    }

    if (isQuickMode()) {
      setBarVisible(true);
      if (ui.actionBack) ui.actionBack.hidden = true;
      if (ui.actionPrimary) ui.actionPrimary.textContent = "Create";
      syncQuickStatus();
      return;
    }

    setBarVisible(false);
  }

  function bindWizardEvents() {
    ui.stepBack?.addEventListener("click", onWizardBack);
    ui.guidedStepBack?.addEventListener("click", onGuidedWizardBack);
    ui.actionBack?.addEventListener("click", () => {
      if (inGuided && ui.guidedPanel && !ui.guidedPanel.hidden) {
        onGuidedWizardBack();
        return;
      }
      onWizardBack();
    });
    ui.actionPrimary?.addEventListener("click", () => {
      if (inGuided && ui.guidedPanel && !ui.guidedPanel.hidden) {
        onGuidedWizardNext();
        return;
      }
      if (inAdvanced && ui.customPanel && !ui.customPanel.hidden) {
        onWizardNext();
        return;
      }
      if (isQuickMode()) {
        core?.quickCreateBtn?.click();
      }
    });

    core?.modeQuick?.addEventListener("click", () => {
      window.setTimeout(updateBar, 0);
    });
    core?.modeGuided?.addEventListener("click", () => {
      window.setTimeout(updateBar, 0);
    });
    core?.modeCustom?.addEventListener("click", () => {
      window.setTimeout(updateBar, 0);
    });

    MQ.addEventListener("change", () => {
      if (inAdvanced && isMobile()) onEnterAdvanced();
      else if (inAdvanced) onLeaveAdvanced();
      else updateBar();
    });

    window.addEventListener("resize", updateBar);

    const statusObserver = new MutationObserver(() => {
      if (inGuided && guidedStep === "create") syncGuidedStatus();
      else if (inAdvanced && currentStep === "create") syncQuickStatus();
      else if (isQuickMode()) syncQuickStatus();
    });
    [core?.quickStatus, core?.customStatus, core?.guidedStatus].forEach((el) => {
      if (el) statusObserver.observe(el, { childList: true, characterData: true, subtree: true });
    });

    document.addEventListener("maliburoad:result-sheet-open", () => {
      resultSheetVisible = true;
      setBarVisible(false);
    });
    document.addEventListener("maliburoad:result-sheet-close", () => {
      resultSheetVisible = false;
      updateBar();
    });
  }

  function init(options = {}) {
    core = options;
    hooks = options.hooks || window.__studioMobileHooks || {};
    guidedHooks = options.guidedHooks || window.__studioGuidedHooks || {};
    ui = {
      customPanel: options.customPanel || document.getElementById("custom-panel"),
      guidedPanel: options.guidedPanel || document.getElementById("guided-panel"),
      guidedStepHeader: document.getElementById("guided-step-header"),
      guidedStepBack: document.getElementById("guided-step-back"),
      guidedStepLabel: document.getElementById("guided-step-label"),
      guidedStatus: options.guidedStatus || document.getElementById("guided-status"),
      stepHeader: document.getElementById("mobile-step-header"),
      stepBack: document.getElementById("mobile-step-back"),
      stepLabel: document.getElementById("mobile-step-label"),
      sourceTabs: document.querySelector("#custom-panel .source-tabs"),
      movieBrowse: document.getElementById("movie-browse"),
      galleryWrap: document.querySelector(".asset-gallery-wrap"),
      timelinePanel: document.getElementById("timeline-panel"),
      customForm: document.getElementById("custom-form"),
      customStatus: options.customStatus || document.getElementById("custom-status"),
      galleryNav: document.getElementById("gallery-nav"),
      createSummary: document.getElementById("mobile-create-summary"),
      actionBar: document.getElementById("studio-action-bar"),
      actionBack: document.getElementById("studio-action-back"),
      actionPrimary: document.getElementById("studio-action-primary"),
      actionStatus: document.getElementById("studio-action-status"),
    };

    bindWizardEvents();
    updateBar();
  }

  window.MalibuStudioMobile = {
    init,
    onEnterAdvanced,
    onLeaveAdvanced,
    onEnterGuided,
    onLeaveGuided,
    onGuidedStepChange,
    refreshGuidedBar,
    onPickRefresh,
    onSourceTypeChange,
    showStep,
    isMobile,
  };
})();