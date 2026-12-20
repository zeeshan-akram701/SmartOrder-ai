# 0002: Units and catalogue are data files, not code

Date: 2026-12-20 · Status: accepted

- `backend/app/data/units.json`: unit spellings (tura/ture/توڑے...) and conversion rules.
- `backend/app/data/catalogue.json`: demo products, Urdu names, aliases, peti sizes.
- `python -m app.seed.load` copies them into the database (safe to re-run).

Confirmed by the owner: tura = 50 kg, bori = 50 kg, darjan = 12, peti differs by product.
The tura rule is scoped to the sugar and rice categories (blueprint section 6). To allow it
for another category, add that category to `scope_categories` in units.json and re-run the seed.

Conversions never overwrite the original: "2 tura" is stored next to "100 kg".
