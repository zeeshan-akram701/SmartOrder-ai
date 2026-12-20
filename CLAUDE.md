# CLAUDE.md — SmartOrder AI

Read `docs/SmartOrder_AI_Master_Project_Blueprint_for_Claude.docx` for the full product
spec. This file is the short version plus what has actually been built.

## Product

SmartOrder AI is an independent, reusable multimodal AI order-intake service. It accepts
voice, text and image order inputs, converts them into structured order drafts, lets a
human review and edit those drafts, and only then allows explicit confirmation and
optional handoff to MaalHub. The user can download a confirmed order as a PNG receipt.

## Stack

- Frontend: React + TypeScript + Vite, Tailwind CSS v4, html-to-image (PNG receipts)
- Backend: Python 3.11+ + FastAPI
- Database: PostgreSQL 16, SQLAlchemy 2 + Alembic
- Text matching: rule-based parser + RapidFuzz (no heavy model)
- Later: Faster-Whisper (small, CPU) for voice; OCR (Tesseract/PaddleOCR, benchmark first)
- Tests: Pytest + HTTPX (backend), Vitest + React Testing Library (frontend)

## Non-negotiable rules

1. Never submit an AI-generated, unreviewed draft as a real order.
2. Preserve raw input phrases and original quantity/unit values.
3. Keep SmartOrder AI independent of MaalHub's internal database.
4. MaalHub is authoritative for product IDs, permissions, stock, price and actual order creation.
5. Keep model providers behind replaceable interfaces.
6. Do not hard-code secrets or commit private data (voice notes, order photos).
7. Do not delete or rewrite existing working features without explaining why and getting approval.
8. Do not invent project files, APIs or implemented functionality.
9. Use Alembic migrations for every database schema change.
10. Write tests for business rules and important workflow transitions.

## Project decisions (confirmed by the owner, Dec 2026)

- Runs on the owner's Windows laptop, CPU only. Keep everything light. No Docker required.
- No login yet: one demo user (`DEMO_USER_ID`).
- MaalHub does not exist yet. Integration adapter returns `not_configured`.
- No real catalogue: `backend/app/data/catalogue.json` is a demo list of ~30 kiryana items.
- Units: tura = 50 kg (scoped to sugar and rice), bori = 50 kg (all products),
  darjan = 12 pieces, peti = per product (set in catalogue.json). See `backend/app/data/units.json`.

## Layout

```
backend/app/
  api/v1/            HTTP routes (health, catalogue, orders/drafts)
  core/              settings (.env) and the shared error format
  models/            SQLAlchemy tables
  schemas/           Pydantic request/response shapes
  repositories/      DB reads for catalogue + rules
  services/
    extraction/      normalizer, number words, rule-based parser
    matching/        catalogue matcher (alias + fuzzy)
    units/           unit spellings + conversion rules
    drafts/          line building, warnings (blocking vs info)
    integration/     MaalHub adapter (not_configured for now)
    order_service.py create / edit / confirm use cases
  data/              catalogue.json, units.json (editable business data)
  seed/load.py       loads data/ into the DB (python -m app.seed.load)
backend/migrations/  Alembic
frontend/src/
  features/order-input, order-confirmation, receipt
  services/api.ts    typed API client
```

## Commands

Backend (from `backend/`): `alembic upgrade head`, `uvicorn app.main:app --reload`, `pytest`
Frontend (from `frontend/`): `npm run dev`, `npm test`, `npm run build`

## Working method

Inspect before changing. One vertical slice at a time. Run the relevant tests and report
exact results. The owner is learning: explain choices in simple language (purpose, data
flow, files, how to test). Update this file and README when architecture changes.

## Status

- Done: Phases 0–4 (setup, backend foundation, text slice, catalogue + unit rules, React
  review/confirm flow, PNG receipt).
- Next: Phase 5 voice (Faster-Whisper small on CPU), Phase 6 image/OCR.
