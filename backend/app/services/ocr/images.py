"""Image loading and clean-up before OCR."""

import io

import numpy as np
from PIL import Image, ImageOps

from app.services.ocr.base import OCRError

MAX_SIDE = 1800  # bigger photos are shrunk: faster on a laptop, no accuracy loss


def load_image(data: bytes) -> np.ndarray:
    """Bytes -> RGB numpy array, with the phone's EXIF rotation applied."""
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception as exc:  # noqa: BLE001
        raise OCRError("IMAGE_UNREADABLE", "This file is not a readable image.") from exc
    if max(img.size) > MAX_SIDE:
        img.thumbnail((MAX_SIDE, MAX_SIDE))
    return np.array(img)


def ink_only(rgb: np.ndarray) -> np.ndarray:
    """Keep pen strokes, drop the notebook's printed lines.

    Order lists are usually written in blue/black pen on ruled paper. The printed
    dotted lines confuse OCR. Coloured ink is saturated, the ruling is grey, so we
    keep saturated pixels (plus very dark ones for black pens) and paint the rest white.
    """
    import cv2

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    coloured = cv2.inRange(hsv, (90, 60, 20), (150, 255, 255))  # blue / purple ink
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    dark = (gray < 60).astype(np.uint8) * 255  # black ink
    mask = cv2.bitwise_or(coloured, dark)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    clean = 255 - mask
    return cv2.cvtColor(clean, cv2.COLOR_GRAY2RGB)


def rotate(rgb: np.ndarray, degrees: int) -> np.ndarray:
    k = {0: 0, 90: 3, 180: 2, 270: 1}[degrees]  # clockwise turns
    return np.ascontiguousarray(np.rot90(rgb, k))
