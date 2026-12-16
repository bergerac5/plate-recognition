import logging
import re
from collections import defaultdict

import cv2
import numpy as np
import pytesseract
from django.conf import settings

from .exceptions import InvalidImageError, OcrUnavailableError

logger = logging.getLogger(__name__)

if settings.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD

ALLOWED = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"

AGREEING_READS = 3
MAX_FIXES = 2
MAX_JUNK = 2
MIN_PLATE_LEN = 6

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

DIGIT_TO_LETTER = {"0": "O", "1": "I", "2": "Z", "4": "A", "5": "S", "6": "G", "8": "B"}
LETTER_TO_DIGIT = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2",
                   "A": "4", "S": "5", "G": "6", "B": "8"}

ROTATIONS = (
    None,
    cv2.ROTATE_90_CLOCKWISE,
    cv2.ROTATE_180,
    cv2.ROTATE_90_COUNTERCLOCKWISE,
)


def _decode(data: bytes):
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise InvalidImageError("The file is not a valid image")
    h, w = img.shape[:2]
    if w > 1600:
        img = cv2.resize(img, (1600, int(h * 1600 / w)), interpolation=cv2.INTER_AREA)
    return img


# --- geometry helpers ------------------------------------------------------

def _order_points(pts):
    pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([
        pts[np.argmin(s)],
        pts[np.argmin(d)],
        pts[np.argmax(s)],
        pts[np.argmax(d)],
    ], dtype=np.float32)


def _warp_quad(img, quad):
    tl, tr, br, bl = _order_points(quad)
    w = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    h = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    if w < 40 or h < 10:
        return None
    dst = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(
        np.array([tl, tr, br, bl], dtype=np.float32), dst
    )
    warped = cv2.warpPerspective(img, M, (w, h))
    pad = max(4, int(0.03 * h))
    return cv2.copyMakeBorder(warped, pad, pad, pad, pad, cv2.BORDER_REPLICATE)


# --- plate candidate detection ---------------------------------------------

def _find_plates(img, limit=3):
    gray = cv2.bilateralFilter(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 11, 17, 17)
    edges = cv2.Canny(gray, 30, 200)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    area = img.shape[0] * img.shape[1]

    crops, boxes = [], []
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:30]:
        approx = cv2.approxPolyDP(c, 0.018 * cv2.arcLength(c, True), True)
        if len(approx) != 4:
            continue
        x, y, w, h = cv2.boundingRect(approx)
        if h == 0:
            continue
        if not (1.0 <= w / h <= 6.5 and 0.005 * area <= w * h <= 0.4 * area):
            continue
        cx, cy = x + w / 2, y + h / 2
        if any(bx <= cx <= bx + bw and by <= cy <= by + bh for bx, by, bw, bh in boxes):
            continue
        warped = _warp_quad(img, approx)
        if warped is None:
            continue
        boxes.append((x, y, w, h))
        crops.append(warped)
        if len(crops) == limit:
            break
    return crops


def _find_white_plates(img, limit=2):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([0, 0, 140]), np.array([180, 100, 255]))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    crops, boxes = [], []
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:10]:
        rect = cv2.minAreaRect(c)
        (_, _), (rw, rh), _ = rect
        if min(rw, rh) < 10:
            continue
        long_side, short_side = max(rw, rh), min(rw, rh)
        if not (2.0 <= long_side / short_side <= 6.5):
            continue
        x, y, w, h = cv2.boundingRect(cv2.boxPoints(rect))
        cx, cy = x + w / 2, y + h / 2
        if any(bx <= cx <= bx + bw and by <= cy <= by + bh for bx, by, bw, bh in boxes):
            continue
        warped = _warp_quad(img, cv2.boxPoints(rect))
        if warped is None:
            continue
        boxes.append((x, y, w, h))
        crops.append(warped)
        if len(crops) == limit:
            break
    return crops


def _find_yellow_plates(img, limit=2):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([15, 80, 120]), np.array([40, 255, 255]))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    img_area = img.shape[0] * img.shape[1]
    crops, boxes = [], []
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:10]:
        if cv2.contourArea(c) < 0.002 * img_area:
            continue
        rect = cv2.minAreaRect(c)
        (_, _), (rw, rh), _ = rect
        if min(rw, rh) < 10:
            continue
        long_side, short_side = max(rw, rh), min(rw, rh)
        if not (1.0 <= long_side / short_side <= 6.5):
            continue
        x, y, w, h = cv2.boundingRect(cv2.boxPoints(rect))
        cx, cy = x + w / 2, y + h / 2
        if any(bx <= cx <= bx + bw and by <= cy <= by + bh for bx, by, bw, bh in boxes):
            continue
        warped = _warp_quad(img, cv2.boxPoints(rect))
        if warped is None:
            continue
        boxes.append((x, y, w, h))
        crops.append(warped)
        if len(crops) == limit:
            break
    return crops


