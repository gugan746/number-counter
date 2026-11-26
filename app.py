"""
4-Digit Number Repetition Counter (image upload version)

Upload screenshots/photos containing 4-digit numbers.
The app reads the numbers with OCR, lets you review/fix them,
then counts repeats across ALL images.
"""
import re
from collections import Counter

import cv2
import numpy as np
import pytesseract
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100 MB per request

DIGITS_CONFIG = "-c tessedit_char_whitelist=0123456789"


TARGET_WIDTH = 1080  # digits read best at roughly this scale for phone screenshots


def load_gray(img_bytes):
    arr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Not a readable image")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if w != TARGET_WIDTH:
        interp = cv2.INTER_AREA if w > TARGET_WIDTH else cv2.INTER_CUBIC
        gray = cv2.resize(gray, None, fx=TARGET_WIDTH / w, fy=TARGET_WIDTH / w, interpolation=interp)
    return gray


def make_variants(gray):
    """Two cleaned-up versions of the image: plain grayscale and Otsu black/white."""
    otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    if np.mean(otsu) < 127:  # light text on dark background -> invert
        otsu = cv2.bitwise_not(otsu)
        gray = cv2.bitwise_not(gray)
    pad = lambda im: cv2.copyMakeBorder(im, 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=255)
    return {"otsu": pad(otsu), "gray": pad(gray)}


def read_numbers(img_bytes):
    """
    Run several OCR passes, keep the result the passes agree on most.
    Returns (numbers, odd_tokens, confident).
    """
    variants = make_variants(load_gray(img_bytes))
    runs = []
    for vname, im in variants.items():
        for psm in (6, 11, 4):
            text = pytesseract.image_to_string(im, config=f"--psm {psm} {DIGITS_CONFIG}")
            tokens = re.findall(r"\d+", text)
            runs.append(([t for t in tokens if len(t) == 4], [t for t in tokens if len(t) != 4]))

    counters = [Counter(r[0]) for r in runs]

    def consensus(i):
        # how much of this run's multiset is confirmed by the other runs
        return sum(sum((counters[i] & counters[j]).values()) for j in range(len(runs)) if j != i)

    best = max(range(len(runs)), key=lambda i: (len(runs[i][0]), consensus(i)))
    best_nums, odd = runs[best]
    agree = sum(sorted(r[0]) == sorted(best_nums) for r in runs)
    confident = agree >= 4 and len(best_nums) > 0  # at least 4 of 6 passes match
    return best_nums, odd, confident


def analyze(numbers):
    """Your original counting logic."""
    frequency = Counter(numbers)
    repeated = sorted(
        ((n, c) for n, c in frequency.items() if c >= 2),
        key=lambda x: (-x[1], x[0]),
    )
    return {
        "repeated": [{"number": n, "count": c} for n, c in repeated],
        "total": len(numbers),
        "unique": len(frequency),
        "repeated_count": len(repeated),
        "once": sum(1 for c in frequency.values() if c == 1),
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/extract", methods=["POST"])
def extract():
    results = []
    for f in request.files.getlist("images"):
        try:
            nums, odd, confident = read_numbers(f.read())
            results.append({"name": f.filename, "numbers": nums, "odd": odd, "confident": confident})
        except Exception as e:
            results.append({"name": f.filename, "numbers": [], "odd": [], "confident": False, "error": str(e)})
    return jsonify(results)


@app.route("/analyze", methods=["POST"])
def analyze_route():
    data = request.get_json(force=True)
    # Accept "per image" groups so we can show where each repeat came from
    groups = data.get("groups", [])
    all_numbers, where = [], {}
    for g in groups:
        for n in re.findall(r"\b\d{4}\b", " ".join(g.get("numbers", []))):
            all_numbers.append(n)
            where.setdefault(n, []).append(g.get("name", "?"))
    result = analyze(all_numbers)
    for item in result["repeated"]:
        item["images"] = where[item["number"]]
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
