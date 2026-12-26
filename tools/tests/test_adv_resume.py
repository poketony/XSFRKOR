import struct
import sys
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools/freaks"))

import adv_resume as resume
from adv_format import parse, rebuild
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import (UC_MIPS_REG_GP, UC_MIPS_REG_PC, UC_MIPS_REG_RA, UC_MIPS_REG_S1,
                               UC_MIPS_REG_SP, UC_MIPS_REG_V0)
from verify_codecs import Native


ADV = REPO / "unpacked/ADV"
READER = 0x1400000


@unittest.skipUnless((ADV / "ADV.ELF").is_file(), "Prepared ADV originals required")
class ResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = (ADV / "ADV.ELF").read_bytes()
        cls.patched = resume.install(cls.original)

    def setUp(self):
        self.m = Native(self.patched)
        self.uc = self.m.uc
        self.uc.reg_write(UC_MIPS_REG_GP, self.m.elf.gp)
        self.uc.reg_write(UC_MIPS_REG_SP, self.m.STACK)

    def put(self, address, word):
        self.uc.mem_write(address, struct.pack("<I", word))

    def get(self, address):
        return struct.unpack("<I", self.uc.mem_read(address, 4))[0]

    def until(self, entry, stop, count):
        def done(uc, *_):
            uc.emu_stop()

        hook = self.uc.hook_add(UC_HOOK_CODE, done, begin=stop, end=stop)
        try:
            self.uc.emu_start(entry, self.m.STOP, count=count)
        finally:
            self.uc.hook_del(hook)
        self.assertEqual(self.uc.reg_read(UC_MIPS_REG_PC), stop)

    def loaded(self, data, offset, *, mode=1, command=resume.SCEN_READ, ready=True,
               destination=resume.SCRIPT, size=None, file_offset=0):
        self.uc.mem_write(resume.SCRIPT, data)
        self.put(resume.STATE, (resume.SCRIPT + offset) & 0xFFFFFFFF)
        gp = self.m.elf.gp
        self.put(gp - 0x7A44, mode)
        self.put(gp - 0x7C64, destination)
        self.put(gp - 0x7C60, file_offset)
        self.put(gp - 0x7C5C, len(data) if size is None else size)
        self.put(READER, command)
        self.put(READER + 4, 1)
        self.uc.reg_write(UC_MIPS_REG_S1, READER)

        def poll(uc, *_):
            uc.reg_write(UC_MIPS_REG_V0, int(ready))
            uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))

        # The CD read has already filled RAM; stub only the I/O poll result.
        hook = self.uc.hook_add(UC_HOOK_CODE, poll, begin=0x116E90, end=0x116E90)
        try:
            self.until(0x114C5C, resume.READ_EPILOGUE, 1_000_000)
        finally:
            self.uc.hook_del(hook)
        self.assertEqual(self.uc.reg_read(UC_MIPS_REG_V0), int(not ready))
        self.assertEqual(self.get(READER), command + (0x11 if ready else 0))
        self.assertEqual(bytes(self.uc.mem_read(resume.SCRIPT, len(data))), data)
        return self.get(resume.STATE)

    def test_original_and_relocated_message_and_choice_boundaries(self):
        for index in range(7):
            data = (ADV / "DAT00" / f"SCEN{index:02}.DAT").read_bytes()
            commands, _ = parse(data)
            sample = [next(c for c in commands if c.opcode == op) for op in (9, 10)] + [commands[-1]]
            for c in sample:
                with self.subTest(index=index, opcode=c.opcode):
                    self.assertEqual(self.loaded(data, c.offset), resume.SCRIPT + c.offset)
                    if c.text_start is not None:
                        self.assertEqual(self.loaded(data, c.text_end - 1), resume.SCRIPT + c.offset)

        old = b"\x09\x00ABC\x00\x09\x00DEF\x00\x1e"
        new, _ = rebuild(old, {0: "ABCDEFG"})
        self.assertEqual(self.loaded(new, 6), resume.SCRIPT)
        # The recovered pointer reaches the game's unmodified opcode lookup.
        self.until(0x12DC08, 0x12DC70, 100)
        self.assertEqual(self.uc.reg_read(UC_MIPS_REG_V0), 0x12E7B8)

    def test_suspended_selection_uses_saved_rows_not_the_containing_opcode(self):
        self.put(resume.STATE + 4, 1)
        self.put(resume.CHOICES + 4, 3)
        for index, label in enumerate((b"First", b"Old", b"Last")):
            self.uc.mem_write(resume.CHOICES + 8 + 128 * index, label + b"\0")
        selection = b"\x0a\x03" + bytes(6) + b"First\nNew\nLast\0"
        prefix = b"\x09\x00" + b"A" * 60 + b"\0\x0d\x1c\x00"
        for shift in (-48, -11, -2, 0, 5):
            with self.subTest(shift=shift):
                pc = self.loaded(prefix + selection, len(prefix) + shift)
                self.assertEqual(pc, resume.SCRIPT + len(prefix))
                self.until(0x12DC08, 0x12DC70, 100)
                self.assertEqual(self.uc.reg_read(UC_MIPS_REG_V0), 0x12E938)
        self.assertEqual(self.loaded(prefix + selection * 2, 1), 0)
        self.assertEqual(self.loaded(prefix + selection.replace(b"Last", b"Other"), 1), 0)
        self.assertEqual(self.loaded(prefix + selection[:-1], 1), 0)
        self.assertEqual(self.loaded(prefix + bytes([0x1a]) * 300 + selection, 1), 0)

    def test_resume_only_after_the_matching_read(self):
        data = b"\x09\x00A\x00\x1e"
        for kwargs in ({"mode": 0}, {"command": resume.SCEN_READ + 4}, {"ready": False}):
            self.assertEqual(self.loaded(data, 2, **kwargs), resume.SCRIPT + 2)
        for mode in range(1, 5):
            self.assertEqual(self.loaded(data, 2, mode=mode), resume.SCRIPT)

    def test_malformed_or_non_text_offset_uses_native_abort(self):
        data = b"\x08\x00\x00\x09\x00A\x00\x1e"
        for offset, kwargs in ((1, {}), (len(data), {}), (-1, {}),
                               (0, {"destination": resume.SCRIPT + 4}),
                               (0, {"file_offset": 2}), (0, {"size": 0}),
                               (0, {"size": resume.SCRIPT_LIMIT + 1}),
                               (3, {"size": 6})):
            with self.subTest(offset=offset, kwargs=kwargs):
                self.assertEqual(self.loaded(data, offset, **kwargs), 0)
                self.uc.reg_write(UC_MIPS_REG_RA, self.m.STOP)
                self.uc.emu_start(0x12DC08, self.m.STOP, count=100)
                self.assertEqual(self.uc.reg_read(UC_MIPS_REG_PC), self.m.STOP)
                self.assertEqual(self.uc.reg_read(UC_MIPS_REG_V0) & 0xFFFFFFFF, 0xFFFFFFFF)
                self.assertEqual(self.uc.reg_read(UC_MIPS_REG_SP), self.m.STACK)

    def test_control_argument_and_sfx_count_are_not_text_endings(self):
        data = bytes.fromhex("0e 00 01 11 22 33 44 09 00 03 00 82 a0 41 00 1e")
        self.assertEqual(self.loaded(data, 12), resume.SCRIPT + 7)
        self.assertEqual(self.loaded(data, 15), resume.SCRIPT + 15)
        self.assertEqual(self.loaded(b"\x27", 0), 0)

    def test_patch_preserves_original_segments_and_save_routines(self):
        phoff = struct.unpack_from("<I", self.original, 28)[0]
        self.assertEqual(self.original[phoff:phoff + 96], self.patched[phoff:phoff + 96])
        kind, offset, base, paddr, filesz, memsz, flags, align = struct.unpack_from(
            "<8I", self.patched, phoff + 96)
        self.assertEqual((kind, paddr, filesz, flags), (1, base, memsz, 5))
        self.assertGreaterEqual(offset, len(self.original))
        self.assertEqual((offset % align, base % align), (0, 0))
        self.assertGreater(base, resume.OLD_HEAP + 16)
        self.assertGreaterEqual(self.get(resume.HEAP_BREAK), base + memsz)
        permitted = {44, *range(phoff + 96, phoff + 128)}
        for address, size in ((resume.READ_COMMIT, 8), (resume.DISPATCH_ENTRY, 8),
                              (resume.HEAP_CALL, 4), (resume.HEAP_BREAK, 4)):
            at = self.m.elf.offset(address)
            permitted.update(range(at, at + size))
        self.assertTrue(all(n in permitted for n, (a, b) in enumerate(zip(self.original, self.patched))
                            if a != b))


if __name__ == "__main__":
    unittest.main()
