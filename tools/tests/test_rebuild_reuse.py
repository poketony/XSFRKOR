import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "freaks"))

import rebuild_pipeline as pipeline
from unpack_contents import digest


class RebuildReuseTests(unittest.TestCase):
    def setUp(self):
        storage = TemporaryDirectory()
        self.addCleanup(storage.cleanup)
        self.root = Path(storage.name)
        work = patch.object(pipeline, "WORK", self.root / ".build-cache")
        work.start()
        self.addCleanup(work.stop)

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def seed(self, name="EXP/EXP.ELF", details=None):
        raw = b"verified output"
        rows = [{"path": name, "size": len(raw), "sha256": digest(raw)}]
        report = {"outputs": rows, "units": {}}
        for unit, keys in pipeline.UNIT_REPORTS.items():
            report["units"][unit] = {"inputs_sha256": unit, "outputs": [name] if unit == "exp" else []}
            report.update(dict.fromkeys(keys, {}))
        report.update(details or {})
        encoded = json.dumps(report).encode("utf-8")
        self.put(".build-cache/evidence/pipeline-rebuild.json", encoded)
        self.put("build.json", json.dumps({
            "format": pipeline.OUTPUT_FORMAT,
            "report_sha256": digest(encoded), "outputs": rows,
        }).encode("utf-8"))
        return report

    def test_matching_success_skips_plan(self):
        report = self.seed()
        self.put("rebuilt/EXP/EXP.ELF", b"verified output")
        jobs = dict.fromkeys(pipeline.UNIT_REPORTS, lambda: self.fail("planned again"))
        fingerprints = {unit: unit for unit in jobs}
        with patch.object(pipeline, "REPO", self.root), patch.object(pipeline.prepare_originals, "check") as originals, \
             patch.object(pipeline, "input_fingerprints", return_value=fingerprints), \
             patch.object(pipeline, "workspace_jobs", return_value=jobs):
            self.assertEqual(pipeline.execute("rebuild", workspace=self.root), report)
            originals.assert_called_once()

    def test_missing_changed_and_partial_outputs_prevent_reuse(self):
        previous = self.seed()
        get = lambda digest="exp": pipeline.reusable_rows(self.root, previous, "exp", digest)
        self.assertIsNone(get())
        self.put("rebuilt/EXP/EXP.ELF", b"tampered output")
        self.assertIsNone(get())
        self.put("rebuilt/EXP/EXP.ELF", b"verified output")
        self.assertEqual(get(), previous["outputs"])
        self.assertIsNone(get("new input"))
        self.put("rebuilt/EXP/EXP.ELF.partial", b"unfinished")
        self.assertIsNone(get())
        self.assertEqual(pipeline.reusable_rows(self.root, previous, "mini", "mini"), [])

    def test_only_changed_unit_is_published_with_reused_outputs(self):
        self.seed(details={
            "adv": [], "database": {"changed": [], "moved": []}, "graphics": [],
            "mini": {"system": {"changed": []}, "dictionary": {"changed": []}, "font": {"characters": 0},
                     "graphics": {"rebuild": {"changed": []}}, "campaign": {"solo": 0, "versus": 0, "alphabet": 0}},
            "exp": {"scripts": [], "txd": [], "fields": [], "batdat": {"changed": []}, "movies": [],
                    "executable": {"changed": [], "paired_ov02": False}, "movie_loader_patched": False,
                    "slot_writer_patched": False},
        })
        untouched = self.put("rebuilt/EXP/EXP.ELF", b"verified output")
        jobs = dict.fromkeys(pipeline.UNIT_REPORTS, lambda: self.fail("unrelated unit rebuilt"))
        jobs["exp_graphics"] = lambda: ({"EXP/FILES/yosikawa/obj01.xtx": b"new"}, {}, {"exp_graphics": {}})
        fingerprints = {unit: unit for unit in jobs}
        fingerprints["exp_graphics"] += "-updated"
        written = []

        def write(path, data):
            name = path.relative_to(self.root).as_posix()
            written.append(name)
            self.put(name, data)

        with patch.object(pipeline, "REPO", self.root), \
             patch.object(pipeline.prepare_originals, "check"), \
             patch.object(pipeline, "input_fingerprints", return_value=fingerprints), \
             patch.object(pipeline, "workspace_jobs", return_value=jobs), patch.object(pipeline, "write_generated", write):
            report = pipeline.execute("rebuild", workspace=self.root)
        self.assertEqual(written, ["rebuilt/EXP/FILES/yosikawa/obj01.xtx",
                                   ".build-cache/evidence/pipeline-rebuild.json", "build.json"])
        self.assertEqual(report, pipeline.last_success(self.root))
        self.assertEqual([row["path"] for row in report["outputs"]], ["EXP/EXP.ELF", "EXP/FILES/yosikawa/obj01.xtx"])
        self.assertEqual(untouched.read_bytes(), b"verified output")

    def test_bad_metadata_and_paths_prevent_reuse(self):
        previous = self.seed("../escape.bin")
        self.put("escape.bin", b"verified output")
        self.assertIsNone(pipeline.reusable_rows(self.root, previous, "exp", "exp"))
        self.seed()
        self.put("rebuilt/EXP/EXP.ELF", b"verified output")
        self.put(".build-cache/evidence/pipeline-rebuild.json", b"{}")
        self.assertIsNone(pipeline.last_success(self.root))
        self.put("build.json", b'{"format":"FREAKS-ASSET-OUTPUTS-v1","outputs":[]}')
        self.assertIsNone(pipeline.last_success(self.root))

    def test_input_fingerprint_tracks_text_png_tools_and_fonts(self):
        self.put("Rebuild.bat", b"bat")
        self.put("tools/rebuild_assets.py", b"entry")
        self.put("tools/requirements.txt", b"pins")
        font = self.put("font.ttf", b"font bytes")
        with patch.object(pipeline, "DEFAULT_FONTS", {"shared": font}):
            def fingerprint():
                return pipeline.input_fingerprints(self.root, None)

            initial = fingerprint()
            override = pipeline.input_fingerprints(self.root, font)
            self.assertNotEqual(initial["shared"], override["shared"])
            self.assertEqual(initial["exp_graphics"], override["exp_graphics"])
            self.put("graphics/art.psd", b"not a build input")
            self.assertEqual(initial, fingerprint())
            ending = pipeline.exp_ending_video
            mp4 = self.put(ending.INPUT, b"edited video")
            with patch.object(ending, "tool_stamp", return_value={"ffmpeg": ("test", 1, 1)}):
                after = fingerprint()
                self.assertEqual({unit for unit in initial if initial[unit] != after[unit]}, {ending.UNIT})
                subs = pipeline.exp_ending_subtitles
                srt = self.put(subs.INPUT, b"subtitle")
                with_srt = fingerprint()
                self.assertEqual({unit for unit in after if after[unit] != with_srt[unit]}, {ending.UNIT})
                self.put(subs.FONT_DIR + "/a_yeseo.ttf", b"subtitle font")
                with_font = fingerprint()
                self.assertEqual({unit for unit in with_srt if with_srt[unit] != with_font[unit]}, {ending.UNIT})
                srt.unlink()
                self.assertEqual(fingerprint(), after)
            mp4.unlink()
            for name, expected in (
                ("text/EXP/test.txt", {"exp"}), ("graphics/EXP/art_KOR.png", {"exp_graphics"}),
                ("graphics/MINI_054_KOR.png", {"mini"}), ("text/MINI_SYSTEM.txt", {"mini"}),
                ("text/DATABASE.txt", {"shared"}), ("tools/freaks/exp_runtime.py", {"exp"}),
                ("tools/build_data/exp/graphics-selection.json", {"exp_graphics"}),
                ("tools/freaks/build.py", set(initial)), ("tools/build_data/table.json", set(initial)),
                ("font.ttf", {"shared"}),
            ):
                last = fingerprint()
                self.put(name, b"new contents")
                current = fingerprint()
                self.assertEqual({u for u in last if last[u] != current[u]}, expected, name)


if __name__ == "__main__":
    unittest.main()
