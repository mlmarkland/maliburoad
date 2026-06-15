# Session — Studio stability, PR-11h, UX mid-roadmap reevaluation

| Field | Value |
|-------|-------|
| **Date** | 2026-06-15 |
| **Branch** | `pr-11-fan-catalog-design` |
| **Commits** | `8e1e9c1`, `8101fea` (+ doc commits this session) |
| **Live** | https://www.montgomerymarkland.com/studio.html |

---

## Shipped

### Studio stability (`8e1e9c1`)

- **Root cause:** `MalibuStudioBrowse.show()` before `init()` → gallery init crash, broken model dropdown on first load
- Browse render generation tokens; catalog reuse; debounced resize
- Model seed before async load; mobile touch targets
- Smoke: deep + browse + hub paths pass on live

### PR-11h v1 + speed (`8101fea`)

- Grok + Kling webhook handlers; capabilities `configured` + `webhook_path`
- `GET /fan/catalog?lite=1` (~11KB vs ~600KB)
- `GET /fan/assets?type=scene&quick=1` (7 scenes at bootstrap)
- Batch thumb prefetch (`/fan/assets/thumbs?ids=`, 24 per request)
- Fix: `updateContext` count display; defer gallery clear until after thumb fetch

---

## UX reevaluation (brainstorming)

Principal asked to challenge roadmap from UX POV. Output:

- **Spec:** `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`
- **Recommendation:** Dual-track roadmap (fan completion + thin ops), default persona **D**
- **Key shift:** PR-11d2 Download + PR-11j Watch CTA before full PR-11f; hero 30–50 scenes before 886 review UI

---

## Next steps (post-reevaluation)

| Priority | PR | Task |
|----------|-----|------|
| 1 | PR-11d2 | Native Download in share sheet |
| 2 | PR-11j | Watch CTA after create + analytics events |
| 3 | PR-11j-quick | Hide model bar on Quick; platform default |
| 4 | PR-11f-acts | Ops film structure tab (3 act TCs) |
| 5 | PR-11f-hero | Hero scene titles/tags in ops |
| 6 | PR-10d | FFmpeg extract worker |

---

## Tests

```powershell
node scripts/test-studio-deep.mjs
node scripts/test-studio-browse.mjs
node scripts/test-hub-paths.mjs
cd services/api && python -m pytest tests/test_fan.py tests/test_gen_live.py -q
```

---

## Do not commit

- `tmp-*`, `agent-tools/`, root stray `app/`/`data/`, lambda boto3 debris