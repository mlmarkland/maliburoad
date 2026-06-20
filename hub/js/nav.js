(function () {
  function initNav() {
    const toggle = document.querySelector("[data-nav-toggle]");
    const drawer = document.getElementById("site-nav-drawer");
    const backdrop = document.getElementById("site-nav-backdrop");
    if (!toggle || !drawer) return;

    let lastFocus = null;
    const close = () => {
      drawer.hidden = true;
      if (backdrop) backdrop.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
      document.body.classList.remove("nav-open");
      if (lastFocus) lastFocus.focus();
    };
    const open = () => {
      lastFocus = document.activeElement;
      drawer.hidden = false;
      if (backdrop) backdrop.hidden = false;
      toggle.setAttribute("aria-expanded", "true");
      document.body.classList.add("nav-open");
      drawer.querySelector("a, button")?.focus();
    };

    toggle.addEventListener("click", () =>
      toggle.getAttribute("aria-expanded") === "true" ? close() : open()
    );
    backdrop?.addEventListener("click", close);
    drawer.querySelectorAll("a").forEach((a) => a.addEventListener("click", close));
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !drawer.hidden) close();
    });
  }

  const LOGO_VARIANTS = [
    { lead: "Malibu", accent: "Road" },
    { lead: "Malibu", accent: "Grok" },
    { lead: "Imagine", accent: "Road" },
  ];
  const LOGO_CYCLE_MS = 4200;
  const LOGO_FUTZ_MS = 320;

  function initLogoGlitch() {
    const logo = document.querySelector("a.logo");
    if (!logo) return;

    let lead = logo.querySelector(".logo-lead");
    let accent = logo.querySelector(".logo-accent") || logo.querySelector("span:not(.logo-lead)");
    if (!accent) return;

    if (!lead) {
      const leadText = Array.from(logo.childNodes)
        .filter((node) => node.nodeType === Node.TEXT_NODE)
        .map((node) => node.textContent)
        .join("")
        .trim();
      lead = document.createElement("span");
      lead.className = "logo-lead";
      lead.textContent = leadText || "Malibu";
      logo.textContent = "";
      logo.appendChild(lead);
      logo.appendChild(accent);
    }

    accent.classList.add("logo-accent");
    if (!logo.getAttribute("aria-label")) {
      logo.setAttribute("aria-label", "Malibu Road");
    }

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let index = LOGO_VARIANTS.findIndex(
      (variant) => variant.lead === lead.textContent && variant.accent === accent.textContent
    );
    if (index < 0) index = 0;

    const applyVariant = (variant) => {
      lead.textContent = variant.lead;
      accent.textContent = variant.accent;
    };

    const cycleLogo = () => {
      if (document.hidden) return;
      logo.classList.add("logo--futz");
      window.setTimeout(() => {
        index = (index + 1) % LOGO_VARIANTS.length;
        applyVariant(LOGO_VARIANTS[index]);
        window.setTimeout(() => logo.classList.remove("logo--futz"), LOGO_FUTZ_MS);
      }, reducedMotion ? 0 : LOGO_FUTZ_MS * 0.45);
    };

    let timer = window.setInterval(cycleLogo, LOGO_CYCLE_MS);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) return;
      window.clearInterval(timer);
      timer = window.setInterval(cycleLogo, LOGO_CYCLE_MS);
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initNav();
    initLogoGlitch();
  });
})();