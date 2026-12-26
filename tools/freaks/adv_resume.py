"""Recover stale Xenocomi text positions after the original SCEN read completes."""

import struct

from adv_format import CONTROL_SIZES, SCRIPT_LIMIT, SIZES, require
from elf_probe import Elf


READ_COMMIT = 0x114C78
READ_EPILOGUE = 0x114C84
SCEN_READ = 0x136145
SCEN_READY = SCEN_READ + 0x11
DISPATCH_ENTRY = 0x12DC58
DISPATCH_OPCODE = 0x12DC60
DISPATCH_ABORT = 0x12DCEC
SCRIPT = 0x84AF00
STATE = SCRIPT - 0x140
OLD_HEAP = 0x8DB6F0
HEAP_CALL = 0x100188
HEAP_BREAK = 0x17BE88
TABLE_OFFSET = 0x300
CHOICES = 0x84A9B0  # 0x1317C8 restores count at +4, eight rows at +8 (stride 128).
CHOICE_RADIUS = 256
A2, A3, T8, T9 = 6, 7, 24, 25

Z, V0, V1, A0, A1, T0, T1, T2, T3, T4, T5, T6, T7, S0, S1, GP = (
    0, 2, 3, 4, 5, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 28)


def i(op, rt, rs, value):
    return op << 26 | rs << 21 | rt << 16 | value & 0xFFFF


def r(op, rd, rs, rt):
    return rs << 21 | rt << 16 | rd << 11 | op


def j(address):
    return 0x08000000 | address >> 2


class Code:
    def __init__(self):
        self.words, self.labels, self.branches = [], {}, []

    def emit(self, *words):
        self.words.extend(words)

    def address(self, reg, address):
        self.emit(i(15, reg, Z, address >> 16), i(13, reg, reg, address))

    def label(self, name):
        self.labels[name] = len(self.words)

    def branch(self, op, rs, rt, target, delay=0):
        self.branches.append((len(self.words), target))
        self.emit(i(op, rt, rs, 0), delay)

    def pack(self):
        for at, target in self.branches:
            self.words[at] |= (self.labels[target] - at - 1) & 0xFFFF
        return struct.pack(f"<{len(self.words)}I", *self.words)


