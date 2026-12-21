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
- Voice: Faster-Whisper small, int8, CPU. Photos: RapidOCR (default), TrOCR small int8 ONNX
  (docs/ocr-fine-tuning.md), or our own Urdu handwriting CRNN (OCR_PROVIDER=urdu, docs/handwriting-model.md). ALL models run locally: no cloud AI APIs (owner rule).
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
- No cloud or online AI APIs. This is the owner's deep-learning project: everything runs locally.
- Units: tura = 50 kg (all products), bori = 50 kg (all products, "bags" = bori),
  darjan = 12 pieces, peti = 12 of the product's own unit for every countable product
  (owner, Dec 2026, "for now"; set per product in catalogue.json so it can change later). See `backend/app/data/units.json`.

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
    speech/          Faster-Whisper provider (voice -> text)
    ocr/             RapidOCR + TrOCR + Urdu CRNN providers, handwriting line finder (lines.py),
                     image cleanup, OCR spelling repair (Latin + Urdu)
    intake_service.py upload -> transcript_review -> process (checked text -> draft)
    integration/     MaalHub adapter (not_configured for now)
    order_service.py create / edit / confirm use cases
  data/              catalogue.json, units.json, urdu_words.txt (editable business data)
  seed/load.py       loads data/ into the DB (python -m app.seed.load; also on API start)
backend/scripts/     evaluate.py (accuracy), make_line_crops.py + finetune_trocr.py (TrOCR training),
                     handwriting/ (Urdu CRNN: fonts, synthetic lines, cut_lines, train + export)
backend/migrations/  Alembic
frontend/src/
  app/               shell (sidebar on desktop, top bar on phones) + hash router
  components/        Icon set, shared UI (PageHeader, Stepper, badges); styles in index.css (@utility card/btn/field)
  features/order-input (text/voice/photo), transcript-check, order-confirmation, receipt, orders (list page)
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
- Done: Phase 5 voice and Phase 6 photo/OCR, with an editable transcript step before the
  draft (docs/decisions/0005). Accuracy in docs/evaluation.md.
- Done: UI redesign (light, modern: sidebar, stepper, colour-coded product table, orders page, new receipt).
- Done: delete orders (draft or confirmed) with a confirm dialog; DELETE /api/v1/order-requests/{id}. Hard delete, no schema change.
- Done: own Urdu handwriting model (CRNN+CTC, docs/decisions/0006): new line finder, 120k synthetic
  lines + fine-tune on 104 of the owner's lines. Held-out 7 pages: 13/16 order lines right (was 0).
  Weights are not in git (models/ ignored); shared as a file.
- Next: more labelled photos (other writers too) and retrain; test with real voice notes.
