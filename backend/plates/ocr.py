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
        if cv2.contourArea(c) < 0.01 * area:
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
            if 0.01 * area <= quad_area <= 0.75 * area and cv2.contourArea(c) / quad_area >= 0.65:
                quads.append(quad)
    return quads


def _candidate_plates(img):
    """
    Many guesses at where the plate is, each straightened. Guessing is cheap, so we make a lot
    of guesses (different brightness cut-offs + yellow HSV mask) and let the content decide.
    """
    gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    area = img.shape[0] * img.shape[1]
    otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0]
    cutoffs = {otsu} | {float(np.percentile(gray, p)) for p in range(30, 96, 5)} | set(range(60, 231, 15))

    found = []  # (quad, straightened plate)

    # 1) Yellow plate isolation in HSV (separates yellow plates from white body / orange blinkers)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    for s_min, v_min in ((50, 80), (80, 110)):
        lo = np.array([16, s_min, v_min], dtype=np.uint8)
        hi = np.array([42, 255, 255], dtype=np.uint8)
        ymask = cv2.inRange(hsv, lo, hi)
        ymask = cv2.morphologyEx(ymask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        ymask = cv2.morphologyEx(ymask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        for quad in _quads_from_mask(ymask, area):
            plate = _warp(img, quad)
            if plate is None:
                continue
            ph, pw = plate.shape[:2]
            if 0.9 <= pw / ph <= 6.5:
                found.append((quad, plate))

    # 2) Brightness-based candidates
    for cutoff in sorted(cutoffs):
        bright = (gray > cutoff).astype(np.uint8) * 255
        for close_size, open_size in ((5, 5), (9, 5), (9, 15)):
            mask = cv2.morphologyEx(bright, cv2.MORPH_CLOSE, np.ones((close_size, close_size), np.uint8))
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((open_size, open_size), np.uint8))
            for quad in _quads_from_mask(mask, area):
                plate = _warp(img, quad)
                if plate is None:
                    continue
                ph, pw = plate.shape[:2]
                if 0.9 <= pw / ph <= 6.5:
                    found.append((quad, plate))
    return found


def _deskew(plate):
    """Undo small residual tilt left by the perspective warp, using Hough lines."""
    if plate is None or plate.size == 0:
        return plate
    gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY) if plate.ndim == 3 else plate
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(
        edges, 1, np.pi / 180, 40,
        minLineLength=max(20, plate.shape[1] * 0.35), maxLineGap=15,
    )
    if lines is None:
        return plate

    # OpenCV returns (N, 1, 4) or (N, 4) depending on version/build; normalise both to rows of 4.
    lines = np.asarray(lines).reshape(-1, 4)
    angles = []
    for x1, y1, x2, y2 in lines:
        a = float(np.degrees(np.arctan2(y2 - y1, x2 - x1)))
        if -30 < a < 30:
            angles.append(a)
    if len(angles) < 2:
        return plate
    angle = float(np.median(angles))
    angle = max(-12.0, min(12.0, angle))
    if abs(angle) < 1.0:
        return plate
    h, w = plate.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    border = 255 if plate.ndim == 2 else (255, 255, 255)
    return cv2.warpAffine(
        plate, M, (w, h), flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT, borderValue=border,
    )


def _looks_like_a_plate(plate):
    """Cheap content check: tall characters in three groups (letters, 3 digits, letters)."""
    segmented = _segment(plate)
    if segmented is None:
        return False
    _, stats, chars, h = segmented
    sizes = [len(g) for g in _split_rows_and_groups(stats, chars, h)]
    if len(sizes) == 3 and 2 <= sizes[0] <= 3 and sizes[1] == 3 and 1 <= sizes[2] <= 2:
        return True
    if len(sizes) == 2 and 2 <= sizes[0] <= 3 and sizes[1] == 4:
        return True
    return False


def _find_plates(img, limit=3):
    """
    Return (confirmed, guesses): `confirmed` are straightened regions whose content looks like a
    plate, tightest first, with near-duplicates removed; `guesses` are plate-shaped regions
    that did not pass, kept for the generic reader.
    """
    candidates = sorted(_candidate_plates(img), key=lambda qp: qp[1].shape[0] * qp[1].shape[1])
    confirmed, guesses, taken = [], [], []

    for quad, plate in candidates:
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

    # Pick largest distinct unconfirmed candidates as fallback guesses (instead of smallest noise)
    guess_taken = list(taken)
    for quad, plate in reversed(candidates):
        if len(guesses) >= limit:
            break
        center = tuple(float(v) for v in quad.mean(axis=0))
        quad_area = cv2.contourArea(quad)
        duplicate = any(
            cv2.pointPolygonTest(q.reshape(-1, 1, 2), center, False) >= 0 and 0.5 <= quad_area / a <= 2
            for q, a in guess_taken
        )
        if not duplicate:
            guesses.append(plate)
            guess_taken.append((quad, quad_area))

    return confirmed, guesses


# --- 2. structured reader: one group of characters at a time ------------------

def _ink_masks(plate):
    """
    Return several candidate binary ink masks (white = text, black = background).
    Different colour strategies work on different plates:
      - grayscale Otsu (works for black-on-white, black-on-yellow, etc.)
      - blue-channel Otsu (very clean for red/dark text on yellow)
      - explicit red-hue mask (drops emblem, screws, border)
    """
    b = cv2.split(plate)[0] if plate.ndim == 3 else plate
    gray = cv2.GaussianBlur(cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY), (5, 5), 0)

    _, gray_inv = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    masks = [gray_inv]

    blue = cv2.GaussianBlur(b, (5, 5), 0)
    _, blue_inv = cv2.threshold(blue, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    masks.append(blue_inv)

    if plate.ndim == 3:
        hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV)
        red_lo = cv2.inRange(hsv, np.array([0, 60, 0], np.uint8), np.array([15, 255, 210], np.uint8))
        red_hi = cv2.inRange(hsv, np.array([165, 60, 0], np.uint8), np.array([180, 255, 210], np.uint8))
        red = cv2.bitwise_or(red_lo, red_hi)
        if red.mean() > 5:  # only useful when the plate actually has red ink
            masks.append(red)

    return masks


