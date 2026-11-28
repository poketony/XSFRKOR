import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "freaks"))

import exp_font


class ExpFixedFontTests(unittest.TestCase):
    def test_locked_fonts_and_mapping(self):
        mapping, fonts, report = exp_font.fixed_font({"\uac00", "\uac01"})
        self.assertEqual(mapping, {"\uac00": b"\xb0\xa1", "\uac01": b"\xb0\xa2"})
        self.assertEqual(tuple(hashlib.sha256(data).hexdigest() for data in fonts), exp_font.FIXED_HASHES)
        self.assertEqual(report["characters"], 2)

    def test_unsupported_character_fails_instead_of_moving_a_glyph(self):
        with self.assertRaisesRegex(ValueError, "retail font does not contain"):
            exp_font.fixed_font({"\uac02"})

    def test_japanese_collision_reports_location(self):
        with self.assertRaisesRegex(ValueError, "B0A1 at SCRIPT:1"):
            exp_font.require_fixed_safe(b"A\xb0\xa1,", "SCRIPT:1")
        exp_font.require_fixed_safe(b"\xa3\xbf\xc9\xa1\xa1\xa4", "SCRIPT:1")


if __name__ == "__main__":
    unittest.main()
