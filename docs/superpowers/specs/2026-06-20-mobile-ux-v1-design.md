# Mobile UX v1 — Full parity, funnel-first, Advanced rearchitecture

| Field | Value |
|-------|-------|
| **Date** | 2026-06-20 |
| **Status** | Approved — 2026-06-20 (principal confirmed wizard, chapter list, result sheet, PR sequence) |
| **Owner** | Montgomery Markland |
| **Scope** | `montgomerymarkland.com` public hub (all pages); Studio is primary engineering surface |
| **Supersedes** | Ad-hoc `@media` patches only — no prior mobile spec |
| **Related** | `2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`, `2026-06-15-studio-scene-browse-design.md`, `2026-06-20-studio-advanced-grok-v1-design.md` |

---

## 1. Goals

1. **Parity** — Every desktop capability works on mobile (create, browse 886 scenes, trim, all output modes, share, download, watch router).
2. **Funnel** — Optimize path: **generate → share/download → watch** (60% Tubi / 40% Amazon scorecard).
3. **Three personas on one site:**
   - **Viewer** — trailer → watch; may discover Studio later.
   - **Casual** — Quick Create → one tap share; minimal decisions.
   - **Advanced** — full catalog browse, trim, Grok modes; mobile-native layout, not shrunk desktop.

**Non-goals (v1):** PWA install, offline catalog, native app shell, ops mobile layout.

---

## 2. Design principles

| Principle | Implementation |
|-----------|----------------|
| Mobile-only layout OK | `@media (max-width: 640px)` + `data-mobile-studio="advanced"` stepped shell; desktop DOM unchanged |
| Same API contracts | No backend changes for layout; job payloads identical to desktop Advanced |
| Thumb zone | Primary actions in bottom 25% of viewport; min 44×44px targets (already started in `studio.css`) |
| Progressive disclosure | Advanced = steps; facets/filters in sheet; preview after create in bottom sheet |
| Funnel visibility | Watch CTAs visible after every successful create, not buried in share grid |

---

## 3. Global shell (all pages)

### 3.1 Navigation

**Problem:** Six uppercase nav links wrap in sticky header on ~375px width.

**Mobile pattern:** Hamburger → full-height **drawer** (right or left), focus trap, `aria-expanded`, escape to close.

| Drawer item | Notes |
|-------------|-------|
| Home, Watch, Decode, Studio, About, Review | Same routes as desktop |
| **Watch on Tubi** (pinned) | Gold CTA at drawer footer — funnel for viewers |
| Safe-area padding | `env(safe-area-inset-*)` on header + drawer |

**Desktop:** Unchanged horizontal nav.

### 3.2 Breakpoint token

Unify on **`640px`** (`--mobile-max: 640px`) for hub + studio. Migrate `main.css` `600px` nav rules into `640px`.

### 3.3 Viewer pages (Home, Watch, Decode, About)

| Page | Mobile adjustments |
|------|-------------------|
| **Home** | CTA row stacked full-width buttons; proof stats 2×2 grid; trailer lang horizontal scroll |
| **Watch** | Platform cards full-width, min-height 3.5rem; badges readable |
| **Decode** | Existing flow; ensure checklist tap targets ≥44px |
| **About / Review** | Sidebar stacks below content (existing `800px` rule → align to 640px) |

---

## 4. Studio — shared mobile chrome

### 4.1 Layout stack

Desktop: `studio-workspace` 2-column (form | preview).

Mobile:

```
┌─────────────────────────────┐
│ Sticky header (site nav)    │
├─────────────────────────────┤
│ Fan Studio hero (compact)   │
├─────────────────────────────┤
│ Quick | Advanced tabs       │
├─────────────────────────────┤
│ [Mode-specific content]     │
│                             │
├─────────────────────────────┤
│ Sticky action bar (optional)│
│ Create / Next step          │
└─────────────────────────────┘
```

- **Preview panel** (`studio-preview-panel`) hidden on mobile during editing.
- After job **complete**, open **Result sheet** (see §6).

### 4.2 Sticky action bar

| Mode | Bar content |
|------|-------------|
| Quick | `Create` + status snippet |
| Advanced stepped | `Back` | `Next` / `Create` on final step |
| Advanced (scene trim step) | `Trim looks good →` advances to output step |

Bar respects `safe-area-inset-bottom`. Does not cover system gesture area.

---

## 5. Studio Quick (Casual persona)

**Intent:** &lt;90s to first preview; zero model picker (already hidden in Quick).