def _segment(plate, ink=None):
    """Find the tall character shapes on a straightened plate (drops border, emblem, screws)."""
    h0, w0 = plate.shape[:2]
    y, x = int(h0 * 0.08), int(w0 * 0.04)  # cut the plate's own border off
    inner = plate[y:h0 - y, x:w0 - x]
    if inner.size == 0:
        return None

    if ink is None:
        gray = cv2.cvtColor(inner, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        if ink.mean() > 127:  # mostly "ink" means light text on a dark plate, so flip it
            ink = cv2.bitwise_not(ink)
    else:
        ink = ink[y:h0 - y, x:w0 - x]
        ink = cv2.resize(ink, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)

    h, w = ink.shape
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    comps = []
    for i in range(1, n):
        cw, ch, ca = stats[i][2], stats[i][3], stats[i][4]
        # Allow two-line plates (chars ~0.18h-0.5h) and reject round emblems/stickers (cw/ch > 0.85)
        if ca > 100 and cw < 0.35 * w and ch >= 0.18 * h and (cw / max(ch, 1)) <= 0.85:
            comps.append(i)
    if len(comps) < 4:
        return None
    tallest = max(stats[i][3] for i in comps)
    chars = [i for i in comps if stats[i][3] >= 0.65 * tallest]
    if len(chars) < 4:
        return None
    chars.sort(key=lambda i: stats[i][0])
    return labels, stats, chars, h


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


def _split_rows_and_groups(stats, chars, h):
    """
    Handle both single-line plates (ABC 123 D) and two-line motorcycle plates
    (top row: RC, bottom row: 395 K).
    """
    if len(chars) < 2:
        return [list(chars)]
    centers = sorted((stats[i][1] + stats[i][3] / 2.0, i) for i in chars)
    max_gap = max((centers[k + 1][0] - centers[k][0] for k in range(len(centers) - 1)), default=0)

    if len(chars) >= 4 and max_gap > 0.18 * h:
        split_idx = max(range(len(centers) - 1), key=lambda k: centers[k + 1][0] - centers[k][0])
        split_y = (centers[split_idx][0] + centers[split_idx + 1][0]) / 2.0
        top = sorted((i for cy, i in centers if cy < split_y), key=lambda i: stats[i][0])
        bottom = sorted((i for cy, i in centers if cy >= split_y), key=lambda i: stats[i][0])
        groups = []
        for row in (top, bottom):
            if row:
                groups.extend(_split_groups(stats, row))
        return groups

    return _split_groups(stats, chars)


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


def _vote_group(labels, stats, group, whitelist):
    """
    Read one group many times (different sizes, spacing and width), and keep the reading that
    comes up most. We know how many characters the group has, so readings of any other
    length are thrown away.
    """
    top = min(stats[i][1] for i in group)
    bottom = max(stats[i][1] + stats[i][3] for i in group)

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


def _read_from_segment(seg):
    labels, stats, chars, h = seg
    groups = _split_rows_and_groups(stats, chars, h)
    sizes = [len(g) for g in groups]
    if len(groups) == 3 and 2 <= sizes[0] <= 3 and sizes[1] == 3 and 1 <= sizes[2] <= 2:
        pass
    elif len(groups) == 2 and 2 <= sizes[0] <= 3 and sizes[1] == 4:
        # e.g. bottom row "395K" not split by gap -> split 3 digits + 1 letter
        groups = [groups[0], groups[1][:3], groups[1][3:]]
    else:
        return None

    parts = []
    for group, whitelist in zip(groups, (LETTERS, DIGITS, LETTERS)):
        text = _vote_group(labels, stats, group, whitelist)
        if text is None:
            return None
        parts.append(text)
    return " ".join(parts)


def _read_structured(plate):
    """
    Deskew, then try every colour strategy (grayscale / blue channel / red hue),
    and let them vote. On a yellow plate with red text, two or three masks agree.
    Returns None when the plate doesn't have the expected shape.
    """
    plate = _deskew(plate)
    votes = Counter()
    for ink in _ink_masks(plate):
        seg = _segment(plate, ink=ink)
        if seg is None:
            continue
        text = _read_from_segment(seg)
        if text:
            votes[text] += 1
    if not votes:
        return None
    return votes.most_common(1)[0][0]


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
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    h, w = gray.shape
    if w < 600:
        gray = cv2.resize(gray, None, fx=600 / w, fy=600 / w, interpolation=cv2.INTER_CUBIC)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)

    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(gray)
    _, otsu = cv2.threshold(clahe, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    adaptive = cv2.adaptiveThreshold(
        clahe, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )

    # Blue channel: dark text on yellow plates has strong contrast here.
    b = cv2.split(img)[0] if img.ndim == 3 else img
    if b.shape[1] < 600:
        b = cv2.resize(b, None, fx=600 / b.shape[1], fy=600 / b.shape[1], interpolation=cv2.INTER_CUBIC)
    b = cv2.bilateralFilter(b, 9, 75, 75)

    return [clahe, otsu, adaptive, cv2.bitwise_not(otsu), b]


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