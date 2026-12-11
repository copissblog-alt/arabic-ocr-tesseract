#!/usr/bin/env python3
"""Arabic OCR with Tesseract, with the settings that measured best.

    python3 arocr.py invoice.png                 # text to stdout
    python3 arocr.py scanned.pdf -o scanned.txt  # every page (pdftoppm at 300 dpi)
    python3 arocr.py photo.jpg --debug           # what it decided: scale, angle

Needs: tesseract-ocr + tesseract-ocr-ara (apt), opencv-python-headless, numpy.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

import cv2
import numpy as np

HIDDEN = re.compile("[؜​-‏‪-‮⁦-⁩﻿]")


def text_height(gray: np.ndarray) -> float:
    """Median height (px) of the line blobs: our proxy for font size."""
    ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    ink = cv2.dilate(ink, np.ones((1, 15), np.uint8))           # join a word into one blob
    n, _, stats, _ = cv2.connectedComponentsWithStats(ink)
    h = [s[cv2.CC_STAT_HEIGHT] for s in stats[1:] if s[cv2.CC_STAT_WIDTH] > 2 * s[cv2.CC_STAT_HEIGHT] and s[cv2.CC_STAT_HEIGHT] > 4]
    return float(np.median(h)) if h else 0.0


def skew_angle(gray: np.ndarray) -> float:
    ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    ink = cv2.dilate(ink, np.ones((3, 25), np.uint8))            # letters -> line blobs
    angles = []
    for c in cv2.findContours(ink, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        (_, _), (w, h), a = cv2.minAreaRect(c)
        if w * h < 2000:
            continue
        if w < h:
            a -= 90
        while a > 45:
            a -= 90
        while a <= -45:
            a += 90
        angles.append(a)
    return float(np.median(angles)) if angles else 0.0


def prepare(path: str, small_px: float = 22, max_skew: float = 1.0) -> tuple[np.ndarray, dict]:
    """Upscale ONLY small text (big text gets worse), deskew beyond 1 degree, no threshold."""
    img = cv2.imread(path)
    if img is None:
        raise ValueError(f"cannot read image: {path}")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    info = {"height": round(text_height(gray), 1), "scale": 1.0, "angle": 0.0}
    if 0 < info["height"] < small_px:
        info["scale"] = 2.0
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    angle = skew_angle(gray)
    if abs(angle) > max_skew:
        h, w = gray.shape
        m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
        gray = cv2.warpAffine(gray, m, (w, h), flags=cv2.INTER_CUBIC, borderValue=255)
        info["angle"] = round(angle, 2)
    return gray, info


def ocr(path: str, lang: str = "ara+eng", psm: int = 3, raw: bool = False, timeout: int = 120) -> tuple[str, dict]:
    if not shutil.which("tesseract"):
        raise RuntimeError("tesseract not found: apt install tesseract-ocr tesseract-ocr-ara")
    if raw:
        src, info = path, {}
    else:
        gray, info = prepare(path)
        fd, src = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        cv2.imwrite(src, gray)
    try:
        out = subprocess.run(["tesseract", src, "-", "-l", lang, "--psm", str(psm)],
                             capture_output=True, text=True, timeout=timeout, check=True).stdout
    finally:
        if not raw:
            os.unlink(src)
    text = HIDDEN.sub("", out)                 # ara+eng wraps every English word in LRM ... RLM
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text, info


def ocr_pdf(path: str, lang: str = "ara+eng", dpi: int = 300) -> str:
    """Scanned PDF only: if you can select its text, use pdftotext instead (exact and fast)."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", path, os.path.join(d, "p")], check=True)
        pages = sorted(f for f in os.listdir(d) if f.endswith(".png"))
        return "\n\f\n".join(ocr(os.path.join(d, p), lang)[0] for p in pages)


def main() -> int:
    ap = argparse.ArgumentParser(description="Arabic OCR with Tesseract")
    ap.add_argument("files", nargs="+")
    ap.add_argument("-l", "--lang", default="ara+eng")
    ap.add_argument("--psm", type=int, default=3)
    ap.add_argument("--raw", action="store_true", help="no preprocessing")
    ap.add_argument("-o", "--out")
    ap.add_argument("--debug", action="store_true")
    a = ap.parse_args()
    chunks = []
    for f in a.files:
        if f.lower().endswith(".pdf"):
            chunks.append(ocr_pdf(f, a.lang))
            continue
        text, info = ocr(f, a.lang, a.psm, a.raw)
        if a.debug:
            print(f"# {f}: text height {info.get('height')}px, scale x{info.get('scale', 1)}, deskew {info.get('angle', 0)} deg", file=sys.stderr)
        chunks.append(text)
    result = "\n\n".join(chunks) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(result)
    else:
        sys.stdout.write(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