| Element | Mobile behavior |
|---------|-----------------|
| Lane rows | Radio + label full width; lane controls stack (select above Random) |
| Style / aspect / output | Native selects, 16px font |
| Create | Sticky bar + inline button (duplicate OK for a11y) |
| Complete | Auto-open **Result sheet** (§6); scroll to sheet if prefer reduced motion |

No feature removal vs desktop Quick.

---

## 6. Result sheet (funnel — all personas)

Triggered on `showPreview()` when `matchMedia('(max-width: 640px)')`.

**Sheet anatomy:**

1. **Preview** — aspect-correct frame, max 40vh; pinch-zoom optional v1.1
2. **Funnel row (primary)** — `Download` (neon) · `Watch on Tubi` (gold) — side by side, 50/50
3. **Secondary row** — `Share…` (native Web Share API when available) — full width
4. **Grid** — X, WhatsApp, Telegram, SMS, Copy link, Amazon rent
5. **Dismiss** — swipe down or × ; preview state preserved in session

**Analytics:** Existing `fan_download_click`, `fan_studio_watch_click`, `fan_share_click`.

Desktop: preview stays in right column; same button order in share grid (Download + Watch promoted).

---

## 7. Studio Advanced — mobile rearchitecture

Desktop Advanced stays a **single scrollable panel**. Mobile Advanced becomes a **5-step wizard** backed by the same state (`selectedCustomAsset`, `sliceInSec`, form fields). Steps are UI-only; no second job API.

### Step map

| Step | Title | Desktop equivalent |
|------|-------|-------------------|
| **1** | Source | Stills / One-sheets / Movie tabs |
| **2** | Pick | Gallery or movie browse + selection |
| **3** | Trim | Timeline panel (scene/film only; auto-skip for stills) |
| **4** | Style & output | Template, style, aspect, output mode, Grok fields, prompt |
| **5** | Create | Summary chip row + Create |

**Step indicator:** Compact dots or `2/5` label under Advanced tab; tap dot jumps backward only (no forward skip without validation).

### Step 2 — Movie browse (replaces 3×3 matrix on mobile)

**Hide** `#movie-browse-matrix` below 640px (already hidden).

**Replace with Chapter list** — nine tappable rows:

```
1960 · Prelude      A1.1   [12]
1960 · Noir         A1.2   [8]
...
Present · Climax    A3.3   [14]
```

- Each row = one matrix cell; badge = scene count from browse summary API.
- Tap row → sets act/segment state (same as matrix click) → horizontal **scene carousel** below list (scroll-snap; reuse `.asset-gallery.carousel`).
- **Search** stays pinned above list.
- **Filters** → bottom sheet: Pinned, &lt;15s, mood/location/character facets (same filter state as desktop).

**Full feature parity:** All 886 scenes reachable via search, facets, or chapter list. Decoder-gated full film card still appears when unlocked.

### Step 2 — Stills / One-sheets

- Keep paginated carousel (9 per page); prev/next in sticky bar when on step 2.
- Auto-select first asset on enter (existing behavior).

### Step 3 — Trim

| Issue | Fix |
|-------|-----|
| `touch-action: none` on track | Keep for drag; add **±1s nudge buttons** flanking handles for accessibility |
| Small handles | 44px wide handles, 48px hit slop |
| Context | Show `timeline-meta` large; film slice hint one line |

Skip step automatically when `customSourceType` is still/onesheet (jump 2 → 4).

### Step 4 — Style & output

- Collapse into **accordion sections**: Template & style | Format | Grok advanced (when visible) | Your text
- Model bar: Grok locked on still/onesheet (existing); show read-only chip on mobile instead of disabled select clutter

### Step 5 — Create

- Summary: thumbnail + asset label + output mode + duration
- Create triggers same `onCustomSubmit` / `startJob`
- Polling status in sticky bar; on complete → Result sheet

### State persistence

- Wizard step stored in `sessionStorage` key `maliburoad_studio_mobile_step` (restore on refresh within session).
- Leaving Advanced tab resets to step 1.

---

## 8. Feature parity matrix

