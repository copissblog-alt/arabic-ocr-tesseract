import os
import shutil
import sys
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
from arocr import HIDDEN, ocr  # noqa: E402
from cer import cer  # noqa: E402

IMG = os.path.join(HERE, "images")
TRUTH = open(os.path.join(IMG, "gt.txt"), encoding="utf-8").read()


@unittest.skipUnless(shutil.which("tesseract"), "tesseract not installed")
class OcrTest(unittest.TestCase):
    def check(self, name, limit):
        text, info = ocr(os.path.join(IMG, name))
        self.assertIsNone(HIDDEN.search(text), "hidden bidi marks left in the output")
        self.assertLess(cer(text, TRUTH), limit, f"{name}: {info}")
        return text, info

    def test_small_text_is_upscaled(self):
        _, info = self.check("tajawal-11.png", 0.10)
        self.assertEqual(info["scale"], 2.0)

    def test_big_text_is_left_alone(self):
        _, info = self.check("tajawal-24.png", 0.05)
        self.assertEqual(info["scale"], 1.0)

    def test_rotated_photo_is_deskewed(self):
        _, info = self.check("rot5.png", 0.10)
        self.assertGreater(abs(info["angle"]), 3)

    def test_english_words_survive(self):
        text, _ = ocr(os.path.join(IMG, "tajawal-24.png"))
        self.assertIn("Moyasar", text)
        self.assertIn("بوابة Moyasar", text)      # searchable: no LRM/RLM around it


if __name__ == "__main__":
    unittest.main()
