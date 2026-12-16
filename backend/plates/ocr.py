import re

import cv2
import numpy as np
import pytesseract
from django.conf import settings

from .exceptions import InvalidImageError, OcrUnavailableError

if settings.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD

ALLOWED = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

# ---------------------------------------------------------------------------
# Plate patterns, ordered most-specific / highest-priority first.
# 
#
# Rwandan format is #1 because all supplied samples follow it:
#   IT 269 RE  -> 2 letters + 3 digits + 2 letters
#   RC 972 J   -> 2 letters + 3 digits + 1 letter   (yellow motorcycle)
#   RE 263 T   -> 2 letters + 3 digits + 1 letter   (yellow motorcycle)
#   RDF 896 K  -> 3 letters + 3 digits + 1 letter   (green)
#   RAA 553 V  -> 3 letters + 3 digits + 1 letter   (white)
# ---------------------------------------------------------------------------
PLATE_PATTERNS = [
    # Rwanda (top priority)
    (re.compile(r"^(?P<p1>[A-Z]{2,3})(?P<p2>\d{3})(?P<p3>[A-Z]{1,2})$"), 50),
    # UK: AB12 CDE
    (re.compile(r"^(?P<p1>[A-Z]{2})(?P<p2>\d{2})(?P<p3>[A-Z]{3})$"), 40),
    # EU (most common): AB 1234 / ABC 1234
    (re.compile(r"^(?P<p1>[A-Z]{2,3})(?P<p2>\d{3,4})$"), 30),
    # US: ABC 123 / ABC 1234
    (re.compile(r"^(?P<p1>[A-Z]{3})(?P<p2>\d{3,4})$"), 25),
    # Digits first: 12 AB / 123 ABC
    (re.compile(r"^(?P<p1>\d{2,4})(?P<p2>[A-Z]{2,4})$"), 20),
]

# Kept as an alias in case anything else imports it.
RW_PLATE = PLATE_PATTERNS[0][0]


def _decode(data: bytes):
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise InvalidImageError("The file is not a valid image")
    h, w = img.shape[:2]
    if w > 1600:  # phone photos are huge; shrink for speed
        img = cv2.resize(img, (1600, int(h * 1600 / w)), interpolation=cv2.INTER_AREA)
    return img


def _find_plate(img):
    """Return the cropped plate region, or None if no plate-shaped rectangle is found."""
    gray = cv2.bilateralFilter(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 11, 17, 17)
    edges = cv2.Canny(gray, 30, 200)
    contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    area = img.shape[0] * img.shape[1]
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:30]:
        x, y, w, h = cv2.boundingRect(c)
        if h == 0:
            continue
        ratio = w / h
        # 1.0 (not 2.0) so squarish motorcycle plates (RC 972 J) are kept
        if 1.0 <= ratio <= 6.5 and 0.01 * area <= w * h <= 0.6 * area:
            pad = int(0.05 * w)
            y0, x0 = max(y - pad, 0), max(x - pad, 0)
            return img[y0 : y + h + pad, x0 : x + w + pad]
    return None


def _variants(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if w < 600:
        gray = cv2.resize(gray, None, fx=600 / w, fy=600 / w, interpolation=cv2.INTER_CUBIC)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    adaptive = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )
    return [gray, otsu, adaptive, cv2.bitwise_not(otsu)]


def _best_pattern(text: str):
    """Return (match, priority) for the highest-priority pattern that matches."""
    if not text:
        return None, 0
    for pat, priority in PLATE_PATTERNS:
        m = pat.search(text)
        if m:
            return m, priority
    return None, 0


def _score(text: str, conf: float) -> float:
    """Combine OCR confidence + pattern priority + a small length bonus."""
    _, priority = _best_pattern(text)
    return conf + priority + min(len(text), 8)


def _read(img):
    """Try several preprocessing variants and page modes, return the best (text, confidence)."""
    best_text, best_conf, best_score = "", 0.0, -1.0
    for variant in _variants(img):
        for psm in (7, 8):  # 7 = single line, 8 = single word
            config = f"--oem 3 --psm {psm} -c tessedit_char_whitelist={ALLOWED}"
            data = pytesseract.image_to_data(
                variant, config=config, output_type=pytesseract.Output.DICT
            )
            words, confs = [], []
            for text, conf in zip(data["text"], data["conf"]):
                text = text.strip()
                if text and float(conf) >= 0:
                    words.append(text)
                    confs.append(float(conf))
            if not words:
                continue
            text = "".join(words)
            conf = sum(confs) / len(confs)
            score = _score(text, conf)
            if score > best_score:
                best_text, best_conf, best_score = text, conf, score
    return best_text, best_conf


def _format(text: str) -> str:
    """Return the plate number grouped by the matched pattern (or clean text)."""
    clean = re.sub(r"[^A-Z0-9]", "", text).upper()
    if not clean:
        return ""
    m, _ = _best_pattern(clean)
    if not m:
        return clean
    return " ".join(g for g in m.groups() if g)


def recognize_plate(data: bytes) -> tuple[str, float]:
    img = _decode(data)
    candidates = [c for c in (_find_plate(img), img) if c is not None]

    best_text, best_conf, best_score = "", 0.0, -1.0

    try:
        for candidate in candidates:
            text, conf = _read(candidate)
            score = _score(text, conf)
            if text and score > best_score:
                best_text, best_conf, best_score = text, conf, score

    except pytesseract.TesseractNotFoundError as e:
        print("TesseractNotFoundError:", e)
        raise OcrUnavailableError(str(e))

    except Exception as e:
        print("REAL OCR ERROR:", repr(e))
        raise

    return _format(best_text), round(best_conf, 1)