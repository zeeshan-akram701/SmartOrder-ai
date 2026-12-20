# 0005: Voice and photo orders stop at an editable text step

Date: 2026-12-20 · Status: accepted

Speech and handwriting recognition make mistakes (see `docs/evaluation.md`). So an upload
does **not** jump straight to a draft:

1. Upload → status `transcript_review`. The raw machine text and a cleaned "suggested" text
   are saved (table `transcripts`), next to the photo/audio (table `input_assets`).
2. The person sees the photo or plays the audio next to the text, fixes it, and presses
   **Make order draft**.
3. Their corrected text goes through the same parser as typed orders → draft → review → confirm.

Both the raw and corrected text are kept, so later we can measure accuracy on real orders
and use the corrections as training labels.
