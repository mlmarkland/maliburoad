# Mobile UX v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship full mobile parity on montgomerymarkland.com with funnel-first Studio (Quick + 5-step Advanced wizard, chapter browse, result sheet) while desktop layout stays unchanged.

**Architecture:** CSS breakpoint `640px` gates mobile-only UI. New `studio-mobile.js` is a presentation adapter over existing `studio.js` state/job APIs. `studio-browse.js` adds chapter list renderer. `share-sheet.js` adds result bottom sheet. `nav.js` adds drawer. No API changes.

**Tech Stack:** Vanilla JS, CSS custom properties, Playwright mobile viewport tests, hub build (`npm run build:hub`), green S3 + CloudFront deploy.

**Spec:** `docs/superpowers/specs/2026-06-20-mobile-ux-v1-design.md`

---

## File map

| File | Responsibility |
|------|----------------|
| `hub/css/main.css` | Drawer nav, safe-area, 640px tokens, home/watch mobile |
| `hub/js/nav.js` | Hamburger toggle, focus trap, drawer close |
| `hub/css/studio.css` | Stepped wizard, chapter list, sheets, sticky bar |
| `hub/js/studio-mobile.js` | 5-step Advanced wizard, sticky bar, step persistence |
| `hub/js/studio-browse.js` | `renderMobileChapterList()`, filter sheet hooks |
| `hub/js/share-sheet.js` | `openResultSheet()`, funnel row layout |
| `hub/js/studio.js` | Wire mobile module, hide preview panel mobile, `showPreview` hook |
| `hub/studio.html` | Mobile step chrome, sheet markup, script tags |
| `hub/*.html` (10 pages) | Shared header with menu button + drawer |
| `scripts/build-hub.mjs` | Bundle `nav.js` on all pages (if not inline) |
| `scripts/test-studio-mobile.mjs` | Playwright iPhone viewport suite |

---

## Parallel DAG

```
PR-mobile-1-shell ──────────────┐
PR-mobile-2-result-sheet ───────┼──► PR-mobile-3-quick
                                ├──► PR-mobile-4-advanced-wizard
                                │         │
                                │         ├──► PR-mobile-5-browse-chapters
                                │         └──► PR-mobile-6-timeline-touch
                                └──► PR-mobile-7-tests (after 3–6)
```

PR-mobile-1 and PR-mobile-2 can start in parallel.

---

## PR-mobile-1-shell — Global nav + safe-area + home/watch

### Task 1.1: CSS tokens and safe-area

**Files:**
- Modify: `hub/css/main.css`

- [ ] **Step 1: Add root tokens after `:root` block**

```css
:root {
  --mobile-max: 640px;
  --header-h: 3.25rem;
  --safe-top: env(safe-area-inset-top, 0px);
  --safe-bottom: env(safe-area-inset-bottom, 0px);
  --safe-left: env(safe-area-inset-left, 0px);
  --safe-right: env(safe-area-inset-right, 0px);
}
```

- [ ] **Step 2: Pad sticky header**

```css
.site-header {
  padding-top: calc(1rem + var(--safe-top));
  padding-left: calc(1.5rem + var(--safe-left));
  padding-right: calc(1rem + var(--safe-right));
}
```

- [ ] **Step 3: Merge `@media (max-width: 600px)` nav rules into `@media (max-width: 640px)`**

---

### Task 1.2: Drawer nav JS

**Files:**
- Create: `hub/js/nav.js`

- [ ] **Step 1: Implement drawer controller**

```javascript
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
```

- [ ] **Step 2: Add drawer CSS to `main.css`**

```css
.nav-toggle {
  display: none;
  background: transparent;
  border: 1px solid rgba(196, 77, 255, 0.35);
  color: var(--neon);
  border-radius: 8px;
  min-width: 2.75rem;
  min-height: 2.75rem;
  font: inherit;
  cursor: pointer;
}
@media (max-width: 640px) {
  .nav-toggle { display: inline-flex; align-items: center; justify-content: center; }
  .site-header .nav { display: none; }
}
.site-nav-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.55);
  z-index: 200;
}
.site-nav-drawer {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  width: min(18rem, 88vw);
  z-index: 201;
  background: var(--bg-card);
  border-left: 1px solid rgba(196, 77, 255, 0.25);
  padding: calc(1rem + var(--safe-top)) 1.25rem calc(1rem + var(--safe-bottom));
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  overflow-y: auto;
}
.site-nav-drawer a {
  padding: 0.75rem 0.5rem;
  font-size: 0.95rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}
.site-nav-drawer__watch {
  margin-top: auto;
  text-align: center;
  padding: 0.9rem 1rem;
  background: rgba(212, 168, 75, 0.12);
  border: 1px solid var(--gold);
  border-radius: 8px;
  color: var(--gold);
  font-weight: 600;
}
body.nav-open { overflow: hidden; }
```

