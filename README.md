# SmartOrder AI

Turn messy kiryana orders like **"2 ture cheeni, 5 kg aata aur 1 darjan anday"** into a neat,
checked order and download it as a receipt picture (PNG).

![Sample receipt](docs/images/sample-receipt.png)

**What works today:** typed text in English, Roman Urdu or Urdu script → editable draft →
you fix and confirm → receipt PNG. **Coming next:** voice notes, then order photos.

---

## How it works (the big picture)

```
You type the order  ──►  FastAPI backend  ──►  Parser finds quantity + unit + product words
                                         ──►  Matcher finds the catalogue product ("cheeni" = Sugar)
                                         ──►  Unit rules convert (2 tura of sugar = 100 kg)
                                         ──►  Draft saved in PostgreSQL, with warnings
React screen  ◄──  you check, edit, add, remove lines  ──►  Confirm  ──►  Receipt PNG
```

- The AI only **suggests**. Nothing is final until you press **Confirm order**.
- What you typed is always kept. "2 ture" stays next to "= 100 kg".
- If the system is not sure ("sabun" could be bath soap or laundry soap), it asks you to choose.

---

## Setup on Windows (first time)

You need: **PostgreSQL 16**, **Python 3.11 or 3.12**, **Node.js LTS**, **Git**.

### 1. Database

During the PostgreSQL install you chose a password for the `postgres` user. Open
**SQL Shell (psql)** (or pgAdmin) and run:

```sql
CREATE DATABASE smartorder;
```

### 2. Backend (API)

Open PowerShell in the project folder:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1          # on Mac/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env              # then open .env and put your postgres password in DATABASE_URL
alembic upgrade head                # creates the tables
python -m app.seed.load             # loads the demo catalogue (31 products) and unit rules
uvicorn app.main:app --reload       # API runs at http://127.0.0.1:8000
```

Check it: open http://127.0.0.1:8000/api/v1/ready. You should see `"database":"ok"`.
Interactive API docs: http://127.0.0.1:8000/docs

> If PowerShell blocks `Activate.ps1`, run once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 3. Frontend (website)

Open a **second** PowerShell window:

```powershell
cd frontend
npm install
npm run dev                          # website at http://localhost:5173
```

Keep both windows open while you use the app.

---

## Running the tests

```powershell
cd backend;  pytest          # 34 tests: parser, units, matching, API flow
cd frontend; npm test        # receipt, editor and helper tests
```

Backend tests use a temporary in-memory database, so they don't touch your real data.
To run them against PostgreSQL, create a `smartorder_test` database and set
`TEST_DATABASE_URL=postgresql+psycopg://postgres:PASSWORD@localhost:5432/smartorder_test`.

---

## Changing business rules (no coding needed)

| What | File |
| --- | --- |
| Products, Urdu names, nicknames, peti size | `backend/app/data/catalogue.json` |
| Unit spellings and conversions (tura, bori, darjan...) | `backend/app/data/units.json` |

After editing, run `python -m app.seed.load` again. Current rules:

- **tura** = 50 kg, only for **sugar and rice** (other products keep "tura" as written, with a note)
- **bori** = 50 kg for every product
- **darjan** = 12 pieces
- **peti** = different per product (e.g. cooking oil peti = 12 pouches)
- also: pao = 250 g, gram → kg, ml → litre

---

## API (short)

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/v1/health`, `/api/v1/ready` | Is the API / database up? |
| POST | `/api/v1/order-requests` | Send order text, get a draft back |
| GET | `/api/v1/order-requests` | Recent orders |
| GET | `/api/v1/drafts/{id}` | Read a draft |
| PATCH | `/api/v1/drafts/{id}` | Save your edits (full list of lines) |
| POST | `/api/v1/drafts/{id}/confirm` | Confirm (`{"confirmed": true}`); safe to repeat |
| GET | `/api/v1/catalogue/products?q=` | Search products (also by alias: "cheeni", "چینی") |
| GET | `/api/v1/units` | Known units |

Errors always look like `{"error": {"code", "message", "details", "request_id"}}`.

---

## Project layout

```
backend/    FastAPI app, database models, parser, matcher, tests
frontend/   React app (input → review → receipt)
docs/       blueprint, decisions (docs/decisions), screenshots
datasets/   evaluation samples (never commit private voice notes or photos)
CLAUDE.md   instructions for Claude Code working on this repo
```

## Known limits

- The parser is rule-based. Very chatty messages may need manual fixes on the review screen.
- Prices are optional and typed by you; SmartOrder is not the source of truth for prices.
- MaalHub is not connected yet (status shows "not connected").
- Voice and photo input are not built yet.
