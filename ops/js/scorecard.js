(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = cfg.apiBase || "";

  const $ = (id) => document.getElementById(id);

  function loadWeights() {
    try {
      const saved = JSON.parse(localStorage.getItem("maliburoad_weights") || "null");
      if (saved && typeof saved.tubi === "number") return saved;
    } catch (_) {}
    return { ...(cfg.defaultWeights || { tubi: 0.6, amazon: 0.4 }) };
  }

  function saveWeights(weights) {
    localStorage.setItem("maliburoad_weights", JSON.stringify(weights));
  }

  function formatScore(n) {
    return Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 1 });
  }

  function renderSegmentTable(bySegment) {
    const tbody = $("segment-rows");
    if (!tbody) return;
    tbody.innerHTML = "";
    const rows = Object.entries(bySegment || {}).sort((a, b) => b[1].total - a[1].total);
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="placeholder">No segment data yet</td></tr>';
      return;
    }
    for (const [segment, stats] of rows) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${segment}</td>
        <td>${stats.tubi || 0}</td>
        <td>${stats.amazon || 0}</td>
        <td>${stats.total || 0}</td>`;
      tbody.appendChild(tr);
    }
  }

  function renderEvents(events) {
    const tbody = $("event-rows");
    if (!tbody) return;
    tbody.innerHTML = "";
    if (!events || !events.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="placeholder">No events logged</td></tr>';
      return;
    }
    for (const ev of events.slice(0, 15)) {
      const tr = document.createElement("tr");
      const ts = (ev.timestamp || "").replace("T", " ").slice(0, 19);
      tr.innerHTML = `
        <td>${ts}</td>
        <td>${ev.event_type || "—"}</td>
        <td>${ev.utm_source || "—"}</td>
        <td>${ev.utm_medium || "—"}</td>`;
      tbody.appendChild(tr);
    }
  }

  function renderBundles(bundles) {
    const tbody = $("bundle-rows");
    if (!tbody) return;
    tbody.innerHTML = "";
    if (!bundles || !bundles.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="placeholder">HITL queue empty — create via POST /place/bundles</td></tr>';
      return;
    }
    for (const bundle of bundles) {
      const tr = document.createElement("tr");
      const channels = [...(bundle.social_channels || []), ...(bundle.private_channels || [])].join(", ");
      tr.innerHTML = `
        <td><code>${bundle.bundle_id.slice(0, 8)}…</code></td>
        <td><span class="status-pill ${bundle.status}">${bundle.status}</span></td>
        <td>${channels || "—"}</td>
        <td>${(bundle.created_at || "").slice(0, 10)}</td>`;
      tbody.appendChild(tr);
    }
  }

  function renderJobs(jobs) {
    const tbody = $("job-rows");
    if (!tbody) return;
    tbody.innerHTML = "";
    if (!jobs || !jobs.length) {
      tbody.innerHTML = '<tr><td colspan="3" class="placeholder">No creative jobs</td></tr>';
      return;
    }
    for (const job of jobs.slice(0, 8)) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><code>${job.job_id.slice(0, 8)}…</code></td>
        <td>${job.transform_type}</td>
        <td>${job.status}</td>`;
      tbody.appendChild(tr);
    }
  }

  async function refresh() {
    const err = $("error-banner");
    if (err) err.style.display = "none";

    const weights = loadWeights();
    $("tubi-weight").value = weights.tubi;
    $("amazon-weight").value = weights.amazon;
    $("tubi-label").textContent = `${Math.round(weights.tubi * 100)}%`;
    $("amazon-label").textContent = `${Math.round(weights.amazon * 100)}%`;

    if (!API) {
      if (err) {
        err.textContent = "API base not configured.";
        err.style.display = "block";
      }
      return;
    }

    try {
      const qs = new URLSearchParams({
        tubi_weight: String(weights.tubi),
        amazon_weight: String(weights.amazon),
      });
      const [scoreRes, bundleRes, jobRes] = await Promise.all([
        fetch(`${API}/ops/scorecard?${qs}`),
        fetch(`${API}/place/bundles?limit=10`),
        fetch(`${API}/creative/jobs?limit=8`),
      ]);

      if (!scoreRes.ok) throw new Error(`Scorecard ${scoreRes.status}`);
      const data = await scoreRes.json();

      $("conversion-score").textContent = formatScore(data.conversion_score);
      $("tubi-clicks").textContent = data.platform_clicks?.tubi ?? 0;
      $("amazon-clicks").textContent = data.platform_clicks?.amazon ?? 0;
      $("hub-visits").textContent = data.funnel?.hub_visit ?? 0;
      $("total-events").textContent = data.total_events ?? 0;

      const reviews = data.reviews || {};
      const reviewTotal =
        (reviews.review_click_rt || 0) +
        (reviews.review_click_letterboxd || 0) +
        (reviews.review_click_imdb || 0);
      $("review-clicks").textContent = reviewTotal;

      const fan = data.fan_advocacy || {};
      const funnel = data.fan_funnel || {};
      const byWorkflow = data.fan_by_workflow || {};
      const heroSeo = data.hero_seo || {};
      const fanStudio = $("fan-studio-visits");
      const fanShares = $("fan-share-clicks");
      if (fanStudio) fanStudio.textContent = fan.fan_studio_visit ?? 0;
      if (fanShares) fanShares.textContent = fan.fan_share_click ?? 0;
      if ($("fan-complete-watch-rate")) {
        $("fan-complete-watch-rate").textContent = funnel.complete_to_watch_rate ?? 0;
      }
      if ($("fan-funnel-visits")) $("fan-funnel-visits").textContent = funnel.studio_visit ?? 0;
      if ($("fan-funnel-completes")) $("fan-funnel-completes").textContent = funnel.job_complete ?? 0;
      if ($("fan-funnel-advocacy")) $("fan-funnel-advocacy").textContent = funnel.share_or_download ?? 0;
      if ($("fan-funnel-watch")) $("fan-funnel-watch").textContent = funnel.watch_click ?? 0;
      if ($("fan-wf-quick")) $("fan-wf-quick").textContent = byWorkflow.quick?.complete ?? 0;
      if ($("fan-wf-guided")) $("fan-wf-guided").textContent = byWorkflow.guided?.complete ?? 0;
      if ($("fan-wf-custom")) $("fan-wf-custom").textContent = byWorkflow.custom?.complete ?? 0;
      if ($("fan-hero-seo")) $("fan-hero-seo").textContent = heroSeo.lander_visits ?? 0;

      renderSegmentTable(data.by_segment);
      renderEvents(data.recent_events);

      if (bundleRes.ok) {
        const bundles = (await bundleRes.json()).bundles;
        renderBundles(bundles);
      }

      if (jobRes.ok) {
        const jobs = (await jobRes.json()).jobs;
        renderJobs(jobs);
      }

      $("last-updated").textContent = new Date().toLocaleTimeString();
    } catch (e) {
      if (err) {
        err.textContent = `Failed to load scorecard: ${e.message}`;
        err.style.display = "block";
      }
    }
  }

  function wireWeights() {
    const tubi = $("tubi-weight");
    const amazon = $("amazon-weight");
    if (!tubi || !amazon) return;

    function onChange() {
      const weights = {
        tubi: Number(tubi.value),
        amazon: Number(amazon.value),
      };
      saveWeights(weights);
      $("tubi-label").textContent = `${Math.round(weights.tubi * 100)}%`;
      $("amazon-label").textContent = `${Math.round(weights.amazon * 100)}%`;
      refresh();
    }

    tubi.addEventListener("input", onChange);
    amazon.addEventListener("input", onChange);
  }

  document.addEventListener("DOMContentLoaded", () => {
    wireWeights();
    refresh();
    setInterval(refresh, 60_000);
  });
})();