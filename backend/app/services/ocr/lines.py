"""Find the written lines on a photo of a handwritten order (no AI, plain image maths).

Why this exists: the RapidOCR text detector was trained on printed Chinese/English and
missed most Urdu handwriting (it found 40 of ~190 lines on the owner's photos).
This finder found ~190 of them. Steps:

  1. ink_mask:   keep pen strokes, drop paper, ruled lines and shadows.
                 Blue/purple pen = pixels clearly bluer than they are red/green.
                 Black pen (fallback) = pixels much darker than the paper around them.
  2. best_angle: turn the page so the lines are flat. We try small angles and keep the one
                 where ink piles up in a few sharp rows (a "projection profile").
  3. find_lines: smear each stroke sideways so the words of one line join into pieces,
                 put pieces at the same height into one line, then give every stroke
                 (including the dots of Urdu letters) to its line.

Every crop is returned as black ink on white, the same look the handwriting
model was trained on.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class LineCrop:
    image: np.ndarray  # uint8, white background, black ink
    box: tuple[int, int, int, int]  # y0, y1, x0, x1 on the turned page


def ink_mask(rgb: np.ndarray) -> np.ndarray:
    """RGB uint8 -> 0/1 mask of pen strokes."""
    f = rgb.astype(np.int16)
    blue = f[..., 2] - np.maximum(f[..., 0], f[..., 1])
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    paper = cv2.medianBlur(gray, 31)
    darker = paper.astype(np.int16) - gray
    mask = ((blue > 18) & (darker > 12)).astype(np.uint8)
    if mask.mean() < 0.002:  # hardly any blue: probably a black pen
        mask = (darker > 45).astype(np.uint8)
        # printed ruled lines are long and thin: find them and remove them
        long_h = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, max(40, rgb.shape[1] // 8)), np.uint8))
        mask = cv2.subtract(mask, long_h)
    return _drop_noise(mask)


def _drop_noise(mask: np.ndarray) -> np.ndarray:
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = np.zeros(n, bool)
    h, w = mask.shape
    for i in range(1, n):
        _, _, cw, ch, area = st[i]
        # tiny specks, and huge blobs (cloth or table under the page) are not writing
        keep[i] = area >= 8 and cw < 0.6 * w and ch < 0.6 * h
    return keep[lab].astype(np.uint8)


def rotate(mask: np.ndarray, degrees: float) -> np.ndarray:
    """Turn counter-clockwise by `degrees`, growing the canvas so nothing is cut off."""
    h, w = mask.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), degrees, 1.0)
    c, s = abs(m[0, 0]), abs(m[0, 1])
    nw, nh = int(h * s + w * c), int(h * c + w * s)
    m[0, 2] += nw / 2 - w / 2
    m[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(mask, m, (nw, nh), flags=cv2.INTER_NEAREST)


def _sharpness(mask: np.ndarray) -> float:
    rows = mask.sum(1).astype(np.float64)
    total = rows.sum()
    return float((rows**2).sum() / total**2) if total else 0.0


def best_angle(mask: np.ndarray, base: float = 0.0, spread: int = 15) -> float:
    """Angle near `base` that makes the written lines flattest."""
    small = cv2.resize(mask, (max(1, mask.shape[1] // 3), max(1, mask.shape[0] // 3)),
                       interpolation=cv2.INTER_AREA)
    small = (small > 0).astype(np.uint8)
    best = max((_sharpness(rotate(small, base + a)), base + a) for a in range(-spread, spread + 1))
    fine = max((_sharpness(rotate(small, best[1] + d)), best[1] + d) for d in np.arange(-1, 1.01, 0.25))
    return float(fine[1])


def find_lines(mask: np.ndarray) -> list[LineCrop]:
    """Upright 0/1 ink mask -> one crop per written line, top to bottom."""
    n, lab, st, cen = cv2.connectedComponentsWithStats(mask, 8)
    if n < 2:
        return []
    big = [st[i, 3] for i in range(1, n) if st[i, 4] > 30]
    h = float(np.median(big)) if big else 20.0  # typical letter height

    # 1. strokes that are letter-sized (not dots), smeared sideways into line pieces
    main = np.zeros(n, bool)
    for i in range(1, n):
        main[i] = st[i, 3] >= 0.45 * h and st[i, 4] >= 25
    smear = cv2.morphologyEx(main[lab].astype(np.uint8), cv2.MORPH_CLOSE,
                             np.ones((1, max(5, int(2.2 * h))), np.uint8))
    pn, plab, pst, _ = cv2.connectedComponentsWithStats(smear, 8)
    pn, plab, pst = _split_tall_pieces(smear, pn, plab, pst, h)

    # 2. pieces at the same height (and not on top of each other) form one line
    pieces = sorted(([pst[i, 1], pst[i, 1] + pst[i, 3], pst[i, 0], pst[i, 0] + pst[i, 2], i]
                     for i in range(1, pn)), key=lambda p: (p[0] + p[1]) / 2)
    lines: list[list] = []  # [pieces]
    for p in pieces:
        best = None
        for line in lines:
            overlap, clash = 0.0, False
            for q in line:
                ov = (min(q[1], p[1]) - max(q[0], p[0])) / max(1, min(q[1] - q[0], p[1] - p[0]))
                x_ov = min(q[3], p[3]) - max(q[2], p[2])
                if ov > 0 and x_ov > 0.3 * min(q[3] - q[2], p[3] - p[2]):
                    clash = True
                overlap = max(overlap, ov)
            if overlap > 0.6 and not clash and (best is None or overlap > best[0]):
                best = (overlap, line)
        if best:
            best[1].append(p)
        else:
            lines.append([p])
    piece_line = np.full(pn, -1)
    for j, line in enumerate(lines):
        for p in line:
            piece_line[p[4]] = j
    spans = [(min(p[0] for p in ln), max(p[1] for p in ln), min(p[2] for p in ln), max(p[3] for p in ln))
             for ln in lines]

    # 3. every stroke (dots too) joins the line it touches, or the nearest line just above/below
    comp_line = np.full(n, -1)
    for i in range(1, n):
        x, y, w, hh, _ = st[i]
        under = plab[y:y + hh, x:x + w][lab[y:y + hh, x:x + w] == i]
        under = under[under > 0]
        if len(under):
            comp_line[i] = piece_line[np.bincount(under).argmax()]
            continue
        cx, cy = cen[i]
        near = None
        for j, (y0, y1, x0, x1) in enumerate(spans):
            if x0 - h <= cx <= x1 + h:
                d = 0 if y0 <= cy <= y1 else min(abs(cy - y0), abs(cy - y1))
                if near is None or d < near[0]:
                    near = (d, j)
        if near and near[0] < 1.5 * h:
            comp_line[i] = near[1]

    crops = []
    for j in range(len(lines)):
        ids = np.where(comp_line == j)[0]
        if not len(ids):
            continue
        sel = np.isin(lab, ids)
        ys, xs = np.where(sel)
        y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
        if x1 - x0 < 1.5 * h or sel.sum() < 120:  # a stray mark, not a line
            continue
        ink = np.pad(sel[y0:y1 + 1, x0:x1 + 1], 6)
        crops.append(LineCrop(image=np.where(ink, 0, 255).astype(np.uint8), box=(y0, y1, x0, x1)))
    crops.sort(key=lambda c: (c.box[0] + c.box[1]) / 2)
    return crops


def _split_tall_pieces(smear, pn, plab, pst, h):
    """Two lines written close together can touch and form one tall piece: cut it at its thinnest row."""
    def usual_height():
        hs = [s[3] for s in pst[1:] if s[2] > 3 * h]
        return float(np.median(hs)) if hs else h

    for _ in range(8):
        ph = usual_height()
        changed = False
        for i in range(1, pn):
            x, y, w, hh, _ = pst[i]
            if hh > 1.9 * ph and w > 3 * h:
                prof = (plab[y:y + hh, x:x + w] == i).sum(1).astype(float)
                k = max(3, int(h * 0.3)) | 1
                prof = np.convolve(prof, np.ones(k) / k, "same")
                lo, hi = int(hh * 0.25), int(hh * 0.75)
                cut = y + lo + int(np.argmin(prof[lo:hi]))
                band = smear[cut - 1:cut + 1, x:x + w]
                band[plab[cut - 1:cut + 1, x:x + w] == i] = 0
                changed = True
        if not changed:
            break
        pn, plab, pst, _ = cv2.connectedComponentsWithStats(smear, 8)
    return pn, plab, pst


def page_lines(rgb: np.ndarray, base: float) -> tuple[list[LineCrop], float]:
    """Find lines with the page turned near `base` degrees (0, 90, 180 or 270)."""
    mask = ink_mask(rgb)
    angle = best_angle(mask, base)
    return find_lines(rotate(mask, angle)), angle
