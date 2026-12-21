# SmartOrder AI

Turn messy kiryana orders like **"2 ture cheeni, 5 kg aata aur 1 darjan anday"** into a neat,
checked order and download it as a receipt picture (PNG).

![Sample receipt](docs/images/sample-receipt.png)

**What works today:** orders as **typed text, a voice note, or a photo of a handwritten list**,
in English, Roman Urdu or Urdu script → you check the text → editable draft → you fix and
confirm → receipt PNG. All AI runs **on your own laptop** (no cloud API).

---

## How it works (the big picture)

```
Voice note ──► Whisper (speech → text) ─┐
Photo      ──► OCR (picture → text) ────┼─► you check/fix the text ─┐
                                        │                           │
You type the order  ────────────────────┴───────────────────────────┴─►  FastAPI backend  ──►  Parser finds quantity + unit + product words
                                         ──►  Matcher finds the catalogue product ("cheeni" = Sugar)
                                         ──►  Unit rules convert (2 tura of sugar = 100 kg)
                                         ──►  Draft saved in PostgreSQL, with warnings
React screen  ◄──  you check, edit, add, remove lines  ──►  Confirm  ──►  Receipt PNG
```

- The AI only **suggests**. Nothing is final until you press **Confirm order**.
- What you typed is always kept. "2 ture" stays next to "= 100 kg".
- If the system is not sure ("sabun" could be bath soap or laundry soap), it asks you to choose.
- Voice and photo orders first show the machine's text next to the audio/photo so you can fix it.
  Handwriting is hard (see [docs/evaluation.md](docs/evaluation.md)), so this check matters.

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
python -m app.seed.load             # loads the demo catalogue (36 products) and unit rules
uvicorn app.main:app --reload       # API runs at http://127.0.0.1:8000
```

Check it: open http://127.0.0.1:8000/api/v1/ready. You should see `"database":"ok"`.
Interactive API docs: http://127.0.0.1:8000/docs

> If PowerShell blocks `Activate.ps1`, run once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

**Updating from an older version?** Run `pip install -r requirements-dev.txt` and
`alembic upgrade head` again (new tables for voice/photo uploads). The API re-syncs the
catalogue from `app/data/` every time it starts.

**First voice order:** the speech model (Whisper small, ~480 MB) downloads once, so the first
voice upload takes a few minutes and needs internet. After that it works offline and takes a
few seconds per voice note. Photo models come inside the pip package. Uploaded files are saved
in `backend/storage/uploads/` (never committed).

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
cd backend;  pytest          # parser, units, matching, OCR spelling repair, upload + API flow
cd frontend; npm test        # receipt, editor and helper tests
```

Tests use fake speech/OCR engines, so they are fast and need no model downloads.
To measure the real models on test voices and photos, see [docs/evaluation.md](docs/evaluation.md).

Backend tests use a temporary in-memory database, so they don't touch your real data.
To run them against PostgreSQL, create a `smartorder_test` database and set
`TEST_DATABASE_URL=postgresql+psycopg://postgres:PASSWORD@localhost:5432/smartorder_test`.

---

## Changing business rules (no coding needed)

| What | File |
| --- | --- |
| Products, Urdu names, nicknames, peti size | `backend/app/data/catalogue.json` |
| Unit spellings and conversions (tura, bori, darjan...) | `backend/app/data/units.json` |

After editing, restart the API (or run `python -m app.seed.load`). Current rules:

- **tura** = 50 kg for every product
- **bori** = 50 kg for every product ("bags" counts as bori)
- **darjan** = 12 pieces
- **peti** = different per product (e.g. cooking oil peti = 12 pouches)
- also: pao = 250 g, gram → kg, ml → litre

---

## API (short)

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/v1/health`, `/api/v1/ready` | Is the API / database up? |
| POST | `/api/v1/order-requests` | Send order text, get a draft back |
| POST | `/api/v1/order-requests/upload` | Upload a voice note or photo (form: `input_type`, `file`, `language_hint`); returns the machine text to check |
| GET | `/api/v1/order-requests/{id}/transcript` | The text to check, plus raw OCR/speech text |
| POST | `/api/v1/order-requests/{id}/process` | Send the checked text (`{"text": ...}`), get a draft back |
| GET | `/api/v1/order-requests/{id}/asset` | The uploaded photo / audio |
| GET | `/api/v1/order-requests` | Recent orders |
| DELETE | `/api/v1/order-requests/{id}` | Delete an order (draft or confirmed) with its lines, history and uploaded file. Refused (409) if it was already sent to MaalHub |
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
docs/       blueprint, decisions, evaluation results, OCR fine-tuning + Urdu handwriting model guides
datasets/   evaluation cases + synthetic test voices (private photos go in datasets/raw/, ignored)
CLAUDE.md   instructions for Claude Code working on this repo
```

## Known limits

- The parser is rule-based. Very chatty messages may need manual fixes on the review screen.
- Prices are optional and typed by you; SmartOrder is not the source of truth for prices.
- MaalHub is not connected yet (status shows "not connected").
- Handwritten **Urdu script** photos: use our own Urdu handwriting model (`OCR_PROVIDER=urdu`).
  On 7 unseen pages it gets 13 of 16 order lines fully right (RapidOCR: 0). It was trained on one
  writer, so other handwriting reads worse until more photos are added:
  [docs/handwriting-model.md](docs/handwriting-model.md).
- Spoken corrections ("do kilo... nahi, teen kilo") are not understood: fix them on the check screen.
