(function () {
  const cfg = window.MALIBUROAD_CONFIG || {};
  const MIN_DWELL_SEC = cfg.decoderMinDwellSec || 60;
  const MIN_CHECKLIST = 3;
  const CHECKLIST_TOTAL = 4;

  const state = {
    dwellSec: 0,
    theorySeen: false,
    checked: 0,
    unlocked: false,
    dwellTimer: null,
  };

  function isUnlocked() {
    if (/maliburoad_decoder=(1|true)/.test(document.cookie)) return true;
    try {
      return localStorage.getItem("maliburoad_decoder") === "1";
    } catch {
      return false;
    }
  }

  function setCookie() {
    const secure = location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `maliburoad_decoder=1; max-age=31536000; path=/; SameSite=Lax${secure}`;
    try {
      localStorage.setItem("maliburoad_decoder", "1");
    } catch {
      /* ignore */
    }
  }

  function updateStep(id, done, detail) {
    const el = document.getElementById(id);
    if (!el) return;
    el.classList.toggle("done", done);
    const icon = el.querySelector(".decode-step-icon");
    if (icon) icon.textContent = done ? "✓" : "○";
    const label = el.querySelector(".decode-step-label");
    if (label && detail) label.textContent = detail;
  }

  function updateChecklistCount() {
    const boxes = document.querySelectorAll(".decode-checklist input[type=checkbox]");
    state.checked = Array.from(boxes).filter((b) => b.checked).length;
    updateStep(
      "step-checklist",
      state.checked >= MIN_CHECKLIST,
      `Rewatch checklist (${state.checked}/${CHECKLIST_TOTAL}, need ${MIN_CHECKLIST})`
    );
    refreshUnlockButton();
  }

  function refreshUnlockButton() {
    const btn = document.getElementById("decoder-unlock-btn");
    if (!btn || state.unlocked) return;
    const ready =
      state.dwellSec >= MIN_DWELL_SEC &&
      state.theorySeen &&
      state.checked >= MIN_CHECKLIST;
    btn.disabled = !ready;
  }

  function showUnlockedUi() {
    state.unlocked = true;
    const ritual = document.getElementById("decode-ritual");
    if (ritual) ritual.classList.add("decode-unlocked");

    const btn = document.getElementById("decoder-unlock-btn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Deeper cut unlocked";
    }

    const hint = document.getElementById("decode-hint");
    if (hint) {
      hint.textContent =
        "Spoiler scenes unlocked — pick a remix style in Guided Remix.";
    }

    const studioLink = document.getElementById("decoder-studio-link");
    if (studioLink) {
      studioLink.hidden = false;
      studioLink.href = "/studio.html?decoder=unlocked&tab=guided";
      studioLink.textContent = "Pick a remix style";
    }
  }

  function persistUnlock() {
    if (state.unlocked) return;
    setCookie();
    showUnlockedUi();
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("decoder_unlock");
    }
  }

  function startDwellTimer() {
    if (state.unlocked || state.dwellTimer) return;

    const tick = () => {
      if (document.visibilityState !== "visible") return;
      state.dwellSec += 1;
      const remaining = Math.max(0, MIN_DWELL_SEC - state.dwellSec);
      updateStep(
        "step-dwell",
        state.dwellSec >= MIN_DWELL_SEC,
        remaining
          ? `Stay on this page (${remaining}s remaining)`
          : `Stay on this page (${MIN_DWELL_SEC}s — done)`
      );
      refreshUnlockButton();
    };

    tick();
    state.dwellTimer = window.setInterval(tick, 1000);
  }

  function observeTheoryWall() {
    const grid = document.querySelector(".card-grid");
    if (!grid) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          state.theorySeen = true;
          updateStep("step-theory", true, "Theory wall scrolled into view");
          refreshUnlockButton();
          observer.disconnect();
        }
      },
      { threshold: 0.2 }
    );
    observer.observe(grid);
  }

  function bindChecklist() {
    document.querySelectorAll(".decode-checklist input[type=checkbox]").forEach((box) => {
      box.addEventListener("change", updateChecklistCount);
    });
    updateChecklistCount();
  }

  function bindUnlock() {
    const btn = document.getElementById("decoder-unlock-btn");
    if (!btn) return;
    btn.addEventListener("click", () => {
      if (btn.disabled) return;
      persistUnlock();
    });
  }

  document.addEventListener("visibilitychange", refreshUnlockButton);

  document.addEventListener("DOMContentLoaded", () => {
    if (isUnlocked()) {
      state.unlocked = true;
      state.dwellSec = MIN_DWELL_SEC;
      state.theorySeen = true;
      state.checked = MIN_CHECKLIST;
      updateStep("step-dwell", true, "Already unlocked");
      updateStep("step-theory", true, "Already unlocked");
      updateStep("step-checklist", true, "Already unlocked");
      showUnlockedUi();
      return;
    }

    updateStep("step-dwell", false, `Stay on this page (${MIN_DWELL_SEC}s remaining)`);
    updateStep("step-theory", false, "Scroll to the theory wall");
    updateStep("step-checklist", false, `Rewatch checklist (0/${CHECKLIST_TOTAL}, need ${MIN_CHECKLIST})`);

    bindChecklist();
    bindUnlock();
    observeTheoryWall();
    startDwellTimer();
    refreshUnlockButton();
  });
})();