---

### Task 1.3: Header markup on all hub pages

**Files:**
- Modify: `hub/index.html`, `hub/watch.html`, `hub/decode.html`, `hub/studio.html`, `hub/about.html`, `hub/review.html`, `hub/privacy.html`, `hub/terms.html`, `hub/like/*.html`

- [ ] **Step 1: Replace header block pattern** (example `index.html`)

```html
<header class="site-header">
  <a class="logo" href="/">Malibu <span>Road</span></a>
  <button type="button" class="nav-toggle" data-nav-toggle aria-expanded="false" aria-controls="site-nav-drawer" aria-label="Open menu">☰</button>
  <nav class="nav" aria-label="Primary">
    <!-- existing links -->
  </nav>
</header>
<div id="site-nav-backdrop" class="site-nav-backdrop" hidden></div>
<nav id="site-nav-drawer" class="site-nav-drawer" aria-label="Mobile menu" hidden>
  <a href="/">Home</a>
  <a href="/watch.html">Watch</a>
  <a href="/decode.html">Decode</a>
  <a href="/studio.html">Studio</a>
  <a href="/about.html">About</a>
  <a href="/review.html">Review</a>
  <a href="/watch.html" class="site-nav-drawer__watch" data-watch="tubi">Watch Free on Tubi</a>
</nav>
```

- [ ] **Step 2: Add before `</body>` on each page**

```html
<script src="/js/nav.js"></script>
```

- [ ] **Step 3: Home mobile layout**

```css
@media (max-width: 640px) {
  .cta-row { flex-direction: column; align-items: stretch; }
  .cta-row .btn { width: 100%; text-align: center; }
  .proof { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
  .trailer-lang { justify-content: flex-start; overflow-x: auto; flex-wrap: nowrap; }
}
```

- [ ] **Step 4: Watch page platform list full width** (add class if needed)

```css
@media (max-width: 640px) {
  .platform-list a { display: block; padding: 1rem; min-height: 3.5rem; }
}
```

- [ ] **Step 5: Build and smoke**

```powershell
cd C:\dev\maliburoad
npm run build:hub
npx --yes serve hub/dist -l 3456
# Manual: resize to 390px, open drawer, tap Watch on Tubi
```

- [ ] **Step 6: Commit**

```powershell
git add hub/css/main.css hub/js/nav.js hub/*.html hub/like/*.html
git commit -m "feat(hub): mobile nav drawer, safe-area, home/watch layout"
```

---

## PR-mobile-2-result-sheet — Funnel bottom sheet

### Task 2.1: Sheet markup + CSS

**Files:**
- Modify: `hub/studio.html`
- Modify: `hub/css/studio.css`

- [ ] **Step 1: Add before footer in `studio.html`**

```html
<div id="result-sheet-backdrop" class="result-sheet-backdrop" hidden aria-hidden="true"></div>
<div id="result-sheet" class="result-sheet" role="dialog" aria-modal="true" aria-labelledby="result-sheet-title" hidden>
  <div class="result-sheet-handle" aria-hidden="true"></div>
  <button type="button" class="result-sheet-close" id="result-sheet-close" aria-label="Close">×</button>
  <h2 id="result-sheet-title" class="result-sheet-title">Your creation</h2>
  <div class="result-sheet-preview" id="result-sheet-preview"></div>
  <div class="result-sheet-funnel" id="result-sheet-funnel"></div>
  <div class="result-sheet-grid share-grid" id="result-sheet-grid"></div>
  <p class="studio-status" id="result-sheet-status" role="status"></p>
</div>
```

- [ ] **Step 2: Sheet CSS**

```css
.result-sheet-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  z-index: 300;
}
.result-sheet {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 301;
  max-height: 92vh;
  overflow-y: auto;
  background: var(--bg-card);
  border-top: 1px solid rgba(196, 77, 255, 0.3);
  border-radius: 16px 16px 0 0;
  padding: 0.75rem 1rem calc(1rem + var(--safe-bottom));
  transform: translateY(100%);
  transition: transform 0.25s ease;
}
.result-sheet.open { transform: translateY(0); }
.result-sheet-funnel {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.5rem;
  margin: 0.75rem 0;
}
.result-sheet-preview .preview-frame { max-height: 40vh; }
@media (min-width: 641px) {
  .result-sheet, .result-sheet-backdrop { display: none !important; }
}
```

---

### Task 2.2: share-sheet.js funnel API

**Files:**
- Modify: `hub/js/share-sheet.js`

- [ ] **Step 1: Add `renderFunnelRow(container, opts)`** — Download + Watch Tubi only, reusing `downloadPreview` and `openWatch`.

