import logging
import re
from collections import Counter, defaultdict

import cv2
import numpy as np
import pytesseract
from django.conf import settings

from .exceptions import InvalidImageError, OcrUnavailableError

logger = logging.getLogger(__name__)

if settings.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
ALLOWED = LETTERS + DIGITS

MAX_FIXES = 2   # give up on a layout if more characters than this need changing
MAX_JUNK = 2    # stray characters allowed around the plate

# ---------------------------------------------------------------------------
# Plate layouts: (mask, group sizes, priority). L = letter, D = digit.
# The first layout wins a tie, so the list is ordered by priority.
#
# Rwanda (all the sample plates follow these):
#   IT 269 RE   LLDDDLL    RC 972 J / RE 263 T   LLDDDL   (yellow motorcycle)
#   RDF 896 K   LLLDDDL    (green)               RAA 553 V   LLLDDDL   (white)
# Only layouts of 6+ characters are listed, so random noise is unlikely to fit.
# ---------------------------------------------------------------------------
LAYOUTS = [
    ("LLLDDDL",  (3, 3, 1), 51),
    ("LLDDDLL",  (2, 3, 2), 50),
    ("LLDDDL",   (2, 3, 1), 50),
    ("LLLDDDLL", (3, 3, 2), 48),
    ("LLDDLLL",  (2, 2, 3), 40),   # UK: AB12 CDE
    ("LLLDDDD",  (3, 4), 30),      # ABC 1234
    ("LLDDDD",   (2, 4), 30),      # AB 1234
    ("LLLDDD",   (3, 3), 25),      # ABC 123
]

# Characters OCR commonly mixes up, by the kind of slot they are in.
DIGIT_TO_LETTER = {"0": "O", "1": "I", "2": "Z", "4": "A", "5": "S", "6": "G", "8": "B"}
LETTER_TO_DIGIT = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2",
                   "A": "4", "S": "5", "G": "6", "B": "8"}


def _decode(data: bytes):
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise InvalidImageError("The file is not a valid image")
    h, w = img.shape[:2]
    if w > 1600:  # phone photos are huge; shrink for speed
        img = cv2.resize(img, (1600, int(h * 1600 / w)), interpolation=cv2.INTER_AREA)
    return img


# --- 1. finding the plate and straightening it --------------------------------

def _order(points):
    """Order four corner points as top-left, top-right, bottom-right, bottom-left."""
    s = points.sum(axis=1)
    d = np.diff(points, axis=1).ravel()
    return np.array(
        [points[np.argmin(s)], points[np.argmin(d)], points[np.argmax(s)], points[np.argmax(d)]],
        dtype="float32",
    )


def _warp(img, quad):
    """Cut the quadrilateral out of the photo and make it a flat, upright rectangle."""
    tl, tr, br, bl = _order(quad)
    width = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    height = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    if width < 20 or height < 10:
        return None
    target = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype="float32")
    matrix = cv2.getPerspectiveTransform(np.array([tl, tr, br, bl], dtype="float32"), target)
    return cv2.warpPerspective(img, matrix, (width, height))


def _quads_from_mask(mask, area):
    """Four-cornered shapes found in a black/white mask (a tilted plate gives a tilted quad)."""
    quads = []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:6]:
        if cv2.contourArea(c) < 0.015 * area:
            continue
        hull = cv2.convexHull(c)
        perimeter = cv2.arcLength(hull, True)
        shapes = []
        for eps in (0.02, 0.04, 0.06):
            approx = cv2.approxPolyDP(hull, eps * perimeter, True)
            if len(approx) == 4:
                shapes.append(approx.reshape(4, 2).astype("float32"))
                break
        shapes.append(cv2.boxPoints(cv2.minAreaRect(c)).astype("float32"))  # plain rotated rectangle
        for quad in shapes:
            quad_area = cv2.contourArea(quad)
            if 0.015 * area <= quad_area <= 0.7 * area and cv2.contourArea(c) / quad_area >= 0.7:
                quads.append(quad)
    return quads


