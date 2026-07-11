# Film-Unknown → cast rename sheet

**Film source only.** No web. Known cast excluded: Raymond, Sally, Dorothy, Hugo, Paul, Old Wise.

After you rename folders/files (or tell the agent the mapping), the next expand can re-key clusters to real slugs.

| Generic label | # refs | Sample TC (sec) | Your cast name |
|---------------|--------|-----------------|----------------|
| Film-Unknown-Female-Mid-C01 | 4 | 941, 5479–5542 | |
| Film-Unknown-Male-Mid-C02 | 4 | 962–3576 | _(check not Hugo)_ |
| Film-Unknown-Male-Mid-Beard-C03 | 4 | 1735–5835 | _(check not Raymond)_ |
| Film-Unknown-Female-Young-C04 | 3 | 1505–1756 | |
| Film-Unknown-Female-Young-C05 | 2 | 1547–1673 | |
| Film-Unknown-Male-Mid-Beard-C06 | 2 | 2342, 5270 | |
| Film-Unknown-Male-Mid-C07 | 2 | 4685–4705 | _(rare — Gern?)_ |
| Film-Unknown-Female-Mid-C08 | 2 | 4747, 5521 | |

## Seeded secondaries (film-grown, keep)

| Character | Refs |
|-----------|------|
| Paul Garçon | 11 |
| Old Wise | 11 |

## Candidates you listed

William Billy, LaBianca, Robert Malark, Deborah Eisner, Houston Sloan, Harold Gern  
→ map from table rows after visual check (side angles sometimes leak past known filter).

## Re-run

```powershell
# green assume-role first
python scripts/run-film-unknown-parallel.py
```

Ops button: **Film unknown harvest (parallel)** on Catalog → Character References.
