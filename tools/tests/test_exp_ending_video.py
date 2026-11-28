from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "freaks"))

import exp_ending_video as ending
from unpack_disc import file_hash


class EndingVideoTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_adx_header_conversion_preserves_compressed_audio(self):
        head = bytes.fromhex("80000020031204020000bb800001770001f40300")
        compressed = b"unchanged ADX blocks"
        adx = self.write("audio.adx", head + bytes(10) + b"(c)CRI" + compressed)
        sfa = self.root / "audio.sfa"
        ending.prepare_sfa(adx, sfa)
        actual = sfa.read_bytes()
        self.assertEqual(actual[:4], b"\x80\0\x01\x1c")
        self.assertEqual(actual[4:20], head[4:])
        self.assertEqual(actual[0x11A:], b"(c)CRI" + compressed)

    def test_only_sofdec_stream_header_is_accepted(self):
        original = bytearray(3 * ending.SECTOR)
        for index in range(3):
            original[index * ending.SECTOR:index * ending.SECTOR + 4] = ending.PACK
        base = 2 * ending.SECTOR
        original[base + 12:base + 16] = b"\0\0\1\xbf"
        original[base + 32:base + 56] = ending.METADATA
        path = self.write("ending.sfd", original)
        ending.set_playback_version(path)
        result = path.read_bytes()
        self.assertTrue(ending.sofdec_header(result))
        self.assertEqual(result[base + 56:base + 58], b"\x02\x15")
        self.assertEqual(result[base + 96:base + 128], ending.EXP_VERSION)
        original[base + 44] = ord("2")
        path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "SofdecStream"):
            ending.set_playback_version(path)

    def test_publication_rejects_changed_candidate(self):
        new = self.write("temp.sfd", b"complete")
        final = self.write("ending.sfd", b"previous")
        row = {"size": new.stat().st_size, "sha256": file_hash(new)}
        new.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "publication"):
            ending.publish(new, final, row)
        self.assertEqual(final.read_bytes(), b"previous")
        new.write_bytes(b"complete")
        ending.publish(new, final, row)
        self.assertEqual(final.read_bytes(), b"complete")
        self.assertFalse(new.exists())

    def test_timestamp_counts_picture_prefix_split_across_packs(self):
        def video_pack(payload):
            header = ending.PACK + bytes(8) + b"\0\0\1\xe0"
            header += (12 + len(payload)).to_bytes(2, "big") + b"\xff" * 9 + b"\x60\x2e\x0f"
            return (header + payload).ljust(ending.SECTOR, b"\xff")

        path = self.write("split.sfd", bytes(3 * ending.SECTOR) +
                          video_pack(b"sequence\0\0") + video_pack(b"\1\0data\0\0\1\0picture") +
                          b"\0\0\1\xb9".ljust(ending.SECTOR, b"\xff"))
        self.assertEqual(ending.timestamp_video(path), 2)
        actual = path.read_bytes()
        for index, frame in ((3, 0), (4, 1)):
            at = index * ending.SECTOR + 25
            self.assertEqual(actual[at:at + 5], ending.pts(frame))


if __name__ == "__main__":
    unittest.main()
