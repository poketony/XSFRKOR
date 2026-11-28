"""Check EXP battle script popups at the actual queue and clipping boundaries."""

from collections import defaultdict
import struct

from exp_executable_native import ExecutableMachine
from exp_font import Font
from exp_sb import Script, DATA_ARRAYS, checksum, cstring, u32
from unpack_disc import require
from unicorn import UC_HOOK_CODE
from unicorn import mips_const as mips


def popups(source, built):
    script, rebuilt = Script(source), Script(built)
    grouped = defaultdict(list)
    for i, call in enumerate(script.instructions):
        if call.opcode != 0x15 or script.import_entries[call.operand] != ("bat", "msgPut"):
            continue
        p = script.instructions[i - 13:i]
        require(p[-1].opcode == 4 and p[-1].operand == 6 and p[-3].opcode == 4,
                "EXP think popup argument count differs")
        width = p[-5] if p[-5].opcode == 4 else None
        if p[4].opcode == 6:
            x, y, pointers, group = p[0], p[2], [p[4].offset + 2], None
        elif p[4].opcode == 0x1a and p[3].opcode == 3:
            x, y = script.instructions[i - 14], script.instructions[i - 12]
            pointers, group = [script.base + p[3].operand * 4], None
        else:
            require(tuple(ins.opcode for ins in p[1:5]) == (3, 8, 1, 0x1a),
                    "EXP think popup's indirect string array differs")
            x, y = script.instructions[i - 16], script.instructions[i - 14]
            pointers, group = [], script.base + p[1].operand * 4
        require(x.opcode == y.opcode == 4, "EXP think popup lacks literal coordinates")
        grouped[group].append((call.offset, (x, y, width, p[-3]), pointers))
    ranges = DATA_ARRAYS.get(checksum(source), ())
    starts = sorted(set(grouped) - {None})
    if starts:
        require(len(ranges) == 1 and ranges[0][0] == starts[0] < starts[-1] < ranges[0][1],
                "EXP think popup table boundaries differ")
    groups = zip(starts, starts[1:] + [ranges[0][1]] if starts else [])
    for start, end in groups:
        for _, _, pointers in grouped[start]:
            pointers.extend(site for site in range(start, end, 4)
                            if script.base + u32(source, site) in script.strings)
            require(pointers, "EXP think popup table has no strings")
    for rows in grouped.values():
        for call, operands, pointers in rows:
            sites = tuple(ins.offset + 2 if ins else None for ins in operands)
            args = tuple(u32(built, site) if site is not None else 428 for site in sites)
            for pointer in pointers:
                original = script.base + u32(source, pointer)
                final = script.base + u32(built, pointer)
                require(original in script.strings, "EXP think popup refers outside the original pool")
                yield call, original, pointer, sites, args, cstring(built, final, len(built))


def apply_layout(source, built, changes):
    windows = {call: (sites, args) for call, _, _, sites, args, _ in popups(source, built)}
    output = bytearray(built)
    patched = set()
    for call, old, new in changes:
        require(call in windows, f"EXP think popup call differs at {call:08X}")
        sites, args = windows[call]
        require(tuple(old) == args and len(new) == len(sites), "EXP think popup geometry changed")
        for site, before, after in zip(sites, old, new, strict=True):
            if before != after:
                require(site is not None and site not in patched and 0 <= after <= 512,
                        "EXP think layout must only patch an owned coordinate operand")
                struct.pack_into("<I", output, site, after)
                patched.add(site)
    return bytes(output)


class PopupMachine(ExecutableMachine):
    SLOT, BODY, DESCRIPTOR = 0x6A3A40, 0x1605000, 0x1606000

    def __init__(self, data, font_data):
        super().__init__(data, font_data)
        self.font = Font(font_data)
        self.cache = {}
        for address in (0x215450, 0x206F80, 0x2310A0, 0x2312E4, 0x1972F8,
                        0x198E90, 0x2067F8, 0x2083E0, 0x208CA8, 0x2195D8, 0x206F48,
                        0xAA7358, 0xAA0D40, 0xAA6D38, 0xAA75F8, 0xAA0F70, 0xAA6FF8,
                        0xAA0FD8, 0xAA6818, 0xAA7638, 0xAA1948):
            self.uc.hook_add(UC_HOOK_CODE, self.observe, begin=address, end=address)

    def observe(self, uc, pc, size, unused):
        def signed(name):
            return struct.unpack("<i", struct.pack("<I", self.reg(name) & 0xffffffff))[0]

        if pc == 0x1972F8:
            self.rects.append(tuple(signed(r) for r in ("S1", "S0", "T3", "T5", "S6", "S7")))
            return
        if pc == 0x2310A0:
            self.icon_origin = tuple(signed(r) for r in ("A0", "A1"))
            return
        if pc == 0x2312E4:
            step = uc.mem_read(self.elf.gp - 0x55ED, 1)[0]
            self.icons.append((*self.icon_origin, signed("S3"), max(18, step)))
            return
        if pc == 0x215450:
            raw = cstring(bytes(uc.mem_read(self.reg("A2"), 1024)), 0, 1024)
            self.queue.append((signed("A0"), signed("A1"), raw))
        elif pc == 0x206F80:
            self.clip = tuple(signed(r) for r in ("A0", "A1", "A2", "A3"))
        uc.reg_write(mips.UC_MIPS_REG_V0, 0)
        uc.reg_write(mips.UC_MIPS_REG_PC, self.reg("RA"))

    def bounds(self, args, raw):
        self.queue, self.icons, self.rects, self.clip = [], [], [], None
        self.uc.mem_write(self.SLOT, bytes(0x440))
        self.uc.mem_write(self.BODY, raw + b"\0")
        self.uc.mem_write(self.DESCRIPTOR, struct.pack("<II", self.BODY, 0))
        self.uc.reg_write(mips.UC_MIPS_REG_T0, 0)
        self.uc.reg_write(mips.UC_MIPS_REG_T1, self.DESCRIPTOR)
        self.uc.reg_write(mips.UC_MIPS_REG_A3, args[3])
        self.call(0x230BC8, *args[:3])
        self.uc.mem_write(self.SLOT + 0x19, b"\x01")
        self.call(0x231580, 0)
        require(self.clip is not None and len(self.queue) >= 2, "EXP think popup did not draw")
        stream = b"".join(bytes((1 + (x >> 8), x & 255, 4 + (y >> 8), y & 255)) + text
                          for x, y, text in self.queue)
        lines = defaultdict(list)
        glyphs = self.render(stream)
        for g, (x, y, w, h, sx, sy) in zip(glyphs, self.rects, strict=True):
            aw, ah = g["width"], g["height"]
            if not aw or not ah:
                continue
            key = (g["sheet"], g["atlas_x"], g["atlas_y"], aw, ah)
            if key not in self.cache:
                region = self.font.region(*key)
                self.cache[key] = region.getbbox()
            ink = self.cache[key]
            if ink:
                l, t, r, b = ink
                lines[g["y"]].append(((x + l*w/aw + min(0, sx))/16, (y + t*h/ah + min(0, sy))/16,
                                      (x + r*w/aw + max(0, sx))/16, (y + b*h/ah + max(0, sy))/16))
        for x, y, w, h in self.icons:
            lines[y].append((x, y, x + w, y + h))
        return self.clip, [union(boxes) for _, boxes in sorted(lines.items())]


def union(boxes):
    return tuple(fn(axis) for fn, axis in zip((min, min, max, max), zip(*boxes), strict=True))