# --- colour masks & character components ----------------------------------

def _green_mask(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([35, 80, 30]), np.array([90, 255, 255]))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    return mask


def _red_mask(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m1 = cv2.inRange(hsv, np.array([0, 40, 10]), np.array([15, 255, 255]))
    m2 = cv2.inRange(hsv, np.array([160, 40, 10]), np.array([180, 255, 255]))
    mask = cv2.bitwise_or(m1, m2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    return mask


def _is_character_shape(w, h):
    if h <= 0:
        return False
    return (w / h) <= 0.72


def _sort_reading_order(comps):
    if not comps:
        return comps
    comps = sorted(comps, key=lambda c: c[1] + c[3] / 2.0)
    med_h = float(np.median([c[3] for c in comps]))
    lines = []
    for c in comps:
        cy = c[1] + c[3] / 2.0
        placed = False
        for line in lines:
            if abs(cy - line["cy"]) <= 0.75 * med_h:
                line["comps"].append(c)
                line["cy"] = float(np.mean([cc[1] + cc[3] / 2.0 for cc in line["comps"]]))
                placed = True
                break
        if not placed:
            lines.append({"cy": cy, "comps": [c]})
    lines.sort(key=lambda l: l["cy"])
    out = []
    for line in lines:
        line["comps"].sort(key=lambda c: c[0])
        out.extend(line["comps"])
    return out


def _components_from_mask(img, mask, reading_order=False):
    H, W = mask.shape
    num, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)

    comps = []
    for i in range(1, num):
        x, y, w, h, area = stats[i]
        if area < max(8, 0.00006 * H * W):
            continue
        if w > 0.45 * W or h > 0.85 * H:
            continue
        if x <= 1 or y <= 1 or x + w >= W - 1 or y + h >= H - 1:
            continue
        if not _is_character_shape(w, h):
            continue
        comps.append((x, y, w, h, i, area))

    if not comps:
        return None, [], None

    max_h = max(c[3] for c in comps)
    comps = [c for c in comps if c[3] >= 0.35 * max_h and c[2] >= 0.006 * W]
    if reading_order:
        comps = _sort_reading_order(comps)
    else:
        comps.sort(key=lambda c: c[0])

    clean = np.zeros_like(mask)
    for _, _, _, _, label, _ in comps:
        clean[labels == label] = 255
    return clean, comps, labels


def _green_components(img):
    return _components_from_mask(img, _green_mask(img), reading_order=False)


def _red_components(img):
    return _components_from_mask(img, _red_mask(img), reading_order=True)


def _ocr_char(clean, labels, comp, kind):
    x, y, w, h, label, _ = comp
    H, W = clean.shape
    pad = max(4, int(0.15 * h))
    x0, y0 = max(0, x - pad), max(0, y - pad)
    x1, y1 = min(W, x + w + pad), min(H, y + h + pad)

    char_mask = np.where(labels[y0:y1, x0:x1] == label, 255, 0).astype(np.uint8)
    char = cv2.bitwise_not(char_mask)
    char = cv2.copyMakeBorder(char, 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=255)

    scale = 128.0 / char.shape[0]
    char = cv2.resize(char, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    _, char = cv2.threshold(char, 127, 255, cv2.THRESH_BINARY)

    whitelist = LETTERS if kind == "L" else DIGITS

    for oem in ("0", "1"):
        for psm in (10, 8):
            config = f"--oem {oem} --psm {psm} -c tessedit_char_whitelist={whitelist}"
            try:
                raw = pytesseract.image_to_string(char, config=config)
            except pytesseract.TesseractError:
                continue
            txt = re.sub(r"[^A-Z0-9]", "", raw.upper())
            if not txt:
                continue
            ch = txt[0]
            if kind == "L" and ch.isalpha():
                return ch
            if kind == "D" and ch.isdigit():
                return ch
    return ""


def _read_by_components(clean, comps, labels):
    if not comps:
        return ""
    n = len(comps)
    candidates = [l for l in LAYOUTS if len(l[0]) == n]
    if not candidates:
        return ""
    candidates.sort(key=lambda l: -l[2])
    best = None
    for mask_str, sizes, priority in candidates[:2]:
        chars = []
        for comp, kind in zip(comps, mask_str):
            ch = _ocr_char(clean, labels, comp, kind)
            if not ch:
                break
            chars.append(ch)
        else:
            raw = "".join(chars)
            plate, bonus = _interpret(raw)
            if plate and bonus > 0:
                score = priority + bonus
                if best is None or score > best[0]:
                    best = (score, plate)
    return best[1] if best else ""


def _read_colour_by_components(img, mask_func, reading_order):
    for rot in ROTATIONS:
        im = img if rot is None else cv2.rotate(img, rot)
        clean, comps, labels = _components_from_mask(im, mask_func(im), reading_order=reading_order)
        res = _read_by_components(clean, comps, labels)
        if res:
            return res
    return ""


def _read_red_by_components(img):
    return _read_colour_by_components(img, _red_mask, reading_order=True)


def _read_green_by_components(img):
    return _read_colour_by_components(img, _green_mask, reading_order=False)


# --- generic preprocessing variants ---------------------------------------

def _green_text_variant(img):
    clean, comps, _ = _green_components(img)
    if clean is None or not comps:
        return None
    ys, xs = np.where(clean > 0)
    if xs.size == 0:
        return None
    y0, y1 = max(0, ys.min() - 6), min(clean.shape[0], ys.max() + 7)
    x0, x1 = max(0, xs.min() - 6), min(clean.shape[1], xs.max() + 7)
    clean = clean[y0:y1, x0:x1]
    binary = cv2.bitwise_not(clean)
    binary = cv2.copyMakeBorder(binary, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    h, w = binary.shape
    if w < 600:
        scale = 600 / w
        binary = cv2.resize(binary, (600, int(h * scale)), interpolation=cv2.INTER_CUBIC)
    return binary


def _variants(img):
    variants = []
    green = _green_text_variant(img)
    if green is not None:
        variants.append((green, 4.0, True))

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if w < 600:
        gray = cv2.resize(gray, None, fx=600 / w, fy=600 / w, interpolation=cv2.INTER_CUBIC)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    adaptive = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )
    variants.extend([
        (gray, 1.0, False),
        (otsu, 1.0, False),
        (adaptive, 1.0, False),
        (cv2.bitwise_not(otsu), 1.0, False),
    ])
    return variants


# --- interpretation --------------------------------------------------------

def _fit_layout(window: str, mask: str):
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
    clean = re.sub(r"[^A-Z0-9]", "", raw.upper())
    best = None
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
    if len(clean) >= MIN_PLATE_LEN:
        return clean, 0
    return "", 0


# --- reading ---------------------------------------------------------------

def _read(img):
    votes = defaultdict(float)
    agree = defaultdict(int)

    red_plate = _read_red_by_components(img)
    if red_plate:
        plate, bonus = _interpret(red_plate)
        if plate and bonus > 0:
            votes[plate] += (bonus + min(len(plate.replace(" ", "")), 8)) * 10.0
            return votes, True

    green_plate = _read_green_by_components(img)
    if green_plate:
        plate, bonus = _interpret(green_plate)
        if plate and bonus > 0:
            votes[plate] += (bonus + min(len(plate.replace(" ", "")), 8)) * 10.0
            return votes, True

    for variant, weight, is_color in _variants(img):
        for psm in (7, 8, 6):
            config = f"--oem 1 --psm {psm}"
            raw = pytesseract.image_to_string(variant, config=config)
            plate, bonus = _interpret("".join(raw.split()))
            if not plate:
                continue
            votes[plate] += (bonus + min(len(plate.replace(" ", "")), 8)) * weight
            if bonus > 0:
                agree[plate] += 1
                if is_color and agree[plate] >= AGREEING_READS:
                    return votes, True
                if agree[plate] >= AGREEING_READS + 2:
                    return votes, True
    return votes, False


def recognize_plate(data: bytes) -> str:
    img = _decode(data)
    totals = defaultdict(float)
    try:
        done = False
        candidate_sets = (
            _find_plates(img) + _find_white_plates(img) + _find_yellow_plates(img),
            [img],
        )
        for candidates in candidate_sets:
            for candidate in candidates:
                votes, done = _read(candidate)
                for plate, points in votes.items():
                    totals[plate] += points
                if done:
                    break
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
    if len(re.sub(r"[^A-Z0-9]", "", plate)) < MIN_PLATE_LEN:
        return ""
    return plate