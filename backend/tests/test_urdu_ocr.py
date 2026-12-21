"""Tests for the Urdu handwriting reader's plain-code parts (no trained model needed)."""

import cv2
import numpy as np
import pytest

from app.services.ocr.base import OCRError
from app.services.ocr.lines import best_angle, find_lines, ink_mask, rotate
from app.services.ocr.urdu import UrduHandwritingProvider, ctc_greedy, prepare, visual_to_logical


def test_visual_order_flips_urdu_but_keeps_numbers():
    logical = "کاجو 500 گرام"
    visual = visual_to_logical(logical)
    assert visual.startswith("مارگ")  # last word first, letters reversed
    assert "500" in visual  # the number is NOT reversed
    assert visual_to_logical(visual) == logical  # flipping twice gives the original


def test_visual_order_leaves_roman_urdu_alone():
    assert visual_to_logical("2 bori cheeni") == "2 bori cheeni"


def test_ctc_greedy_merges_repeats_and_drops_blanks():
    charset = "ab"
    # frames: a a blank a b b  -> "aab" in visual order; no Urdu so no flip
    best = [1, 1, 0, 1, 2, 2]
    probs = np.full((6, 3), 0.05)
    for t, k in enumerate(best):
        probs[t, k] = 0.9
    text, conf = ctc_greedy(probs, charset)
    assert text == "aab"
    assert conf == pytest.approx(0.9)


def test_prepare_gives_model_height_and_width_step_of_4():
    line = np.full((60, 333), 255, np.uint8)
    cv2.line(line, (10, 30), (320, 30), 0, 4)
    x = prepare(line, 40)
    assert x.shape[:3] == (1, 1, 40) and x.shape[3] % 4 == 0
    assert x.max() > 0.5  # ink is bright (1), paper is 0


def _page(lines: int, turn: int = 0) -> np.ndarray:
    """A fake notebook page: grey ruled lines + blue pen writing."""
    page = np.full((900, 700, 3), (200, 195, 190), np.uint8)
    for y in range(60, 900, 45):
        cv2.line(page, (0, y), (700, y), (150, 150, 150), 1)  # printed ruling: must be ignored
    for i in range(lines):
        y = 150 + i * 160
        cv2.putText(page, "chini 2 tore", (80, y), cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, 2.2, (150, 40, 20), 4)
    page = page[:, :, ::-1].copy()  # BGR drawing -> RGB
    return np.ascontiguousarray(np.rot90(page, turn))


def test_line_finder_finds_each_written_line_and_ignores_ruling():
    mask = ink_mask(_page(4))
    crops = find_lines(rotate(mask, best_angle(mask, 0)))
    assert len(crops) == 4
    assert all(c.image.dtype == np.uint8 and c.image.shape[1] > 3 * c.image.shape[0] for c in crops)


def test_line_finder_straightens_a_sideways_photo():
    mask = ink_mask(_page(3, turn=1))  # photo taken sideways
    angle = best_angle(mask, 90)
    assert abs(angle % 180 - 90) < 3
    assert len(find_lines(rotate(mask, angle))) == 3


def test_missing_model_gives_a_clear_error(tmp_path):
    _, data = cv2.imencode(".png", _page(2))
    with pytest.raises(OCRError) as err:
        UrduHandwritingProvider(str(tmp_path / "nothing-here")).read(data.tobytes())
    assert err.value.code == "OCR_MODEL_UNAVAILABLE"


def test_settings_can_choose_the_urdu_model():
    from app.services.intake_service import _ocr_provider

    provider = _ocr_provider("urdu", "unused", "some/folder")
    assert isinstance(provider, UrduHandwritingProvider) and provider.model_dir == "some/folder"
