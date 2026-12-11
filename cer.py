#!/usr/bin/env python3
"""Measure OCR quality on YOUR images before trusting any "improvement".

    python3 cer.py truth.txt image1.png image2.png
CER = characters to fix / length of the true text (lower is better).
"""
import re
import sys
import time
import unicodedata

from arocr import ocr


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip()


def distance(a: str, b: str) -> int:
    try:
        from rapidfuzz.distance import Levenshtein
        return Levenshtein.distance(a, b)
    except ImportError:                       # plain DP, fine for a page of text
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i]
            for j, cb in enumerate(b, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            prev = cur
        return prev[-1]


def cer(got: str, truth: str) -> float:
    t = norm(truth)
    return distance(norm(got), t) / max(1, len(t))


if __name__ == "__main__":
    truth = open(sys.argv[1], encoding="utf-8").read()
    print(f"{'image':28} {'raw ara':>8} {'raw ara+eng':>12} {'arocr':>8}  time")
    for img in sys.argv[2:]:
        r1 = cer(ocr(img, "ara", raw=True)[0], truth)
        r2 = cer(ocr(img, "ara+eng", raw=True)[0], truth)
        t = time.time()
        r3 = cer(ocr(img)[0], truth)
        print(f"{img[-28:]:28} {r1*100:7.1f}% {r2*100:11.1f}% {r3*100:7.1f}%  {time.time()-t:.2f}s")
