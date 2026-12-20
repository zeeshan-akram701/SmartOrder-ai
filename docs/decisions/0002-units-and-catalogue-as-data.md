# 0002: Units and catalogue are data files, not code

Date: 2026-12-20 · Status: accepted

- `backend/app/data/units.json`: unit spellings (tura/ture/توڑے...) and conversion rules.
- `backend/app/data/catalogue.json`: demo products, Urdu names, aliases, peti sizes.
- `python -m app.seed.load` copies them into the database (safe to re-run). The API also
  re-syncs them on every start (`SEED_ON_STARTUP=true`).

Confirmed by the owner: tura = 50 kg, bori = 50 kg, darjan = 12, peti differs by product.
Update (2026-12-20): the owner confirmed **1 tura = 50 kg for every product**, so the tura rule
is now `"scope_type": "global"` (it was first limited to sugar and rice, as in blueprint
section 6). "bags" in orders means bori.

Conversions never overwrite the original: "2 tura" is stored next to "100 kg".