- [ ] **Step 2: Add `openResultSheet({ previewUrl, job, templateName, ... })`**

```javascript
function openResultSheet(opts) {
  const mq = window.matchMedia("(max-width: 640px)");
  if (!mq.matches) return false;
  const sheet = document.getElementById("result-sheet");
  const backdrop = document.getElementById("result-sheet-backdrop");
  const previewHost = document.getElementById("result-sheet-preview");
  const funnel = document.getElementById("result-sheet-funnel");
  const grid = document.getElementById("result-sheet-grid");
  if (!sheet || !previewHost) return false;
  // clone preview media into previewHost
  renderFunnelRow(funnel, opts);
  renderShareButtons(grid, { ...opts, skipFunnel: true }); // grid excludes Download/Watch
  backdrop.hidden = false;
  sheet.hidden = false;
  requestAnimationFrame(() => sheet.classList.add("open"));
  document.getElementById("result-sheet-close")?.addEventListener("click", closeResultSheet, { once: true });
  backdrop?.addEventListener("click", closeResultSheet, { once: true });
  return true;
}
window.MalibuShareSheet.openResultSheet = openResultSheet;
```

- [ ] **Step 3: Reorder desktop `renderShareButtons`** — Download first, Watch Tubi second (already mostly done; verify).

- [ ] **Step 4: Hook `studio.js` `showPreview`**

```javascript
if (window.MalibuShareSheet?.openResultSheet?.({ shareUrl, previewUrl, ... })) {
  return; // mobile sheet handles share UI
}
// existing desktop preview panel path
```

- [ ] **Step 5: Commit**

```powershell
git commit -m "feat(studio): mobile result sheet with download/watch funnel row"
```

---

## PR-mobile-3-quick — Quick sticky bar

### Task 3.1: Sticky action bar (Quick)

**Files:**
- Modify: `hub/studio.html`, `hub/css/studio.css`, `hub/js/studio-mobile.js` (create stub if not exists)

- [ ] **Step 1: Add bar markup after `studio-workspace`**

```html
<div id="studio-action-bar" class="studio-action-bar" hidden>
  <p class="studio-action-status" id="studio-action-status"></p>
  <button type="button" class="btn btn-primary" id="studio-action-primary">Create</button>
</div>
```

- [ ] **Step 2: CSS**

```css
.studio-action-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 90;
  display: flex;
  gap: 0.75rem;
  align-items: center;
  padding: 0.65rem 1rem calc(0.65rem + var(--safe-bottom));
  background: rgba(10, 6, 18, 0.95);
  border-top: 1px solid rgba(196, 77, 255, 0.25);
}
@media (min-width: 641px) { .studio-action-bar { display: none !important; } }
```

- [ ] **Step 3: On Quick mode + mobile, show bar; `#studio-action-primary` clicks `#quick-create-btn`; mirror status from `#quick-status`.**

- [ ] **Step 4: Commit**

---

## PR-mobile-4-advanced-wizard — 5-step shell

### Task 4.1: studio-mobile.js wizard core

**Files:**
- Create: `hub/js/studio-mobile.js`
- Modify: `hub/studio.html`, `hub/js/studio.js`

- [ ] **Step 1: Step enum and persistence**

```javascript
const STEPS = ["source", "pick", "trim", "output", "create"];
const STORAGE_KEY = "maliburoad_studio_mobile_step";
```

- [ ] **Step 2: Step chrome in `studio.html` inside `#custom-panel`**

```html
<div id="mobile-step-header" class="mobile-step-header" hidden>
  <button type="button" class="btn btn-ghost" id="mobile-step-back">Back</button>
  <span id="mobile-step-label">1/5 Source</span>
</div>
```

- [ ] **Step 3: `showStep(name)` toggles visibility**

| Step | Visible sections |
|------|------------------|
| source | `.source-tabs` only |
| pick | browse + gallery |
| trim | `#timeline-panel` |
| output | `#custom-form` fields except submit |
| create | summary + create btn |

- [ ] **Step 4: Validation gates**

- pick → trim: require `selectedCustomAsset`
- trim → output: auto-skip trim if still/onesheet
- output → create: require template + output mode

- [ ] **Step 5: Wire sticky bar** — Back | Next / Create on step 5

- [ ] **Step 6: Hide `#custom-panel` desktop form layout on mobile via CSS** — single column, preview panel `display:none`

- [ ] **Step 7: `studio.js` on `setMode('custom')` call `MalibuStudioMobile.onEnter()`**

- [ ] **Step 8: Commit**

```powershell
git commit -m "feat(studio): mobile Advanced 5-step wizard shell"
```

---

## PR-mobile-5-browse-chapters — Chapter list + filter sheet

### Task 5.1: Chapter list renderer