| Capability | Desktop | Mobile v1 |
|------------|---------|-----------|
| Quick Create (3 lanes) | ✓ | ✓ |
| Advanced stills/onesheets | ✓ | ✓ stepped |
| Advanced movie browse | 3×3 matrix | Chapter list + carousel |
| Search scenes | ✓ | ✓ |
| Facet filters | ✓ | ✓ filter sheet |
| Timeline trim | ✓ | ✓ + nudge buttons |
| All output modes | ✓ | ✓ |
| Grok duration/resolution | ✓ | ✓ |
| Decoder / spoiler gating | ✓ | ✓ |
| Download | ✓ | ✓ primary in Result sheet |
| Share channels | ✓ | ✓ |
| Watch Tubi / Amazon | ✓ | ✓ funnel row |
| Native Web Share | ✓ | ✓ emphasized on mobile |

---

## 9. Technical approach

### 9.1 Files (expected touch)

| Area | Files |
|------|-------|
| Global nav | `hub/css/main.css`, new `hub/js/nav.js`, all `hub/*.html` headers |
| Studio stepped UI | `hub/js/studio-mobile.js` (new), `hub/studio.html`, `hub/css/studio.css` |
| Browse chapter list | `hub/js/studio-browse.js` — `renderMobileChapterList()`, `buildMatrix()` gated |
| Result sheet | `hub/js/share-sheet.js`, `hub/js/studio.js` (`showPreview` hook) |
| Tests | `scripts/test-studio-mobile.mjs` (new), extend `test-studio-deep.mjs` |

### 9.2 JS architecture

```text
studio.js (existing)
  └─ if mobile && Advanced → MalibuStudioMobile.init({ els, hooks })
       steps: source | pick | trim | output | create
       delegates: selectCustomAsset, loadTimeline, onCustomSubmit, switchCustomTab
studio-browse.js
  └─ renderMobileChapterList() when !isDesktop()
share-sheet.js
  └─ openResultSheet() / renderFunnelRow()
```

No duplicate job logic; mobile module is a **presentation adapter**.

### 9.3 CSS

- `studio.css`: `.studio-mobile-steps`, `.chapter-list`, `.result-sheet`, `.filter-sheet`, `.sticky-action-bar`
- `prefers-reduced-motion`: disable sheet slide animation
- `pointer: coarse` optional enhancements

### 9.4 Accessibility

- Steps: `aria-current="step"` on indicator
- Sheets: `role="dialog"`, focus trap, return focus on close
- Timeline: handle `aria-valuenow` synced to TC
- Chapter list: `role="listbox"` or radio group semantics

---

## 10. PR plan

| PR | Scope | Depends |
|----|-------|---------|
| **PR-mobile-1-shell** | Nav drawer, safe-area, 640px token, home/watch mobile | — |
| **PR-mobile-2-result-sheet** | Result bottom sheet + funnel button order (mobile + desktop grid reorder) | — |
| **PR-mobile-3-quick** | Quick sticky bar, lane stack, auto-open sheet | PR-mobile-2 |
| **PR-mobile-4-advanced-wizard** | 5-step Advanced shell, skip trim logic | PR-mobile-2 |
| **PR-mobile-5-browse-chapters** | Chapter list + filter sheet; matrix mobile-only | PR-mobile-4 |
| **PR-mobile-6-timeline-touch** | Handle size, nudge buttons, a11y | PR-mobile-4 |
| **PR-mobile-7-tests** | Playwright mobile viewport suite | all |

Deploy: full hub bundle to green prod bucket + CF invalidation (same as Studio fixes).

---

## 11. Success metrics

| Metric | Target | Event |
|--------|--------|-------|
| Mobile Quick → preview | &lt; 90s p50 | `fan_studio_visit` → preview |
| Mobile create → share/download/watch | &gt; 40% | `fan_share_click`, `fan_download_click`, `fan_studio_watch_click` |
| Advanced mobile completion | No ↑ abandon vs desktop | step telemetry (new): `fan_studio_mobile_step` |
| Lighthouse mobile a11y | ≥ 90 | Home + Studio |

---

## 12. Open questions (defaults chosen)

| Question | Default in this spec |
|----------|---------------------|
| Wizard vs single scroll Advanced | **Wizard** on mobile only |
| 3×3 replacement | **Chapter list** (not swipeable 3×3) |
| Preview while editing | Hidden until create; **Result sheet** after |
| Amazon in funnel row | Tubi primary; Amazon in grid (scorecard 60/40) |

---

## 13. Approval

Principal sign-off on:

- [x] 5-step Advanced wizard
- [x] Chapter list replacing 3×3 on mobile
- [x] Result bottom sheet with Download + Watch funnel row
- [x] PR sequence (7 PRs)

**Plan:** `docs/superpowers/plans/2026-06-20-mobile-ux-v1-plan.md`