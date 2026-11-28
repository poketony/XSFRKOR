"""Expand only EXP's G2 and Segment labels, paired with their rebuilt TXT."""

import struct

from elf_probe import Elf
from unpack_disc import require


def quest_words():
    # 36 records: Subject +8 bytes, Locate +8; message slots keep their sizes.
    patches = {
        0x2299BC: (0x34849500, 0x34849740),
        0x229A18: (0x34C69500, 0x34C69740),
        0x229B3C: (0x26100B40, 0x26100B50),
    }
    old_offsets = (0x19, 0x2A, 0x3B, 0x13C, 0x23D, 0x33E, 0x73F)
    for site, old, new in zip(
            (0x229A9C, 0x229AB8, 0x229AD4, 0x229AF0, 0x229B0C, 0x229B28, 0x229B40),
            old_offsets, (0x21, 0x3A, 0x4B, 0x14C, 0x24D, 0x34E, 0x74F), strict=True):
        patches[site] = (0x24C60000 | old, 0x24C60000 | new)
    for site, old, new in zip(
            (0x22B078, 0x22B0AC, 0x22B190, 0x22B258, 0x22B1E8, 0x22BBDC, 0x22BB9C),
            old_offsets, (0x21, 0x3A, 0x4B, 0x14C, 0x24D, 0x34E, 0x74F), strict=True):
        patches[site] = (0x24C60000 | old, 0x24C60000 | new)

    # Each renderer computes a record offset between its original register
    # setup and queue call. Keep the arguments and intervening delay slots.
    readers = (
        (0x22B024, (0, 8, 16, 20, 24), (0x00031040, 0x00431021, 0x00023100, 0x00C23023, 0x00063180),
         (0x24020B50, 0x00620019, 0, 0, 0x00003012)),
        (0x22BB68, (0, 16, 28, 32, 40), (0x00081040, 0x00483021, 0x00061100, 0x00461023, 0x00021180),
         (0x24020B50, 0x01020019, 0, 0, 0x00001012)),
        (0x22BBB0, (0, 8, 16, 24, 32), (0x00081040, 0x00481021, 0x00021900, 0x00621823, 0x00031980),
         (0x24020B50, 0x01020019, 0, 0, 0x00001812)),
    )
    common = (0x00021840, 0x00621821, 0x00031100, 0x00431023, 0x00021180)
    replacement = (0x24030B50, 0x00430019, 0, 0, 0x00001012)
    readers += tuple((site, (0, 8, 16, 20, 24), common, replacement)
                     for site in (0x22B054, 0x22B088, 0x22B16C, 0x22B1C4, 0x22B234))
    for base, sites, old, new in readers:
        patches.update((base + offset, (before, after))
                       for offset, before, after in zip(sites, old, new, strict=True))
    return patches


def treasure_words():
    # The 18 expanded records still fit within one 4 KiB arena.
    return {
        0x22CD10: (0x24040AE6, 0x24040D80), 0x22CD50: (0x24060AE6, 0x24060D80),
        0x22CDB0: (0x00111080, 0x00111040), 0x22CDC0: (0x00028140, 0x00028180),
        0x22CDC8: (0x02028023, 0), 0x22CDEC: (0x24C60011, 0x24C60019),
        0x22CE0C: (0x24C60022, 0x24C60032),
        0x22D6A4: (0x00151080, 0x00151040), 0x22D6B4: (0x00021940, 0x00021980),
        0x22D6BC: (0x00621823, 0), 0x22D6D0: (0x24C60011, 0x24C60019),
        0x22D6FC: (0x00151080, 0x00151040), 0x22D70C: (0x00023140, 0x00023180),
        0x22D714: (0x00C23023, 0), 0x22DF68: (0x00021880, 0x00021840),
        0x22DF78: (0x00031140, 0x00031180), 0x22DF7C: (0x00431023, 0),
        0x22DF88: (0x24C60022, 0x24C60032),
    }


def patch(data, expanded):
    elf, output = Elf(data), bytearray(data)
    words = {}
    if "iwase/QuestMes.txt" in expanded:
        words.update(quest_words())
    if "iwase/Treasure.txt" in expanded:
        words.update(treasure_words())
        normal = b"$init;$bg2;$shadow+1,+3,000000;$colc0c0c0;$zoom12;"
        narrow = b"\x0b\x0d\x02$shadow+1,+3,000000;\x0c\xc0\xc0\xc0$zoom10,12;$han1;$prop1;"
        for address, span, suffix in ((0x684BB0, 0x38, b""), (0x684C28, 0x40, b"$xx0,20;")):
            at = elf.offset(address)
            old, new = normal + suffix, narrow + suffix
            require(len(new) < span and data[at:at + span] == old.ljust(span, b"\0"),
                    f"EXP Segment label style slot differs at {address:08X}")
            output[at:at + span] = new.ljust(span, b"\0")
    for address, (before, after) in words.items():
        at = elf.offset(address)
        require(struct.unpack_from("<I", data, at)[0] == before,
                f"EXP wide field instruction differs at {address:08X}")
        struct.pack_into("<I", output, at, after)
    return bytes(output)