**Files:**
- Modify: `hub/js/studio-browse.js`, `hub/studio.html`, `hub/css/studio.css`

- [ ] **Step 1: Add container in `movie-browse` before matrix**

```html
<div id="movie-browse-chapters" class="movie-browse-chapters" hidden></div>
```

- [ ] **Step 2: `renderMobileChapterList()` in studio-browse.js**

```javascript
function renderMobileChapterList() {
  if (isDesktop() || !ctx) return;
  const host = document.getElementById("movie-browse-chapters");
  if (!host) return;
  host.hidden = false;
  host.replaceChildren();
  for (let act = 1; act <= 3; act++) {
    for (let segment = 1; segment <= 3; segment++) {
      const key = actSegmentKey(act, segment);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chapter-row";
      btn.dataset.act = String(act);
      btn.dataset.segment = String(segment);
      const count = counts[key] || scenesForCell(act, segment).length;
      btn.innerHTML = `<span>${ERA_LABELS[act]} · ${SEGMENT_LABELS[segment]}</span><span class="chapter-key">${key}</span><span class="chapter-badge">${count}</span>`;
      btn.addEventListener("click", () => void setCell(act, segment));
      if (state.act === act && state.segment === segment && !state.query) btn.classList.add("active");
      host.appendChild(btn);
    }
  }
}
```

- [ ] **Step 3: Call from `refresh()` and `buildMatrix()` when `!isDesktop()`**

- [ ] **Step 4: Filter bottom sheet** — move facet rows + pinned chips into `#movie-browse-filter-sheet`; toggle via "Filters" button on step pick.

- [ ] **Step 5: CSS `.chapter-row` full-width list items, min-height 2.75rem**

- [ ] **Step 6: Commit**

---

## PR-mobile-6-timeline-touch — Trim UX

### Task 6.1: Timeline mobile controls

**Files:**
- Modify: `hub/studio.html`, `hub/css/studio.css`, `hub/js/studio.js`

- [ ] **Step 1: Add nudge buttons in timeline panel**

```html
<div class="timeline-nudge">
  <button type="button" id="timeline-nudge-in-minus" aria-label="In point earlier">In −1s</button>
  <button type="button" id="timeline-nudge-in-plus" aria-label="In point later">In +1s</button>
  <button type="button" id="timeline-nudge-out-minus" aria-label="Out point earlier">Out −1s</button>
  <button type="button" id="timeline-nudge-out-plus" aria-label="Out point later">Out +1s</button>
</div>
```

- [ ] **Step 2: Enlarge handles in `@media (max-width: 640px)`** — width 44px, hit slop via padding

- [ ] **Step 3: Wire nudge handlers to adjust `sliceInSec` / `sliceOutSec` ±1 within bounds**

- [ ] **Step 4: Set `aria-valuenow` on handles on drag**

- [ ] **Step 5: Commit**

---

## PR-mobile-7-tests — Playwright mobile suite

### Task 7.1: test-studio-mobile.mjs

**Files:**
- Create: `scripts/test-studio-mobile.mjs`
- Modify: `package.json` (optional script `test:studio-mobile`)

- [ ] **Step 1: Create test with iPhone 12 viewport**

```javascript
import { chromium, devices } from "playwright";
const iPhone = devices["iPhone 12"];
const browser = await chromium.launch();
const context = await browser.newContext({ ...iPhone });
const page = await context.newPage();
await page.goto(process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html");
// Assert nav toggle visible
// Quick: create bar visible, lane stacks
// Advanced: step header visible, chapter list on movie step 2
// Mock or skip actual job POST
```

- [ ] **Step 2: Run**

```powershell
node scripts/test-studio-mobile.mjs
```

Expected: exit 0

- [ ] **Step 3: Commit + deploy hub to green**

```powershell
npm run build:hub
# assume-role green sync + CF invalidation E1CEMD37AH0RFZ
```

---

## Spec coverage checklist

| Spec § | Task |
|--------|------|
| §3 Global shell | PR-mobile-1 |
| §4 Studio chrome | PR-mobile-3, 4 |
| §5 Quick | PR-mobile-3 |
| §6 Result sheet | PR-mobile-2 |
| §7 Advanced wizard | PR-mobile-4 |
| §7 Chapter list | PR-mobile-5 |
| §7 Timeline | PR-mobile-6 |
| §9 Tests | PR-mobile-7 |
| §11 Metrics | Existing analytics + optional `fan_studio_mobile_step` in Task 4 |

---

## Deploy note

`www.montgomerymarkland.com` → green bucket `maliburoad-hub-static-371397508650`, CF `E1CEMD37AH0RFZ`. Use `markland-deploy` profile + `OrganizationAccountAccessRole` assume-role (root cannot assume).