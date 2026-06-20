(function () {
  const cfg = window.MALIBUROAD_CONFIG || {};
  const API = cfg.apiBase || "";

  function shareText(templateName) {
    return `I made this ${templateName || "fan art"} for Malibu Road — psychedelic neo-noir. Watch free on Tubi.`;
  }

  function shareStatusEl() {
    const customPanel = document.getElementById("custom-panel");
    const custom = document.getElementById("custom-status");
    const quick = document.getElementById("quick-status");
    if (customPanel && !customPanel.hidden && custom) return custom;
    return quick || custom || null;
  }

  function setShareStatus(message) {
    const el = shareStatusEl();
    if (el) el.textContent = message;
  }

  function isSafePreviewUrl(url) {
    try {
      const parsed = new URL(url);
      if (parsed.protocol !== "https:") return false;
      const host = parsed.hostname.toLowerCase();
      return (
        host.endsWith(".amazonaws.com") ||
        host === "montgomerymarkland.com" ||
        host.endsWith(".montgomerymarkland.com")
      );
    } catch {
      return false;
    }
  }

  function apiDownloadUrl(jobId) {
    if (!API || !jobId) return null;
    return `${API.replace(/\/$/, "")}/fan/jobs/${encodeURIComponent(jobId)}/download`;
  }

  function isSafeDownloadUrl(url) {
    try {
      const parsed = new URL(url);
      if (parsed.protocol !== "https:") return false;
      const host = parsed.hostname.toLowerCase();
      if (host === "api.montgomerymarkland.com") return true;
      return isSafePreviewUrl(url);
    } catch {
      return false;
    }
  }

  function downloadExtension(previewUrl, outputType) {
    const match = String(previewUrl || "").match(/\.(mp4|webm|mov|png|jpe?g|webp|gif)(\?|$)/i);
    if (match) {
      const ext = match[1].toLowerCase();
      return ext === "jpeg" ? "jpg" : ext;
    }
    if (outputType === "video") return "mp4";
    return "png";
  }

  function downloadFilename(jobId, previewUrl, outputType) {
    const ext = downloadExtension(previewUrl, outputType);
    const slug = jobId ? String(jobId).replace(/[^a-zA-Z0-9_-]/g, "") : "fan";
    return `malibu-road-${slug || "fan"}.${ext}`;
  }

  function trackShare(channel, extra) {
    const fanJobId = extra?.fan_job_id;
    if (!fanJobId) return;
    const payload = {
      event_type: "fan_share_click",
      channel,
      fan_job_id: fanJobId,
      template_id: extra.template_id,
      utm_source: extra.utm_source,
      utm_medium: extra.utm_medium,
      utm_campaign: extra.utm_campaign,
    };
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_share_click", { segment: channel, ...payload });
    }
    if (!API) return;
    fetch(`${API}/fan/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      keepalive: true,
    }).catch(() => {});
  }

  function studioUtm(jobId, templateId) {
    const params = new URLSearchParams(window.location.search);
    return {
      utm_source: params.get("utm_source") || "fan_studio",
      utm_medium: params.get("utm_medium") || "post_create",
      utm_campaign: params.get("utm_campaign") || jobId || "",
      utm_content: params.get("utm_content") || templateId || "",
    };
  }

  function buildWatchUrl(platform, { jobId, templateId } = {}) {
    if (!API) return null;
    const utm = studioUtm(jobId, templateId);
    const qs = new URLSearchParams({ platform, ...utm });
    return `${API.replace(/\/$/, "")}/r/watch?${qs.toString()}`;
  }

  function trackWatch(platform, extra) {
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_studio_watch_click", { platform, segment: "fan_studio", ...extra });
      window.maliburoadTrack(
        platform === "amazon" ? "platform_click_amazon" : "platform_click_tubi",
        { platform, segment: "fan_studio", ...extra }
      );
    }
    if (!API) return;
    fetch(`${API}/fan/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        event_type: "fan_studio_watch_click",
        channel: platform,
        ...extra,
      }),
      keepalive: true,
    }).catch(() => {});
  }

  function openWatch(platform, { jobId, templateId, extra }) {
    const url = buildWatchUrl(platform, { jobId, templateId });
    if (!url) {
      setShareStatus("Watch links need the API — try /watch.html");
      return "Watch unavailable";
    }
    trackWatch(platform, extra);
    window.location.href = url;
    return null;
  }

  function trackDownload(extra) {
    if (typeof window.maliburoadTrack === "function") {
      window.maliburoadTrack("fan_download_click", extra);
    }
    if (!API) return;
    fetch(`${API}/fan/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        event_type: "fan_download_click",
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

  async function downloadPreview(previewUrl, { jobId, outputType, extra }) {
    const url = apiDownloadUrl(jobId) || previewUrl;
    if (!url || !isSafeDownloadUrl(url)) {
      setShareStatus("Download unavailable for this preview.");
      return "Download unavailable";
    }
    trackDownload(extra);
    setShareStatus("Downloading…");
    try {
      const response = await fetch(url, { mode: "cors", credentials: "omit" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const blob = await response.blob();
      const disposition = response.headers.get("Content-Disposition") || "";
      const match = disposition.match(/filename="([^"]+)"/i);
      const filename = match?.[1] || downloadFilename(jobId, previewUrl || url, outputType);
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = filename;
      anchor.rel = "noopener";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 5000);
      setShareStatus("Saved — check your Downloads folder.");
      return "Saved";
    } catch {
      setShareStatus("Download failed — try right-click Save on the preview.");
      return "Download failed";
    }
  }

  async function nativeShare({ title, text, url, fileUrl, extra, jobId, outputType }) {
    trackShare("native", extra);
    const payload = { title, text, url };
    if (navigator.canShare && fileUrl && isSafePreviewUrl(fileUrl)) {
      try {
        const response = await fetch(fileUrl);
        const blob = await response.blob();
        const filename = downloadFilename(jobId, fileUrl, outputType);
        const file = new File([blob], filename, { type: blob.type || "application/octet-stream" });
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

  function renderShareButtons(
    container,
    { shareUrl, previewUrl, templateName, templateId, jobId, outputType }
  ) {
    const text = shareText(templateName);
    const extra = { template_id: templateId, fan_job_id: jobId };
    container.replaceChildren();

    const buttons = [];

    if (previewUrl) {
      buttons.push({
        label: "Download",
        primary: true,
        action: () =>
          downloadPreview(previewUrl, {
            jobId,
            outputType,
            extra,
          }),
      });
    }

    buttons.push({
      label: "Watch on Tubi",
      watch: true,
      action: () =>
        openWatch("tubi", {
          jobId,
          templateId,
          extra,
        }),
    });
    buttons.push({
      label: "Rent on Amazon",
      action: () =>
        openWatch("amazon", {
          jobId,
          templateId,
          extra,
        }),
    });

    if (shareUrl) {
      buttons.push({
        label: "Share…",
        action: () =>
          nativeShare({
            title: "Malibu Road",
            text,
            url: shareUrl,
            fileUrl: previewUrl,
            extra,
            jobId,
            outputType,
          }),
      });
      buttons.push({ label: "X", action: () => shareToX(text, shareUrl, extra) });
      buttons.push({ label: "WhatsApp", action: () => shareToWhatsApp(text, shareUrl, extra) });
      buttons.push({ label: "Telegram", action: () => shareToTelegram(text, shareUrl, extra) });
      buttons.push({ label: "Facebook", action: () => shareToFacebook(shareUrl, extra) });
      buttons.push({ label: "SMS", action: () => shareSms(text, shareUrl, extra) });
      buttons.push({
        label: "Copy link",
        action: async () => {
          const ok = await copyLink(shareUrl, extra);
          return ok ? "Link copied" : "Copy failed";
        },
      });
    }

    buttons.forEach((btn) => {
      const el = document.createElement("button");
      el.type = "button";
      el.className = [
        "share-btn",
        btn.primary ? "share-btn--primary" : "",
        btn.watch ? "share-btn--watch" : "",
      ]
        .filter(Boolean)
        .join(" ");
      el.textContent = btn.label;
      el.addEventListener("click", async () => {
        const result = await btn.action();
        if (typeof result === "string") {
          setShareStatus(result);
        }
      });
      container.appendChild(el);
    });
  }

  window.MalibuShareSheet = {
    renderShareButtons,
    downloadPreview,
    shareToX,
    shareToWhatsApp,
    shareSms,
    nativeShare,
  };
})();