def payload(base):
    c = Code()
    c.address(T4, SCEN_READY)
    c.branch(5, V1, T4, "commit", i(35, T5, GP, -0x7A44))
    c.branch(4, T5, Z, "commit")
    c.address(T0, STATE)
    c.address(T3, SCRIPT)
    c.emit(i(35, T4, GP, -0x7C64), i(35, T6, GP, -0x7C60))
    c.branch(5, T4, T3, "abort", i(35, T1, GP, -0x7C5C))
    c.branch(5, T6, Z, "abort")
    c.emit(i(15, T5, Z, SCRIPT_LIMIT >> 16), r(0x2B, T6, T5, T1))
    c.branch(5, T6, Z, "abort", r(0x21, T1, T3, T1))
    c.emit(i(35, T2, T0, 0), r(0x2B, T6, T2, T3))
    c.branch(5, T6, Z, "abort", r(0x2B, T6, T2, T1))
    c.branch(4, T6, Z, "abort")
    c.address(A0, base + TABLE_OFFSET)
    c.address(A1, base + TABLE_OFFSET + len(SIZES))
    # A suspended selection (0x12E998) must resume at opcode 10, even if the
    # old offset now lands on an apparently valid message or control command.
    c.emit(i(37, A2, T0, 4), i(9, A2, A2, -1))
    c.branch(5, A2, Z, "command", i(9, A2, Z, 0))
    c.address(A3, CHOICES)
    c.emit(i(35, A2, A3, 4), i(9, T6, A2, -1), i(11, T6, T6, 8))
    c.branch(4, T6, Z, "abort", i(9, A3, Z, 0))

    # Scan the actual loaded data, never the stale pointer or a guessed opcode.
    # T1=end, T2=saved PC, T3=command start, T4=next command, T5=opcode.
    c.label("command")
    c.emit(i(36, T5, T3, 0), i(11, T6, T5, len(SIZES)))
    c.branch(4, T6, Z, "abort")
    c.emit(r(0x21, T6, A0, T5), i(36, T6, T6, 0))
    c.branch(5, T6, Z, "check", r(0x21, T4, T3, T6))
    c.branch(4, T5, Z, "text", i(9, T4, T3, 1))
    c.emit(i(9, T6, Z, 9))
    c.branch(4, T5, T6, "text", i(9, T4, T3, 2))
    c.emit(i(9, T6, Z, 10))
    c.branch(4, T5, T6, "choice", i(9, T7, T3, 1))
    # The only remaining variable-size opcode is SFX: 3 + count * 4.
    c.emit(r(0x2B, T6, T4, T1))
    c.branch(4, T6, Z, "abort")
    c.emit(i(36, T6, T4, 0), (T6 << 16) | (T6 << 11) | (2 << 6),
           i(9, T4, T4, 1))
    c.branch(4, Z, Z, "check", r(0x21, T4, T4, T6))

    c.label("choice")
    c.emit(r(0x2B, T6, T7, T1))
    c.branch(4, T6, Z, "abort")
    c.emit(i(36, T6, T7, 0), (T6 << 16) | (T6 << 11) | (1 << 6),
           r(0x21, T4, T4, T6))
    c.label("text")
    c.emit(r(0x2B, T6, T4, T1))
    c.branch(4, T6, Z, "abort")
    c.emit(i(36, T6, T4, 0))
    c.branch(4, T6, Z, "check", i(9, T4, T4, 1))
    c.emit(r(0x21, T6, A1, T6), i(36, T6, T6, 0))
    c.branch(4, Z, Z, "text", r(0x21, T4, T4, T6))

    c.label("check")
    c.emit(r(0x2B, T6, T1, T4))
    c.branch(5, T6, Z, "abort")
    c.branch(5, A2, Z, "selection")
    c.branch(4, T2, T3, "commit")
    c.emit(r(0x2B, T6, T2, T4))
    c.branch(5, T6, Z, "inside")
    c.branch(4, Z, Z, "command", r(0x21, T3, T4, Z))
    c.label("inside")
    c.emit(i(9, T6, T5, -9), i(11, T6, T6, 2))
    c.branch(4, T6, Z, "abort")
    c.emit(i(43, T3, T0, 0))
    c.label("commit")
    c.emit(j(READ_EPILOGUE), i(43, V1, S1, 0))
    c.label("abort")
    c.branch(4, Z, Z, "commit", i(43, Z, T0, 0))

    # Prefer an exact boundary. Otherwise require a unique nearby selection
    # with the saved row count. Never interpret an operand as an opcode.
    c.label("selection")
    c.emit(r(0x23, T6, T3, T2), i(9, T6, T6, CHOICE_RADIUS),
           i(11, T6, T6, 2 * CHOICE_RADIUS + 1))
    c.branch(4, T6, Z, "advance", i(9, T6, T5, -10))
    c.branch(5, T6, Z, "advance")
    c.emit(i(36, T6, T3, 1))
    c.branch(5, T6, A2, "advance")
    c.branch(4, T3, T2, "compare", r(0x21, T6, A3, Z))
    c.branch(4, T6, Z, "advance", r(0x21, A3, T3, Z))
    c.emit(i(9, A3, Z, -1))
    c.label("advance")
    c.emit(i(9, T6, T2, CHOICE_RADIUS), r(0x2B, T6, T6, T4))
    c.branch(5, T6, Z, "found")
    c.branch(5, T4, T1, "command", r(0x21, T3, T4, Z))
    c.label("found")
    c.branch(6, A3, Z, "abort")
    c.emit(r(0x21, T3, A3, Z))
    c.label("compare")
    # Only compare plain choice rows. One edited label is permitted if at
    # least two others still match. Each restored row has 128 bytes.
    c.address(T9, CHOICES + 8)
    c.emit(r(0x21, T8, A2, A2), r(0x21, T8, T8, T3), i(9, T8, T8, 2),
           i(11, A1, A2, 3))
    c.label("row")
    c.emit(r(0x21, T7, T9, Z), i(9, A0, T9, 128))
    c.label("byte")
    c.branch(4, T7, A0, "abort")
    c.emit(i(36, T5, T8, 0), i(36, T6, T7, 0), i(9, T8, T8, 1),
           i(9, T7, T7, 1), i(9, A3, T5, -10))
    c.branch(4, A3, Z, "delimiter")
    c.branch(4, T5, Z, "delimiter")
    c.branch(4, T5, T6, "byte")
    c.label("different")
    c.branch(5, A1, Z, "abort", i(9, A1, Z, 1))
    c.label("skip")
    c.branch(4, T5, Z, "next")
    c.emit(i(9, A3, T5, -10))
    c.branch(4, A3, Z, "next")
    c.emit(i(36, T5, T8, 0))
    c.branch(4, Z, Z, "skip", i(9, T8, T8, 1))
    c.label("delimiter")
    c.branch(5, T6, Z, "different")
    c.label("next")
    c.emit(i(9, A2, A2, -1))
    c.branch(4, T5, Z, "finish")
    c.branch(5, A2, Z, "row", i(9, T9, T9, 128))
    c.label("finish")
    c.branch(5, A2, Z, "abort")
    c.branch(5, T5, Z, "abort")
    c.branch(4, Z, Z, "commit", i(43, T3, T0, 0))

    dispatch = base + len(c.words) * 4
    c.emit(i(35, V0, S0, 0))
    c.branch(4, V0, Z, "leave")
    c.emit(j(DISPATCH_OPCODE + 4), i(36, V1, V0, 0))
    c.label("leave")
    c.emit(j(DISPATCH_ABORT), 0)
    code = c.pack()
    require(len(code) <= TABLE_OFFSET, "ADV resume code overlaps its scan tables")
    # T4 is advanced by one before the lookup, so store remaining token bytes.
    lengths = bytes(CONTROL_SIZES.get(b, 2 if 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC else 1) - 1
                    for b in range(256))
    return code.ljust(TABLE_OFFSET, b"\0") + bytes(SIZES) + lengths, dispatch


