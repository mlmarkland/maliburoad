(function () {
  const cfg = window.MALIBUROAD_CONFIG || {};
  const API = cfg.apiBase || "";

  function getUtmParams() {
    const params = new URLSearchParams(window.location.search);
    return {
      utm_source: params.get("utm_source") || "organic",
      utm_medium: params.get("utm_medium") || "organic",
      utm_campaign: params.get("utm_campaign") || "",
      utm_content: params.get("utm_content") || "",
    };
  }

  function track(eventType, extra) {
    const payload = {
      event_type: eventType,
      page: window.location.pathname,
      referrer: document.referrer || null,
      ...getUtmParams(),
      ...extra,
    };

    if (!API) return;

    fetch(`${API}/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      keepalive: true,
    }).catch(() => {});
  }

  window.maliburoadTrack = track;

  document.addEventListener("DOMContentLoaded", () => {
    track("hub_visit");
  });
})();