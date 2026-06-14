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

  function buildWatchUrl(platform) {
    const utm = getUtmParams();
    const qs = new URLSearchParams({
      platform,
      ...utm,
    });
    return `${API}/r/watch?${qs.toString()}`;
  }

  function wireWatchButtons() {
    document.querySelectorAll("[data-watch]").forEach((el) => {
      el.addEventListener("click", (e) => {
        const platform = el.dataset.watch || "tubi";
        if (window.maliburoadTrack) {
          window.maliburoadTrack(
            platform === "amazon" ? "platform_click_amazon" : "platform_click_tubi",
            { platform }
          );
        }
        if (API) {
          e.preventDefault();
          window.location.href = buildWatchUrl(platform);
        }
      });
    });
  }

  document.addEventListener("DOMContentLoaded", wireWatchButtons);
})();