def _candidate_plates(img):
    """
    Many guesses at where the plate is, each straightened. Guessing is cheap, so we make a lot
    of guesses (different brightness cut-offs) and let the content decide which ones are real.
    """
    gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    area = img.shape[0] * img.shape[1]
    otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0]
    cutoffs = {otsu} | {float(np.percentile(gray, p)) for p in range(30, 96, 5)} | set(range(60, 231, 15))

    found = []  # (quad, straightened plate)
    for cutoff in sorted(cutoffs):
        bright = (gray > cutoff).astype(np.uint8) * 255
        for open_size in (5, 15):  # the bigger one cuts a plate loose from bright neighbours
            mask = cv2.morphologyEx(bright, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((open_size, open_size), np.uint8))
            for quad in _quads_from_mask(mask, area):
                plate = _warp(img, quad)
                if plate is None:
                    continue
                ph, pw = plate.shape[:2]
                if 1.2 <= pw / ph <= 6.5:
                    found.append((quad, plate))
    return found


def _looks_like_a_plate(plate):
    """Cheap content check: tall characters in three groups (letters, 3 digits, letters)."""
    segmented = _segment(plate)
    if segmented is None:
        return False
    _, stats, chars = segmented
    sizes = [len(g) for g in _split_groups(stats, chars)]
    return len(sizes) == 3 and 2 <= sizes[0] <= 3 and sizes[1] == 3 and 1 <= sizes[2] <= 2


def _find_plates(img, limit=3):
    """
    Return (confirmed, guesses): `confirmed` are straightened regions whose content looks like a
    plate, tightest first, with near-duplicates removed; `guesses` are plate-shaped regions
    that did not pass, kept for the generic reader.
    """
    confirmed, guesses, taken = [], [], []
    for quad, plate in sorted(_candidate_plates(img), key=lambda qp: qp[1].shape[0] * qp[1].shape[1]):
        center = tuple(float(v) for v in quad.mean(axis=0))
        quad_area = cv2.contourArea(quad)
        duplicate = any(
            cv2.pointPolygonTest(q.reshape(-1, 1, 2), center, False) >= 0 and 0.5 <= quad_area / a <= 2
            for q, a in taken
        )
        if duplicate:
            continue
        if _looks_like_a_plate(plate):
            confirmed.append(plate)
            taken.append((quad, quad_area))
            if len(confirmed) == limit:
                break
        elif len(guesses) < limit:
            guesses.append(plate)
    return confirmed, guesses


# --- 2. structured reader: one group of characters at a time ------------------