def install(data):
    elf = Elf(data)
    expected = {
        READ_COMMIT: (0x10000002, 0xAE230000),
        DISPATCH_ENTRY: (0x24170002, 0x8E020000),
        DISPATCH_OPCODE: (0x90430000,),
        HEAP_CALL - 8: (0x3C04008E,),
        HEAP_CALL: (0x2484B6F0,),
        HEAP_BREAK: (OLD_HEAP,),
        DISPATCH_ABORT: (0x2402FFFF,),
    }
    for va, words in expected.items():
        require(struct.unpack_from(f"<{len(words)}I", data, elf.offset(va)) == words,
                f"Original ADV resume site differs: {va:#x}")
    read = elf.offset(SCEN_READ)
    require(data[read:read + 0x11] == bytes.fromhex("8300af8400a40000820000000000000000"),
            "Original SCEN read command differs")
    require(struct.unpack_from("<I", data, elf.offset(0x12D1D8))[0] == i(9, S0, S0, STATE)
            and struct.unpack_from("<I", data, elf.offset(0x12D1D0))[0] == i(15, S0, Z, 0x85),
            "Original resume state address differs")
    require(struct.unpack_from("<I", data, elf.offset(0x1317DC))[0] == i(9, S0, S0, CHOICES)
            and struct.unpack_from("<I", data, elf.offset(0x12E998))[0] == i(37, V0, 20, 4),
            "Original ADV selection restore differs")

    h = struct.unpack_from("<16sHHIIIIIHHHHHH", data)
    phoff, stride, count = h[5], h[9], h[10]
    require(stride == 32 and count == 3, "Unknown ADV ELF program header layout")
    programs = [struct.unpack_from("<8I", data, phoff + i * stride) for i in range(count)]
    require(max(p[2] + p[5] for p in programs if p[0] == 1) == OLD_HEAP, "Unknown ADV static memory end")
    align = lambda n, size: (n + size - 1) & -size
    slot = phoff + stride * count
    require(slot + stride <= programs[1][1] and not any(data[slot:slot + stride]),
            "No empty ADV ELF program header slot")
    base, offset = align(OLD_HEAP + 16, 4096), align(len(data), 4096)
    blob, dispatch = payload(base)
    heap = align(base + len(blob), 64)
    require((heap + 0x8000) >> 16 == 0x8E, "ADV resume segment leaves its heap initializer range")
    output = bytearray(data.ljust(offset, b"\0") + blob)
    struct.pack_into("<8I", output, slot, 1, offset, base, base, len(blob), len(blob), 5, 4096)
    struct.pack_into("<H", output, 44, count + 1)
    struct.pack_into("<2I", output, elf.offset(READ_COMMIT), j(base), 0)
    struct.pack_into("<2I", output, elf.offset(DISPATCH_ENTRY), j(dispatch), expected[DISPATCH_ENTRY][0])
    struct.pack_into("<I", output, elf.offset(HEAP_CALL), i(9, A0, A0, heap))
    struct.pack_into("<I", output, elf.offset(HEAP_BREAK), heap)
    return bytes(output)
