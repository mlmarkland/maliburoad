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

  document.addEventListener("DOMContentLoaded", initNav);
})();