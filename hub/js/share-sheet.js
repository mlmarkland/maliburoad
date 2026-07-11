(function () {
  const cfg = window.MALIBUROAD_CONFIG || {};
  const API = cfg.apiBase || "";

  function shareText(templateName) {
    return `I made this ${templateName || "fan art"} for Malibu Road — psychedelic neo-noir. Watch free on Tubi.`;
  }

  let resultSheetOpen = false;

  function shareStatusEl() {
    if (resultSheetOpen) {
      const sheetStatus = document.getElementById("result-sheet-status");
      if (sheetStatus) return sheetStatus;
    }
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

  async function fetchShareFile({ jobId, previewUrl, outputType }) {
    const url = apiDownloadUrl(jobId) || (isSafePreviewUrl(previewUrl) ? previewUrl : null);
    if (!url) return null;
    const response = await fetch(url, { mode: "cors", credentials: "omit" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const blob = await response.blob();
    const filename = downloadFilename(jobId, previewUrl || url, outputType);
    return new File([blob], filename, { type: blob.type || "application/octet-stream" });
  }

  async function shareToX(text, shareUrl, extra, { jobId, previewUrl, outputType } = {}) {
    trackShare("x", extra);

    try {
      const file = await fetchShareFile({ jobId, previewUrl, outputType });
      if (file && navigator.share && navigator.canShare?.({ files: [file] })) {
        setShareStatus("Opening share sheet…");
        await navigator.share({ text, files: [file] });
        return;
      }

      if (file && file.type.startsWith("image/") && navigator.clipboard?.write) {
        try {
          await navigator.clipboard.write([new ClipboardItem({ [file.type]: file })]);
          const params = new URLSearchParams({ text });
          window.open(`https://twitter.com/intent/tweet?${params}`, "_blank", "noopener,noreferrer");
          return "Image copied — paste into your post (Ctrl+V)";
        } catch {
          /* fall through to link share */
        }
      }
    } catch {
      /* fall through to link share */
    }

    if (shareUrl) {
      const params = new URLSearchParams({ text, url: shareUrl });
      window.open(`https://twitter.com/intent/tweet?${params}`, "_blank", "noopener,noreferrer");
      return;
    }

    setShareStatus("Share unavailable for this creation.");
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
    if (navigator.canShare) {
      try {
        const file = await fetchShareFile({ jobId, previewUrl: fileUrl, outputType });
        if (file && navigator.canShare({ files: [file] })) {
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

  const PREVIEW_ASPECT_CSS = {
    "1:1": "1",
    "4:5": "4/5",
    "9:16": "9/16",
    "2.39:1": "2.39/1",
  };

  function previewIsVideo(url, outputType) {
    if (/\.(png|jpe?g|webp|gif)(\?|$)/i.test(url)) return false;
    return outputType === "video" || /\.(mp4|webm|mov)(\?|$)/i.test(url);
  }

  function appendShareButton(container, btn) {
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
  }

  function renderFunnelRow(container, { previewUrl, templateId, jobId, outputType }) {
    if (!container) return;
    container.replaceChildren();
    const extra = { template_id: templateId, fan_job_id: jobId };

    if (previewUrl) {
      appendShareButton(container, {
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

    appendShareButton(container, {
      label: "Watch on Tubi",
      watch: true,
      action: () =>
        openWatch("tubi", {
          jobId,
          templateId,
          extra,
        }),
    });
  }

  function renderResultSheetPreview(host, previewUrl, { outputType, aspect }) {
    if (!host) return;
    host.replaceChildren();

    const sourcePreview = document.getElementById("preview-frame");
    const existingMedia = sourcePreview?.querySelector("video, img");
    if (existingMedia) {
      const frame = document.createElement("div");
      frame.className = "preview-frame";
      if (sourcePreview.dataset.aspect) {
        frame.dataset.aspect = sourcePreview.dataset.aspect;
        const css = sourcePreview.style.getPropertyValue("--preview-aspect");
        if (css) frame.style.setProperty("--preview-aspect", css);
      }
      frame.appendChild(existingMedia.cloneNode(true));
      host.appendChild(frame);
      return;
    }

    if (!previewUrl || !isSafePreviewUrl(previewUrl)) {
      const note = document.createElement("p");
      note.className = "gallery-empty";
      note.textContent = "Preview unavailable.";
      host.appendChild(note);
      return;
    }

    const frame = document.createElement("div");
    frame.className = "preview-frame";
    if (aspect) {
      frame.dataset.aspect = aspect;
      frame.style.setProperty("--preview-aspect", PREVIEW_ASPECT_CSS[aspect] || "1");
    }

    if (previewIsVideo(previewUrl, outputType)) {
      const video = document.createElement("video");
      video.src = previewUrl;
      video.controls = true;
      video.playsInline = true;
      frame.appendChild(video);
    } else {
      const img = document.createElement("img");
      img.src = previewUrl;
      img.alt = "Fan creation preview";
      frame.appendChild(img);
    }
    host.appendChild(frame);
  }

  function closeResultSheet() {
    const sheet = document.getElementById("result-sheet");
    const backdrop = document.getElementById("result-sheet-backdrop");
    const status = document.getElementById("result-sheet-status");
    if (!sheet || !resultSheetOpen) return;

    resultSheetOpen = false;
    sheet.classList.remove("open");
    document.body.classList.remove("result-sheet-open");

    let finished = false;
    const finishClose = () => {
      if (finished) return;
      finished = true;
      sheet.hidden = true;
      if (backdrop) {
        backdrop.hidden = true;
        backdrop.setAttribute("aria-hidden", "true");
      }
      sheet.setAttribute("aria-hidden", "true");
      if (status) status.textContent = "";
      document.dispatchEvent(new CustomEvent("maliburoad:result-sheet-close"));
    };

    const onTransitionEnd = (event) => {
      if (event.target !== sheet || event.propertyName !== "transform") return;
      sheet.removeEventListener("transitionend", onTransitionEnd);
      finishClose();
    };

    sheet.addEventListener("transitionend", onTransitionEnd);
    window.setTimeout(finishClose, 300);
  }

  function openResultSheet({
    shareUrl,
    previewUrl,
    templateName,
    templateId,
    jobId,
    outputType,
    aspect,
  }) {
    const mq = window.matchMedia("(max-width: 640px)");
    if (!mq.matches) return false;

    const sheet = document.getElementById("result-sheet");
    const backdrop = document.getElementById("result-sheet-backdrop");
    const previewHost = document.getElementById("result-sheet-preview");
    const funnel = document.getElementById("result-sheet-funnel");
    const grid = document.getElementById("result-sheet-grid");
    const status = document.getElementById("result-sheet-status");
    if (!sheet || !previewHost) return false;

    if (status) status.textContent = "";

    renderResultSheetPreview(previewHost, previewUrl, { outputType, aspect });
    renderFunnelRow(funnel, { previewUrl, templateId, jobId, outputType });
    renderShareButtons(grid, {
      shareUrl,
      previewUrl,
      templateName,
      templateId,
      jobId,
      outputType,
      skipFunnel: true,
    });

    resultSheetOpen = true;
    sheet.hidden = false;
    sheet.removeAttribute("aria-hidden");
    if (backdrop) {
      backdrop.hidden = false;
      backdrop.removeAttribute("aria-hidden");
    }
    document.body.classList.add("result-sheet-open");

    requestAnimationFrame(() => sheet.classList.add("open"));
    document.dispatchEvent(new CustomEvent("maliburoad:result-sheet-open"));

    const closeBtn = document.getElementById("result-sheet-close");
    closeBtn?.addEventListener("click", closeResultSheet, { once: true });
    backdrop?.addEventListener("click", closeResultSheet, { once: true });

    const onKeyDown = (event) => {
      if (event.key === "Escape" && resultSheetOpen) {
        document.removeEventListener("keydown", onKeyDown);
        closeResultSheet();
      }
    };
    document.addEventListener("keydown", onKeyDown);

    return true;
  }

  function renderShareButtons(
    container,
    {
      shareUrl,
      previewUrl,
      templateName,
      templateId,
      jobId,
      outputType,
      skipFunnel,
      workflow,
      sceneId,
      guidedPresetId,
      outputMode,
    }
  ) {
    const text = shareText(templateName);
    const extra = {
      template_id: templateId,
      fan_job_id: jobId,
      workflow: workflow || undefined,
      scene_id: sceneId || undefined,
      guided_preset_id: guidedPresetId || undefined,
      output_mode: outputMode || undefined,
    };
    container.replaceChildren();

    const buttons = [];

    if (previewUrl && !skipFunnel) {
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

    if (!skipFunnel) {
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
    }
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
      buttons.push({
        label: "X",
        action: () =>
          shareToX(text, shareUrl, extra, {
            jobId,
            previewUrl,
            outputType,
          }),
      });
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

    buttons.forEach((btn) => appendShareButton(container, btn));
  }

  window.MalibuShareSheet = {
    renderShareButtons,
    renderFunnelRow,
    openResultSheet,
    closeResultSheet,
    downloadPreview,
    shareToX,
    shareToWhatsApp,
    shareSms,
    nativeShare,
  };
})();