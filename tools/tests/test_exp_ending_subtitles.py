from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "freaks"))

import exp_ending_subtitles as sub


class FontMetrics:
    def getlength(self, value):
        return 18 * len(value)


class EndingSubtitleTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.srt, self.ass = root / "test.srt", root / "test.ass"

    def write(self, body, start="00:00:00,034", end="00:00:00,100"):
        self.srt.write_text(f"1\n{start} --> {end}\n{body}\n", encoding="utf-8-sig")

    def overlay(self, body):
        self.write(body)
        coverage = frozenset(map(ord, body))
        with patch.object(sub, "load_font", return_value=(FontMetrics(), coverage)):
            count = sub.build_ass(self.srt, self.ass, 1)
        self.assertEqual(count, 1)
        return self.ass.read_text(encoding="utf-8-sig")

    def test_ass_routes_fonts_and_scales_only_regular_spaces(self):
        text = self.overlay("\uac00,\ub098. ABC?!\u3000\ub2e4\n[VERT] \uc138\ub85c \uc790\ub9c9")
        self.assertIn(r"{\fnKoreanYSB}" + "\uac00,\ub098.", text)
        self.assertIn(r"{\fnReishoreiryu\fscx65}\h{\fscx100}", text)
        self.assertIn(r"{\fnReishoreiryu}ABC?!" + "\u3000", text)
        self.assertIn("Style: Vertical,Dotum,23,", text)
        self.assertIn(r"\pos(478,20)", text)
        self.assertIn(",0.5,0,1,1.25,1,", text)
        self.assertNotIn("XenoSpread", text)

    def test_horizontal_size_and_anchors_match_native_cutscene(self):
        text = self.overlay("\uac00\n\ub098")
        self.assertIn("Style: Ending,KoreanYSB,21,", text)
        self.assertIn(r"\pos(256,412)", text)
        self.assertIn(r"\pos(256,434)", text)

    def test_srt_timestamps_stay_in_video_and_snap_to_frames(self):
        self.write("\uac00")
        self.assertEqual(sub.read_cues(self.srt, 1)[0][:2], ("0:00:00.06", "0:00:00.10"))
        self.write("\uac00", end="00:00:01,800")
        with self.assertRaisesRegex(ValueError, "outside"):
            sub.read_cues(self.srt, 1)

    def test_too_many_rows_and_overlong_row_fail(self):
        for text, error in [("\uac00\n\ub098\n\ub2e4", "two horizontal rows"),
                            ("\uac00" * 35, "too wide"), ("[VERT] " + "\uac00" * 30, "below")]:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                self.overlay(text)
        self.assertFalse(self.ass.exists())

    def test_unsupported_glyph_is_reported_without_fallback(self):
        self.write("\u2605")
        with patch.object(sub, "load_font", return_value=(FontMetrics(), frozenset())):
            with self.assertRaisesRegex(ValueError, "Reishoreiryu lacks"):
                sub.build_ass(self.srt, self.ass, 1)


if __name__ == "__main__":
    unittest.main()