def _segment(plate):
    """Find the tall character shapes on a straightened plate (drops border, emblem, screws)."""
    h0, w0 = plate.shape[:2]
    y, x = int(h0 * 0.08), int(w0 * 0.04)  # cut the plate's own border off
    inner = plate[y : h0 - y, x : w0 - x]
    gray = cv2.cvtColor(inner, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    if ink.mean() > 127:  # mostly "ink" means light text on a dark plate, so flip it
        ink = cv2.bitwise_not(ink)

    h, w = ink.shape
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    comps = [i for i in range(1, n) if stats[i][4] > 150 and stats[i][2] < 0.3 * w and stats[i][3] >= 0.4 * h]
    if len(comps) < 4:
        return None
    tallest = max(stats[i][3] for i in comps)
    chars = sorted((i for i in comps if stats[i][3] >= 0.75 * tallest), key=lambda i: stats[i][0])
    return labels, stats, chars


def _split_groups(stats, chars):
    """
    Split the characters into groups (letters / digits / letters) at the wide gaps.
    "Wide" is judged against this plate's own letter spacing, so it works for tightly
    and loosely spaced fonts alike.
    """
    if len(chars) < 2:
        return [list(chars)]
    widths = sorted(stats[i][2] for i in chars)
    median_width = widths[len(widths) // 2]
    gaps = [stats[b][0] - (stats[a][0] + stats[a][2]) for a, b in zip(chars, chars[1:])]
    median_gap = sorted(gaps)[len(gaps) // 2]
    threshold = max(0.3 * median_width, 3 * max(median_gap, 1))

    groups, current = [], [chars[0]]
    for gap, nxt in zip(gaps, chars[1:]):
        if gap > threshold:
            groups.append(current)
            current = [nxt]
        else:
            current.append(nxt)
    groups.append(current)
    return groups


def _render(labels, stats, group, top, bottom, out_h, gap_frac, stretch=1.0):
    """Draw the group's characters as clean black text on white, at a size Tesseract likes."""
    ch = bottom - top
    gap_px = max(int(gap_frac * ch), 2)
    parts = []
    for i in group:
        x, y, w, h, _ = stats[i]
        glyph = np.full((ch, w), 255, np.uint8)
        glyph[(y - top) : (y - top) + h][labels[y : y + h, x : x + w] == i] = 0
        parts += [glyph, np.full((ch, gap_px), 255, np.uint8)]
    line = np.hstack(parts[:-1])
    line = cv2.copyMakeBorder(line, ch // 3, ch // 3, ch // 2, ch // 2, cv2.BORDER_CONSTANT, value=255)
    scale = out_h / ch
    return cv2.resize(line, None, fx=scale * stretch, fy=scale, interpolation=cv2.INTER_AREA)


def _vote_group(labels, stats, group, top, bottom, whitelist):
    """
    Read one group many times (different sizes, spacing and width), and keep the reading that
    comes up most. We know how many characters the group has, so readings of any other
    length are thrown away.
    """
    # A plate photographed at an angle comes out squeezed sideways even after straightening, and
    # Tesseract expects normal proportions. How much to stretch is a judgement call (too much
    # turns a D into an O), so we read with no, a mild and a moderate stretch and pool the votes.
    aspects = sorted(stats[i][2] / stats[i][3] for i in group)
    full = min(2.0, max(1.0, 0.45 / aspects[len(aspects) // 2]))
    stretches = [1.0, 1 + 0.3 * (full - 1), 1 + 0.6 * (full - 1)]

    votes = Counter()
    for out_h in (32, 28, 36, 24, 40, 44):
        for stretch in stretches:
            for gap in (0.1, 0.2):
                line = _render(labels, stats, group, top, bottom, out_h, gap, stretch)
                text = pytesseract.image_to_string(
                    line, config=f"--oem 3 --psm 7 -c tessedit_char_whitelist={whitelist}"
                )
                text = "".join(text.split())
                if len(text) == len(group):
                    votes[text] += 1
        # stop as soon as one reading clearly leads; ambiguous groups keep sampling
        ranked = votes.most_common(2)
        if ranked and ranked[0][1] >= 5 and ranked[0][1] - (ranked[1][1] if len(ranked) > 1 else 0) >= 3:
            break
    if not votes:
        return None
    ranked = votes.most_common(2)
    if ranked[0][1] < 2 or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
        return None  # too few readings, or a tie: don't guess
    return ranked[0][0]


def _read_structured(plate):
    """
    Read a plate laid out as letters / 3 digits / letters. Each group is read with
    only the right kind of character allowed, which avoids most 0/O and 8/B mix-ups.
    Returns None when the plate doesn't have that shape.
    """
    segmented = _segment(plate)
    if segmented is None:
        return None
    labels, stats, chars = segmented
    groups = _split_groups(stats, chars)
    sizes = [len(g) for g in groups]
    if len(groups) != 3 or not (2 <= sizes[0] <= 3 and sizes[1] == 3 and 1 <= sizes[2] <= 2):
        return None

    top = min(stats[i][1] for i in chars)
    bottom = max(stats[i][1] + stats[i][3] for i in chars)
    parts = []
    for group, whitelist in zip(groups, (LETTERS, DIGITS, LETTERS)):
        text = _vote_group(labels, stats, group, top, bottom, whitelist)
        if text is None:
            return None
        parts.append(text)
    return " ".join(parts)


# --- 3. generic reader: used when the plate doesn't fit the structure ---------

def _fit_layout(window: str, mask: str):
    """Force `window` into `mask`. Returns (fixed_text, fixes) or None if it can't fit."""
    if len(window) != len(mask):
        return None
    out, fixes = [], 0
    for ch, kind in zip(window, mask):
        if kind == "L":
            if ch.isalpha():
                out.append(ch)
            elif ch in DIGIT_TO_LETTER:
                out.append(DIGIT_TO_LETTER[ch])
                fixes += 1
            else:
                return None
        else:
            if ch.isdigit():
                out.append(ch)
            elif ch in LETTER_TO_DIGIT:
                out.append(LETTER_TO_DIGIT[ch])
                fixes += 1
            else:
                return None
    return "".join(out), fixes


def _group(text: str, sizes) -> str:
    parts, i = [], 0
    for size in sizes:
        parts.append(text[i : i + size])
        i += size
    return " ".join(parts)


def _interpret(raw: str):
    """
    Return (plate_text, bonus). `bonus` says how plate-like the result is (0 = unknown layout).
    Tries every layout on every window of the text and keeps the one needing
    the fewest fixes and the least stray junk.
    """
    clean = re.sub(r"[^A-Z0-9]", "", raw.upper())
    best = None  # (rank, text)
    for mask, sizes, priority in LAYOUTS:
        n = len(mask)
        junk = len(clean) - n
        if junk < 0 or junk > MAX_JUNK:
            continue
        for start in range(junk + 1):
            fit = _fit_layout(clean[start : start + n], mask)
            if not fit:
                continue
            fixed, fixes = fit
            if fixes > MAX_FIXES:
                continue
            rank = priority - 10 * fixes - 6 * junk
            if best is None or rank > best[0]:
                best = (rank, _group(fixed, sizes))
    if best:
        return best[1], best[0]
    return clean, 0  # not a known layout: keep the cleaned text, with no bonus


def _variants(img):
    """Different clean-ups of the same image; different plates read best on different ones."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if w < 600:
        gray = cv2.resize(gray, None, fx=600 / w, fy=600 / w, interpolation=cv2.INTER_CUBIC)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    adaptive = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )
    # the inverted version handles light text on dark plates
    return [gray, otsu, adaptive, cv2.bitwise_not(otsu)]


def _read_generic(img):
    """
    Read the whole image with every variant and page mode. Readings that agree add up.
    Returns ({plate: points}, done); `done` means two different clean-ups agreed on a Rwandan plate.
    """
    votes = defaultdict(float)
    seen_in = defaultdict(set)
    for v, variant in enumerate(_variants(img)):
        for psm in (7, 8, 6):  # single line, single word, block (two-line plates)
            config = f"--oem 3 --psm {psm} -c tessedit_char_whitelist={ALLOWED}"
            raw = pytesseract.image_to_string(variant, config=config)
            plate, bonus = _interpret("".join(raw.split()))
            if not plate:
                continue
            votes[plate] += bonus + min(len(plate.replace(" ", "")), 8)
            if bonus >= 48:
                seen_in[plate].add(v)
                if len(seen_in[plate]) >= 2:
                    return votes, True
    return votes, False


# --- entry point -------------------------------------------------------------

def recognize_plate(data: bytes) -> str:
    """Return the registration number, or "" if nothing readable was found."""
    img = _decode(data)
    try:
        confirmed, guesses = _find_plates(img)

        # 1) plates whose content looks right, plus the photo itself (for tight crops)
        readings = Counter()
        for region in confirmed + [img]:
            plate = _read_structured(region)
            if plate:
                readings[plate] += 1
                if readings[plate] >= 2:  # two separate regions agree
                    return plate
        if readings:
            return readings.most_common(1)[0][0]

        # 2) fall back to reading everything and voting
        totals = defaultdict(float)
        for region in guesses + [img]:
            votes, done = _read_generic(region)
            for plate, points in votes.items():
                totals[plate] += points
            if done:
                break
    except pytesseract.TesseractNotFoundError as e:
        logger.error("Tesseract not found: %s", e)
        raise OcrUnavailableError(str(e))
    except Exception:
        logger.exception("OCR failed")
        raise

    if not totals:
        return ""
    plate = max(totals, key=totals.get)
    if len(re.sub(r"[^A-Z0-9]", "", plate)) < 3:  # too little to be a plate
        return ""
    return plate