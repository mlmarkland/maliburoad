(function () {
  const iframe = document.getElementById("trailer-embed");
  const picker = document.getElementById("trailer-lang");
  if (!iframe || !picker) return;

  const cfg = window.MALIBUROAD_CONFIG || {};
  const defaultId = cfg.trailerId || "Q8elsnf8J04";

  function embedUrl(id) {
    return `https://www.youtube.com/embed/${id}?rel=0`;
  }

  function setTrailer(id, label) {
    iframe.src = embedUrl(id);
    iframe.title = label ? `Malibu Road Trailer — ${label}` : "Malibu Road Official Trailer";
    picker.querySelectorAll("[data-trailer-id]").forEach((btn) => {
      const active = btn.dataset.trailerId === id;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
    if (window.maliburoadTrack) {
      window.maliburoadTrack("trailer_play", { video_id: id, language: label || "English" });
    }
  }

  fetch("/data/trailers.json")
    .then((r) => r.json())
    .then((data) => {
      const trailers = data.trailers || [];
      const startId = trailers.some((t) => t.id === defaultId) ? defaultId : data.defaultId;
      picker.innerHTML = trailers
        .map(
          (t) =>
            `<button type="button" class="trailer-lang-btn" data-trailer-id="${t.id}" data-label="${t.label}" aria-pressed="false">${t.label}</button>`
        )
        .join("");

      picker.querySelectorAll("[data-trailer-id]").forEach((btn) => {
        btn.addEventListener("click", () => setTrailer(btn.dataset.trailerId, btn.dataset.label));
      });

      const initial = trailers.find((t) => t.id === startId) || trailers[0];
      if (initial) setTrailer(initial.id, initial.label);
    })
    .catch(() => setTrailer(defaultId, "English"));
})();