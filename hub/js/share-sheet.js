(function () {
  const cfg = window.MALIBUROAD_CONFIG || {};
  const API = cfg.apiBase || "";

  function shareText(templateName) {
    return `I made this ${templateName || "fan art"} for Malibu Road — psychedelic neo-noir. Watch free on Tubi.`;
  }

  function trackShare(channel, extra) {
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_share_click", { segment: channel, ...extra });
    }
    if (!API) return;
    fetch(`${API}/fan/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        event_type: "fan_share_click",
        channel,
        ...extra,
      }),
      keepalive: true,
    }).catch(() => {});
  }

  function openIntent(url, channel, extra) {
    trackShare(channel, extra);
    window.open(url, "_blank", "noopener,noreferrer");
  }

  function shareToX(text, url, extra) {
    const params = new URLSearchParams({ text, url });
    openIntent(`https://twitter.com/intent/tweet?${params}`, "x", extra);
  }

  function shareToWhatsApp(text, url, extra) {
    const body = `${text} ${url}`.trim();
    openIntent(`https://wa.me/?text=${encodeURIComponent(body)}`, "whatsapp", extra);
  }

  function shareToTelegram(text, url, extra) {
    const params = new URLSearchParams({ url, text });
    openIntent(`https://t.me/share/url?${params}`, "telegram", extra);
  }

  function shareToFacebook(url, extra) {
    const params = new URLSearchParams({ u: url });
    openIntent(`https://www.facebook.com/sharer/sharer.php?${params}`, "facebook", extra);
  }

  function shareSms(text, url, extra) {
    trackShare("sms", extra);
    const body = `${text} ${url}`.trim();
    window.location.href = `sms:?&body=${encodeURIComponent(body)}`;
  }

  async function copyLink(url, extra) {
    trackShare("copy", extra);
    try {
      await navigator.clipboard.writeText(url);
      return true;
    } catch {
      return false;
    }
  }

  async function nativeShare({ title, text, url, fileUrl, extra }) {
    trackShare("native", extra);
    const payload = { title, text, url };
    if (navigator.canShare && fileUrl) {
      try {
        const response = await fetch(fileUrl);
        const blob = await response.blob();
        const file = new File([blob], "malibu-road-fan.png", { type: blob.type || "image/png" });
        if (navigator.canShare({ files: [file] })) {
          payload.files = [file];
        }
      } catch {
        /* fall back to link-only share */
      }
    }
    if (navigator.share) {
      await navigator.share(payload);
      return true;
    }
    return false;
  }

  function renderShareButtons(container, { shareUrl, previewUrl, templateName, templateId, jobId }) {
    const text = shareText(templateName);
    const extra = { template_id: templateId, fan_job_id: jobId };
    container.innerHTML = "";

    const buttons = [
      {
        label: "Share…",
        action: () =>
          nativeShare({
            title: "Malibu Road",
            text,
            url: shareUrl,
            fileUrl: previewUrl,
            extra,
          }),
      },
      { label: "X", action: () => shareToX(text, shareUrl, extra) },
      { label: "WhatsApp", action: () => shareToWhatsApp(text, shareUrl, extra) },
      { label: "Telegram", action: () => shareToTelegram(text, shareUrl, extra) },
      { label: "Facebook", action: () => shareToFacebook(shareUrl, extra) },
      { label: "SMS", action: () => shareSms(text, shareUrl, extra) },
      {
        label: "Copy link",
        action: async () => {
          const ok = await copyLink(shareUrl, extra);
          return ok ? "Link copied" : "Copy failed";
        },
      },
    ];

    buttons.forEach((btn) => {
      const el = document.createElement("button");
      el.type = "button";
      el.className = "share-btn";
      el.textContent = btn.label;
      el.addEventListener("click", async () => {
        const result = await btn.action();
        if (typeof result === "string") {
          const status = document.getElementById("studio-status");
          if (status) status.textContent = result;
        }
      });
      container.appendChild(el);
    });
  }

  window.MalibuShareSheet = {
    renderShareButtons,
    shareToX,
    shareToWhatsApp,
    shareSms,
    nativeShare,
  };
})();