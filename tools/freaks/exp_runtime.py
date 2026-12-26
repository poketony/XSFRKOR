"""Freaks EXP counterparts of XS2 font spacing and CF display fixes."""

from itertools import pairwise
import struct

import audit_exp_strings as audit
from elf_probe import Elf, signed16
from unpack_disc import require


RX_BASE = 0x9BF000
RX_FILE = 0x200
RX_BYTES = 0xE00
QUEUE_CONTROL_FILE = 0x980
HEAP_START = 0x9C0000
QUEUE = 0x215450
BATTLE_NAMES = 0xAC2908
BATTLE_EXPLANATIONS = (0xAC2D90, 0xAC2DA0)
BATTLE_DESCRIPTION = 0x2313E0
BATTLE_WRAPPER = RX_BASE + 0xF00
BATTLE_CONTROL_FILE = QUEUE_CONTROL_FILE + 36
BATTLE_ON = b"$zoom13,16;"
BATTLE_OFF = b"$zoom16;"
ENEMY_BUFFER = 0xADEA18
ENEMY_RETURN = 0xAA4D04
ENEMY_PREFIX = b"$zoom10,10;$colc0c0c0;$bg3;"
ENEMY_TAIL, RAW_QUEUE = 0x195640, 0x1954D0
ENEMY_BEGIN, ENEMY_END = RX_BASE + 0xD04, RX_BASE + 0xD44
ENEMY_QUEUE, ENEMY_CONTROLS = RX_BASE + 0xD80, RX_BASE + 0xE80
MOVIE_WIDTH = 0x195E50
MOVIE_DRAW = 0x195608
MOVIE_REFS = ((0x1D6C78, 0x2B21F8, 0x1D6CA8, 3), (0x1D6CB0, 0x2B2228, 0x1D6CEC, 2))
# SELECT label and continuation, title-return line, START/cancel line.
GAME_PAUSE_REFS = ((0x1D6A34, 0x1D6A44, 17, 0x2B2160), (0x1D6A3C, 0x1D6A78, 18, 0x2B2180),
                   (0x1D6B00, 0x1D6B10, 7, 0x2B21A0), (0x1D6B08, 0x1D6B20, 16, 0x2B21C0))
# Draw call, original string, base register supplying A3 (including the delay slot).
ARTWORK_CALLS = ((0x1E7638, 0x682BD0, 17), (0x1E7F08, 0x682C48, 19),
                 (0x1E7E9C, 0x682CC0, 16), (0x1E8400, 0x682D70, 20),
                 (0x1E8394, 0x682DC0, 16))
# Zero-filled on disk between the main RW segment and the embedded overlay.
ARTWORK_FILE, ARTWORK_BASE, ARTWORK_CAPACITY = 0x578800, 0x9BEE00, 0x400
ARTWORK_WRAPPER = RX_BASE + 0xEC0
# Queue callers for item names, results, save/load, title and settings.
RESULT_SPACE_CALLS = (0x22F1D0, 0x22F3B0)  # reward name and overflow warning
CONFIRMATION_DRAW = 0x232994
MAINMENU_BASE = 0x69F100
SETTINGS_EXIT_ID = 214
SPACE_CALLS = (0x21AB28, 0x233124, 0x233638, 0x2337DC, 0x2337FC,
               0x2339E8, 0x233A0C, 0x233A74, 0x233EB4,
               0x21ED88, 0x21EDC4, 0x21EE00,
               0x2359FC, 0x235A9C, 0x235AC8, 0x235B0C, 0x235B84, 0x235BA0,
               0x235BEC, 0x235C34, 0x235C50, 0x235CFC, 0x235D18,
               0x235E28, 0x235E4C, 0x235E70, 0x235E94, 0x235EBC, 0x235EE4)
SPACE_TAILS = (0x235B38, 0x235B64, 0x235BCC, 0x235C18, 0x235CE0,
               0x235DA8, 0x235DD4)
MENU_BODY_SPACE_CALLS = (
    0x222E74, 0x222E9C, 0x222EC0, 0x2230D8,  # confirmation body/choices and notifications
    0x2103FC, 0x21041C,  # tutorial choices
    0x21AE80, 0x21AEA4, 0x21B1C0, 0x21B570, 0x21C08C, 0x21C0B8, 0x21C398,  # item/ether/equipment
    0x21C750, 0x21CB0C, 0x21CBAC, 0x21CEF4, 0x21D3E4, 0x21D8B0, 0x21DCF8,  # skills
    0x21E57C, 0x21E5D4, 0x21E7D4,  # status
)
DETAIL_SPACE_CALLS = (
    0x21CF98, 0x21CFC0, 0x21CFE8, 0x21D010,  # target/zone/type/range
    0x21D48C, 0x21D4AC, 0x21D920, 0x21D948, 0x21D970, 0x21DDA4, 0x21DDCC, 0x21DDF4,
    0x21D0CC, 0x21D614, 0x21DA2C, 0x21DEB4,  # condition/effect
)
DETAIL_SPACE_TAILS = (0x21D124, 0x20FD74, 0x20FE04)  # effect and equipment footer
ATTRIBUTE_ADVANCES = ((0x21D08C, 0x21D098), (0x21D57C, 0x21D588),
                      (0x21D9EC, 0x21D9F8), (0x21DE74, 0x21DE80))
CONDITION_ADVANCE = (0x21D5D8, 0x21D5E0)
ATTRIBUTE_SEPARATOR = 0x696C48
MENU_PAD_APPEND = 0x222B78
MENU_PAD_HELPER = RX_BASE + 0x600
MENU_NUMBER_FORMAT = 0x2106E0
MENU_NUMBER_APPENDS = (0x2107DC, 0x210854, 0x2108F8, 0x212A60, 0x212B60)
MENU_INDENT_APPENDS = ((0x214624, 0x696AE8, b"\n\n "), (0x2146DC, 0x696AF0, b"\n "))
UMN_WIDTH = RX_BASE + 0x680
DETAIL_ADVANCE = UMN_WIDTH + 0x10
MENU_LABEL_WIDTH = DETAIL_ADVANCE + 0x34
UMN_WIDTH_CALL, UMN_CENTER_CODE, UMN_LIST_CALL = 0x20BB3C, 0x20BB48, 0x20BB78
CF_CLIP = 0x27C550
CF_RESTORE = 0x27C588
CF_HELPER = RX_BASE + 0xA00


def words(*values):
    return struct.pack("<" + "I" * len(values), *values)


def address_words(reg, address):
    return words(0x3C000000 | reg << 16 | ((address + 0x8000) >> 16),
                 0x24000000 | reg << 21 | reg << 16 | (address & 0xFFFF))


def pause_spacing(raw, reset, *, large_ascii=False):
    out, mode, at = bytearray(), 0, 0
    default = 2 if large_ascii else 0
    while at < len(raw):
        byte = raw[at]
        if byte < 32:
            end = at + 1 + audit.parameter_count(raw, at)
            if byte == 0x0B:
                mode = default
            elif byte == 0x19:
                mode = raw[at + 1]
                if large_ascii and mode < 2:
                    mode |= 2
                    out.extend((0x19, mode))
                    at = end
                    continue
        else:
            end = at + (2 if byte >= 128 else 1)
        if byte == 32 and mode < 3:
            out.extend(b"\x19\x03 \x19" + bytes((mode,)))
        else:
            out.extend(raw[at:end])
        at = end
    if reset and out.startswith(b"\x0b"):
        out[1:1] = bytes((0x19, default))
    if large_ascii and mode in (2, 3):
        out.extend((0x19, mode & 1))
    require(audit.control_text(out + b"\0", 0)[0] == out, "EXP PAUSE controls changed")
    return bytes(out)


def font_payload():
    # The scoped advance rules are shared with the retail game; addresses and
    # the actual parser/metric entry signatures below belong to EXP only.
    bias = RX_BASE
    marker, select, metric = bias + 0x2F4, bias + 0x340, bias + 0x500
    animated_comma = bias + 0x310
    table = bias + 0x700
    scope_callback, scope_queue, literals = bias + 0x780, bias + 0x7C0, bias + QUEUE_CONTROL_FILE
    def imm(op, rt, rs, value):
        return (op << 26) | (rs << 21) | (rt << 16) | (value & 0xFFFF)

    def reg(fn, rd, rs, rt=0, shift=0):
        return (rs << 21) | (rt << 16) | (rd << 11) | (shift << 6) | fn

    def jump(target):
        return 0x08000000 | (target >> 2)

    def assemble(start, rows):
        labels, words, fixups = {}, [], []
        for row in rows:
            if isinstance(row, str):
                labels[row] = start + 4 * len(words)
            elif isinstance(row, tuple):
                if len(row) == 2:
                    fixups.append((len(words), None, 0, 0, row[1]))
                    words.append(0)
                    continue
                op, rs, rt, label = row
                fixups.append((len(words), op, rs, rt, label))
                words.append(0)
            else:
                words.append(row)
        for index, op, rs, rt, label in fixups:
            if op is None:
                words[index] = jump(labels[label])
                continue
            delta = (labels[label] - (start + 4 * index + 4)) // 4
            assert -32768 <= delta <= 32767
            words[index] = imm(op, rt, rs, delta)
        return struct.pack('<' + 'I' * len(words), *words), labels

    # State bit 7 is private to this prefix. INIT and the normal flush clear it.
    # Low bits remain the original ruby/proportional/ASCII-large/small settings.
    mark, _ = assemble(marker, [
        imm(0x24, 2, 4, 0x18),           # lbu v0,mode(a0)
        imm(0x0C, 2, 2, 0xF0),         # same font reset + han1 as original prefix
        imm(0x0D, 2, 2, 0x84),         # popup marker + han1
        reg(8, 0, 31),                  # jr ra
        imm(0x28, 2, 4, 0x18),         # sb v0,mode(a0)
    ])
    # The shared animated menu help positions every glyph separately. Narrow
    # only literal ASCII comma; spaces, decimal points, icons and commands keep
    # their native advances. v1 is overwritten at the original continuation.
    comma, _ = assemble(animated_comma, [
        imm(0x28, 0, 29, 1), imm(9, 21, 0, 15),
        imm(9, 3, 0, 0x2C), (5, 4, 3, 'resume'), 0,
        imm(9, 21, 0, 8),
        'resume', jump(0x222940), 0,
    ])
    # Draw the original quad/UV unchanged, then override its advance only.
    # Keep at least ten source pixels and retain the original left bearing;
    # Native right bounds + 4 cover bitmap differences and the shadow. Backtick
    # retains full advance: its normal/proportional glyphs have different bounds.
    choose, _ = assemble(select, [
        imm(9, 29, 29, -0x40),
        imm(0x3F, 21, 29, 0), imm(0x3F, 31, 29, 8),
        imm(0x3F, 4, 29, 0x10), imm(0x3F, 5, 29, 0x18),
        imm(0x3F, 6, 29, 0x20), imm(0x3F, 7, 29, 0x28),
        imm(0x2B, 0, 29, 0x30),
        imm(0x24, 2, 19, 0x18),         # lbu v0,mode(s3)
        imm(0x0C, 3, 2, 0x4F),         # bit 6: spaces only, not punctuation
        imm(9, 1, 0, 0x44),
        (5, 3, 1, 'punctuation'), 0,
        imm(9, 3, 0, 0x20),
        (5, 20, 3, 'punctuation'), 0,
        (4, 16, 0, 'space'), 0,        # literal ASCII space maps to glyph zero
        'punctuation',
        imm(0x0C, 3, 2, 0x8F),
        imm(9, 1, 0, 0x84),
        (5, 3, 1, 'normal'), 0,
        imm(9, 3, 20, -0x20),          # source byte in s4, not mapped glyph
        imm(0x0B, 1, 3, 0x5F),
        (4, 1, 0, 'normal'), 0,
        imm(15, 1, 0, table >> 16),
        imm(0x0D, 1, 1, table & 0xFFFF),
        reg(0x21, 1, 1, 20),
        imm(0x24, 3, 1, 0),
        (4, 3, 0, 'normal'), 0,
        imm(9, 3, 3, -1),
        (5, 3, 16, 'normal'), 0,        # do not treat #HH escapes as literal #
        imm(9, 1, 0, 0x20),
        (4, 20, 1, 'space'), 0,
        imm(9, 1, 0, 0x2C),
        (4, 20, 1, 'space'), 0,
        imm(9, 1, 0, 0x2E),
        (4, 20, 1, 'space'), 0,
        imm(15, 1, 0, 0x8C),
        imm(0x24, 2, 1, 0x410E),
        (5, 2, 0, 'normal'), 0,        # retain explicit xx3 fallback
        0x0C0662C2, reg(0x21, 4, 16),  # jal 0x198b08; move a0,s0
        reg(2, 2, 0, 2, 8),
        imm(0x0C, 2, 2, 0xFF),
        imm(9, 2, 2, 4),
        imm(0x0B, 1, 2, 10),
        (5, 1, 0, 'space'), 0,
        imm(0x0B, 1, 2, 20),
        (5, 1, 0, 'advance'), 0,
        ('j', 'advance'), imm(9, 2, 0, 19),
        'space',
        imm(9, 2, 0, 10),
        'advance',
        imm(0x21, 3, 19, 0x2C),
        reg(0x18, 0, 2, 3), reg(0x12, 2, 0),
        reg(3, 2, 0, 2, 4),
        imm(0x21, 21, 19, 8),
        reg(0x21, 21, 21, 2),
        imm(9, 2, 0, 1), imm(0x2B, 2, 29, 0x30),
        'normal',
        imm(0x37, 4, 29, 0x10), imm(0x37, 5, 29, 0x18),
        imm(0x37, 6, 29, 0x20), imm(0x37, 7, 29, 0x28),
        0x0C065C74, 0,                 # original glyph draw
        imm(0x23, 2, 29, 0x30),
        (4, 2, 0, 'return'), 0,
        imm(0x29, 21, 19, 8),
        'return',
        imm(0x37, 21, 29, 0), imm(0x37, 31, 29, 8),
        reg(8, 0, 31), imm(9, 29, 29, 0x40),
    ])
    # Popup width walker is leaf code. Only v0/v1/at are scratch at this point.
    # Use current font right bounds, just as the draw wrapper does. Scale the
    # actual 19-pixel large glyph, not the previous nominal 20-pixel estimate.
    measure, measure_labels = assemble(metric, [
        imm(15, 1, 0, table >> 16),
        imm(0x0D, 1, 1, table & 0xFFFF),
        reg(0x21, 1, 1, 3),
        imm(0x24, 2, 1, 0),
        (4, 2, 0, 'wide'), 0,
        imm(9, 1, 0, 0x20),
        (4, 3, 1, 'ten'), 0,
        imm(9, 1, 0, 0x2C),
        (4, 3, 1, 'ten'), 0,
        imm(9, 1, 0, 0x2E),
        (4, 3, 1, 'ten'), 0,
        imm(15, 1, 0, 0x8C),
        imm(0x24, 3, 1, 0x410E),
        (5, 3, 0, 'wide'), 0,
        imm(0x23, 3, 1, 0x4100),        # live font pointer
        imm(9, 2, 2, -1),
        reg(0, 2, 0, 2, 1),
        reg(0x21, 3, 3, 2),
        imm(15, 1, 0, 8),
        reg(0x21, 3, 3, 1),
        imm(0x25, 2, 3, -0x7FC0),
        imm(9, 2, 2, 0x1FF),
        imm(0x0C, 2, 2, 0xFFFF),
        imm(0x0C, 3, 2, 0xFF),
        imm(9, 1, 0, 0xFF),
        (4, 3, 1, 'fallback'), 0,
        reg(2, 2, 0, 2, 8),
        'right',
        imm(9, 2, 2, 4),
        imm(0x0B, 1, 2, 10),
        (5, 1, 0, 'ten'), 0,
        imm(0x0B, 1, 2, 20),
        (5, 1, 0, 'scale'), 0,
        ('j', 'wide'), 0,
        'fallback',
        imm(15, 1, 0, 0x8C),
        imm(0x24, 2, 1, 0x410C),
        ('j', 'right'), 0,
        'wide',
        ('j', 'scale'), imm(9, 2, 0, 19),
        'ten',
        ('j', 'scale'), imm(9, 2, 0, 10),
        'scale',
        imm(0x23, 3, 28, -0x55F8),
        reg(0x18, 0, 2, 3), reg(0x12, 2, 0),
        jump(0x22FFF0), 0,
    ])
    # Fixed slots keep the code's absolute entry points easy to audit.
    assert len(mark) <= animated_comma - marker and len(comma) <= select - animated_comma
    assert len(choose) <= metric - select
    assert metric + len(measure) <= MENU_PAD_HELPER
    # Only the reviewed decimal fields and literal indents reach this helper.
    # Their temporary wide blanks preserve the original 19px source advance.
    append_pad, _ = assemble(MENU_PAD_HELPER, [
        (4, 4, 0, 'original'), 0,
        imm(9, 29, 29, -0x30), imm(0x3F, 31, 29, 0x20),
        reg(0x21, 8, 4), reg(0x21, 9, 29), imm(9, 10, 0, 0x20),
        imm(9, 11, 0, 0xA1), imm(9, 12, 0, 12),
        'next', imm(0x24, 2, 8, 0),
        (4, 2, 0, 'done'), imm(9, 8, 8, 1),
        (4, 12, 0, 'append'), imm(9, 12, 12, -1),
        (5, 2, 10, 'copy'), 0,
        imm(0x28, 11, 9, 0), imm(9, 9, 9, 1), reg(0x21, 2, 11),
        'copy', imm(0x28, 2, 9, 0), ('j', 'next'), imm(9, 9, 9, 1),
        'done', imm(0x28, 0, 9, 0), reg(0x21, 4, 29),
        'append', 0x0C000000 | MENU_PAD_APPEND >> 2, 0,
        imm(0x37, 31, 29, 0x20), reg(8, 0, 31), imm(9, 29, 29, 0x30),
        'original', jump(MENU_PAD_APPEND), 0,
    ])
    assert MENU_PAD_HELPER + len(append_pad) <= UMN_WIDTH
    # Match fixed-width draws, rounding each glyph separately at zoom12/13.
    umn_width, _ = assemble(UMN_WIDTH, [
        reg(0x21, 8, 4), imm(9, 9, 0, 15), jump(MENU_LABEL_WIDTH), imm(9, 10, 0, 8),
    ])
    label_width, _ = assemble(MENU_LABEL_WIDTH, [
        reg(0x21, 2, 0),
        'next', imm(0x24, 11, 8, 0), (4, 11, 0, 'done'), imm(9, 8, 8, 1),
        imm(0x0E, 12, 11, 32), (0x14, 12, 0, 'next'), reg(0x21, 2, 2, 10),
        imm(0x0B, 11, 11, 128), imm(0x0E, 11, 11, 1), reg(0x21, 8, 8, 11),
        ('j', 'next'), reg(0x21, 2, 2, 9),
        'done', reg(8, 0, 31), 0,
    ])
    assert UMN_WIDTH + len(umn_width) == DETAIL_ADVANCE and MENU_LABEL_WIDTH + len(label_width) <= table
    # ASCII remap -> glyph indices, checked against the original renderer in
    # CPU tests. Zero means retain the full-width path. All indices < 192.
    indices = {32: 1, 33: 10, 34: 41, 35: 84, 36: 80, 37: 83, 38: 85, 39: 39,
               40: 42, 41: 43, 42: 86, 43: 60, 44: 4, 45: 61, 46: 5, 47: 31,
               58: 7, 59: 8, 60: 67, 61: 65, 62: 68, 63: 9, 64: 87, 91: 46,
               92: 79, 93: 47, 94: 16, 95: 18, 123: 48, 124: 35,
               125: 49, 126: 33}
    glyphs = bytes(indices.get(c, 0) for c in range(128))
    # Scope only one queued name/help/status string. No parser changes to it,
    # no permanent global font mode and no marker on quantity/HP columns.
    callback, _ = assemble(scope_callback, [
        imm(0x24, 2, 4, 0x18), imm(0x0C, 3, 5, 0xC0), imm(0x0C, 1, 5, 1),
        (4, 1, 0, 'clear'), 0,
        reg(0x25, 2, 2, 3), ('j', 'store'), 0,
        'clear', reg(0x27, 3, 3), reg(0x24, 2, 2, 3),
        'store', reg(8, 0, 31), imm(0x28, 2, 4, 0x18),
    ])
    controls = b''.join(b'\x17' + scope_callback.to_bytes(3, 'big')
                        + bytes([mode, mode, mode, mode | enabled]) + b'\0'
                        for mode, enabled in ((0x40, 1), (0x40, 0), (0x80, 1), (0x80, 0)))

    # The title's original byte counter counts inline commands as visible text.
    # Ignore only these exact prop commands, reserving the old two-byte cell for
    # '/' so the native frame width stays unchanged when the separator shrinks.
    title_count = bias + 0x8C0
    count_rows = [reg(0x21, 2, 0), reg(0x21, 3, 4), 'next',
                  imm(0x24, 5, 3, 0), (4, 5, 0, 'done'), 0,
                  imm(9, 6, 0, 0x24), (5, 5, 6, 'count'), 0]
    for position, byte in enumerate(b'prop', 1):
        count_rows += [imm(0x24, 5, 3, position), imm(9, 6, 0, byte),
                       (5, 5, 6, 'count'), 0]
    count_rows += [imm(0x24, 5, 3, 5), imm(9, 5, 5, -0x30), imm(0x0B, 5, 5, 2),
                   (4, 5, 0, 'count'), 0,
                   imm(0x24, 5, 3, 6), imm(9, 6, 0, 0x3B), (5, 5, 6, 'count'), 0,
                   ('j', 'next'), imm(9, 3, 3, 7),
                   'count', imm(9, 6, 0, 0x2F), reg(0x26, 5, 5, 6),
                   imm(0x0B, 5, 5, 1), reg(0x21, 2, 2, 5), imm(9, 2, 2, 1),
                   ('j', 'next'), imm(9, 3, 3, 1),
                   'done', reg(8, 0, 31), 0]
    title_counter, _ = assemble(title_count, count_rows)
    title_separator = title_count + len(title_counter)
    title_text = b'$prop1;/$prop0;\0'
    assert title_separator + len(title_text) <= literals

    def address(rt, value):
        return [imm(15, rt, 0, value >> 16), imm(0x0D, rt, rt, value & 0xFFFF)]

    # All six OV01 lists share this descriptor, including the single-column
    # variants. The next, separate cost/count draw expects the native zoom.
    start = bias + BATTLE_CONTROL_FILE
    stop = start + 9 + len(BATTLE_ON)
    controls += controls[:8] + BATTLE_ON + b'\0' + controls[9:17] + BATTLE_OFF + b'\0'
    queue, queue_labels = assemble(scope_queue, [
        'space',
        *address(8, literals), *address(9, literals + 9),
        ('j', 'common'), 0,
        'help', *address(8, literals + 18), *address(9, literals + 27),
        'common', imm(9, 29, 29, -0x40),
        imm(0x3F, 16, 29, 0), imm(0x3F, 17, 29, 8),
        imm(0x3F, 18, 29, 0x10), imm(0x3F, 19, 29, 0x18),
        imm(0x3F, 20, 29, 0x20), imm(0x3F, 31, 29, 0x28),
        reg(0x21, 16, 4), reg(0x21, 17, 5), reg(0x21, 18, 6),
        reg(0x21, 19, 7), reg(0x21, 20, 9),
        reg(0x21, 4, 0), reg(0x21, 5, 0), reg(0x21, 6, 8),
        0x0C085514, reg(0x21, 7, 0),   # queue begin control
        reg(0x21, 4, 16), reg(0x21, 5, 17), reg(0x21, 6, 18),
        0x0C085514, reg(0x21, 7, 19),  # original text/position/flags
        reg(0x21, 4, 0), reg(0x21, 5, 0), reg(0x21, 6, 20),
        0x0C085514, reg(0x21, 7, 0),   # queue end control
        imm(0x37, 16, 29, 0), imm(0x37, 17, 29, 8),
        imm(0x37, 18, 29, 0x10), imm(0x37, 19, 29, 0x18),
        imm(0x37, 20, 29, 0x20), imm(0x37, 31, 29, 0x28),
        reg(8, 0, 31), imm(9, 29, 29, 0x40),
        # Match the live TXD entry; other confirmation bodies keep their inset.
        'confirmation', *address(2, MAINMENU_BASE), imm(0x23, 3, 2, SETTINGS_EXIT_ID * 4),
        reg(0x21, 3, 3, 2), (5, 6, 3, 'space'), 0,
        ('j', 'space'), imm(9, 4, 4, -6),
    ])
    # Keep the native line splitter inside the scope so both lines inherit
    # the same scale. OV01 uses a second description array for alternate ETHER.
    battle, battle_labels = assemble(BATTLE_WRAPPER, [
        'battle', imm(0x23, 2, 16, 0x14), (4, 2, 0, 'unscaled'), 0,
        imm(0x23, 2, 16, 0x10), *address(3, BATTLE_NAMES), (5, 2, 3, 'unscaled'), 0,
        *address(8, start), *address(9, stop), jump(queue_labels['common']), 0,
        'unscaled', jump(QUEUE), 0,
        'description', imm(0x24, 2, 17, 0x1A), imm(9, 2, 2, -8),
        (5, 2, 0, 'plain'), imm(0x23, 2, 17, 0x10),
        *address(3, BATTLE_EXPLANATIONS[0]), (4, 2, 3, 'split'), 0,
        *address(3, BATTLE_EXPLANATIONS[1]),
        (5, 2, 3, 'plain'), 0,
        'split',
        imm(9, 29, 29, -0x30), imm(0x3F, 31, 29, 0x20),
        *[imm(0x3F, r, 29, (r - 4) * 8) for r in range(4, 8)],
        reg(0x21, 4, 0), reg(0x21, 5, 0), *address(6, start),
        0x0C085514, reg(0x21, 7, 0),
        *[imm(0x37, r, 29, (r - 4) * 8) for r in range(4, 7)],
        0x0C000000 | BATTLE_DESCRIPTION >> 2, imm(0x37, 7, 29, 0x18),
        imm(0x37, 31, 29, 0x20), imm(9, 29, 29, 0x30),
        reg(0x21, 4, 0), reg(0x21, 5, 0), *address(6, stop),
        jump(QUEUE), reg(0x21, 7, 0),
        'plain', jump(BATTLE_DESCRIPTION), 0,
    ])
    queue_labels.update(battle_labels)
    assert ARTWORK_WRAPPER + len(ARTWORK_CALLS) * 12 <= BATTLE_WRAPPER
    assert BATTLE_WRAPPER + len(battle) <= RX_BASE + RX_FILE + RX_BYTES
    # These callers use v0 as the advance of the label just queued.
    detail_advance, _ = assemble(DETAIL_ADVANCE, [
        imm(9, 29, 29, -0x20), imm(0x3F, 31, 29, 8),
        reg(0x21, 8, 6), imm(9, 9, 0, 14),
        0x0C000000 | MENU_LABEL_WIDTH >> 2, imm(9, 10, 0, 7),
        imm(9, 2, 2, 1),
        0x0C000000 | queue_labels['space'] >> 2, imm(0x2B, 2, 29, 0),
        imm(0x23, 2, 29, 0), imm(0x37, 31, 29, 8), reg(8, 0, 31), imm(9, 29, 29, 0x20),
    ])
    assert DETAIL_ADVANCE + len(detail_advance) == MENU_LABEL_WIDTH
    # The shared draw tail still has the OV01 caller's RA. Keep the native
    # prefix in the same queue node, then scope the change to its name body.
    begin, _ = assemble(ENEMY_BEGIN, [
        imm(0x24, 2, 4, 0x18), imm(0x0C, 3, 2, 0xFB),
        (5, 3, 0, 'return'), 0,
        reg(0, 3, 0, 2, 2), imm(0x0D, 2, 3, 0xA4),
        imm(0x28, 2, 4, 0x18),
        imm(9, 3, 0, 8), imm(0x29, 3, 4, 0x2C),
        'return', reg(8, 0, 31), 0,
    ])
    end, _ = assemble(ENEMY_END, [
        imm(0x24, 2, 4, 0x18), imm(0x0C, 3, 2, 0x20),
        (4, 3, 0, 'return'), 0,
        imm(0x0C, 2, 2, 0x10), reg(2, 2, 0, 2, 2),
        imm(0x28, 2, 4, 0x18),
        imm(9, 3, 0, 10), imm(0x29, 3, 4, 0x2C),
        'return', reg(8, 0, 31), 0,
    ])
    def packet(target):
        return b'\x17' + target.to_bytes(3, 'big') + b'\x01' * 4

    enemy_text = ENEMY_PREFIX + packet(ENEMY_BEGIN) + b'\0' + packet(ENEMY_END) + b'\0'
    rewind = (imm(15, 8, 0, 0x8C), imm(0x23, 9, 8, 0x4224),
              imm(9, 9, 9, -1), imm(0x2B, 9, 8, 0x4224))
    copy = 0x0C000000 | RAW_QUEUE >> 2
    enemy_queue, _ = assemble(ENEMY_QUEUE, [
        *address(2, ENEMY_RETURN), (5, 31, 2, 'original'), 0,
        *address(2, ENEMY_BUFFER), (5, 4, 2, 'original'), 0,
        imm(9, 29, 29, -0x20), imm(0x3F, 31, 29, 0),
        *address(4, ENEMY_CONTROLS), copy, 0,
        *rewind, *address(4, ENEMY_BUFFER + len(ENEMY_PREFIX)), copy, 0,
        imm(0x3F, 2, 29, 8), *rewind,
        *address(4, ENEMY_CONTROLS + len(ENEMY_PREFIX) + 9), copy, 0,
        imm(0x37, 2, 29, 8), imm(0x37, 31, 29, 0),
        reg(8, 0, 31), imm(9, 29, 29, 0x20),
        'original', jump(RAW_QUEUE), 0,
    ])
    assert len(callback) <= scope_queue - scope_callback
    assert len(queue) <= literals - scope_queue
    assert scope_queue + len(queue) <= title_count
    assert literals + len(controls) <= bias + 0xA00
    assert ENEMY_BEGIN + len(begin) <= ENEMY_END and ENEMY_END + len(end) <= ENEMY_QUEUE
    assert ENEMY_QUEUE + len(enemy_queue) <= ENEMY_CONTROLS
    assert ENEMY_CONTROLS + len(enemy_text) <= ARTWORK_WRAPPER
    payload = bytearray(RX_BYTES)
    for location, value in ((marker, mark), (animated_comma, comma), (select, choose), (metric, measure),
                            (MENU_PAD_HELPER, append_pad), (UMN_WIDTH, umn_width),
                            (DETAIL_ADVANCE, detail_advance), (MENU_LABEL_WIDTH, label_width), (table, glyphs),
                            (scope_callback, callback), (scope_queue, queue), (literals, controls),
                            (BATTLE_WRAPPER, battle),
                            (title_count, title_counter), (title_separator, title_text),
                            (ENEMY_BEGIN, begin), (ENEMY_END, end),
                            (ENEMY_QUEUE, enemy_queue), (ENEMY_CONTROLS, enemy_text)):
        offset = location - bias - 0x200
        payload[offset:offset + len(value)] = value
    return payload, marker, select, animated_comma, metric, measure_labels["wide"], queue_labels, title_count, title_separator


def patch(data, battle_overlay, text_targets=None, *, umn_spacing=False):
    elf = Elf(data)
    out = bytearray(data)
    ranges = []
    text_targets = {} if text_targets is None else text_targets

    def write(offset, before, after):
        stop = offset + len(before)
        require(len(before) == len(after) and data[offset:stop] == before,
                f"EXP runtime source differs at file offset {offset:X}")
        ranges.append((offset, stop))
        out[offset:stop] = after

    def w(va, old, new):
        write(elf.offset(va), words(old), words(new))

    def jump(va, old, new, opcode=3):
        w(va, (opcode << 26) | (old >> 2), (opcode << 26) | (new >> 2))

    payload, marker, select, comma, metric, wide, queues, counter, separator = font_payload()

    # Header padding is loaded above EXP BSS and below both heap cursors.
    require(data[0x74:0x94] == words(1, 0x191580, 0x2B0580, 0x2B0580,
                                    0x3E717C, 0x70E830, 6, 0x1000)
            and 0x2B0580 + 0x70E830 == 0x9BEDB0 < RX_BASE,
            "EXP runtime load range changed")
    write(0x2C, struct.pack("<H", 4), struct.pack("<H", 6))
    write(0xB4, bytes(32), words(1, RX_FILE, RX_BASE + RX_FILE, RX_BASE + RX_FILE,
                                RX_BYTES, RX_BYTES, 5, 0x1000))
    write(elf.offset(0x12006C), address_words(4, 0x9BEDB0)[:4], address_words(4, HEAP_START)[:4])
    w(0x120074, 0x2484EDB0, 0x24840000)
    write(0x523734, words(0x9BEDB0), words(HEAP_START))

    prefix = b"$init;$bg2;$shadow+1,+3,000000;\0"
    marked = (b"\x0b\x0d\x02$shadow+1,+3,000000;\x17"
              + marker.to_bytes(3, "big") + b"\x01\x01\x01\x01\0")
    write(0x565DB8, prefix, marked)
    w(0x197DF8, 0x308400F8, 0x30840038)
    w(0x196510, 0x304200F8, 0x30420038)
    jump(0x198898, 0x1971D0, select)
    w(0x22FEF8, 0x8F83AA08, 0x08000000 | wide >> 2)
    w(0x22FFE8, 0x8F82AA08, 0x08000000 | metric >> 2)
    w(0x22FFEC, 0x000210C0, 0)
    w(0x222938, 0xA3A00001, 0x08000000 | comma >> 2)
    w(0x22293C, 0x2415000F, 0)

    for at in SPACE_CALLS + MENU_BODY_SPACE_CALLS + RESULT_SPACE_CALLS:
        jump(at, QUEUE, queues["space"])
    jump(CONFIRMATION_DRAW, QUEUE, queues["confirmation" if umn_spacing else "space"])
    for at in SPACE_TAILS:
        jump(at, QUEUE, queues["space"], opcode=2)
    jump(0x222B2C, QUEUE, queues["help"])
    for at in MENU_NUMBER_APPENDS:
        require(data[elf.offset(at - 8):elf.offset(at - 4)] == words(0x0C000000 | MENU_NUMBER_FORMAT >> 2)
                and data[elf.offset(at + 4):elf.offset(at + 8)] == words(0x0040202D),
                "EXP scoped menu numeric append differs")
        jump(at, MENU_PAD_APPEND, MENU_PAD_HELPER)
    for at, address, raw in MENU_INDENT_APPENDS:
        hi, lo = struct.unpack("<2I", address_words(4, address))
        require(data[elf.offset(at - 4):elf.offset(at)] == words(hi)
                and data[elf.offset(at + 4):elf.offset(at + 8)] == words(lo)
                and data[elf.offset(address):elf.offset(address) + len(raw) + 1] == raw + b"\0",
                "EXP scoped menu indent append differs")
        jump(at, MENU_PAD_APPEND, MENU_PAD_HELPER)
    if umn_spacing:
        # The built MainMenu table has validated the measured fields.
        for at in DETAIL_SPACE_CALLS:
            jump(at, QUEUE, queues["space"])
        for at in DETAIL_SPACE_TAILS:
            jump(at, QUEUE, queues["space"], opcode=2)
        write(elf.offset(ATTRIBUTE_SEPARATOR), b"\xa1\xbf\0", b"\xa1\xa6\0")
        for call, advance in ATTRIBUTE_ADVANCES:
            jump(call, QUEUE, DETAIL_ADVANCE)
            w(advance, 0x2652000D, 0x02429021)  # addu s2,s2,v0
        call, advance = CONDITION_ADVANCE
        jump(call, QUEUE, DETAIL_ADVANCE)
        w(advance, 0x26C400A0, 0x02A22021)  # addu a0,s5,v0 (label X)
        jump(UMN_WIDTH_CALL, MOVIE_WIDTH, UMN_WIDTH)
        write(elf.offset(UMN_CENTER_CODE),
              words(0x00021840, 0x00621821, 0x00031880, 0x00621821, 0x00031943),
              words(0x00021843, 0, 0, 0, 0))
        jump(UMN_LIST_CALL, QUEUE, queues["space"])
    for site in (0x18750, 0x189C8, 0x18C50, 0x18ED8, 0x19170, 0x193F8):
        source = BATTLE_EXPLANATIONS[1 if site == 0x19170 else 0]
        at = site - (0x54 if site == 0x189C8 else 0x50)
        require(struct.unpack_from("<I", battle_overlay, at)[0] & 0xFC1FFFFF == 0x24102908,
                "EXP OV01 battle name source differs")
        require(battle_overlay[site - 8:site + 0x34] == words(
            0xAFB00000, 0xAFA30010, 0x0C08C07C, 0xAFA20008, 0x3C0300AC,
            0x24040014, 0x24630000 | (source & 0xFFFF), 0x24050118, 0xAC600004,
            0x0060482D, 0xAC600000, 0x240601AC, 0x24070028, 0x0C08C2F2, 0x24080008),
            f"EXP OV01 battle list/description differs at {site:X}")
    jump(0x231A00, QUEUE, queues["battle"])
    jump(0x231804, BATTLE_DESCRIPTION, queues["description"])
    require(battle_overlay[0x3AAF8:0x3AAF8 + len(ENEMY_PREFIX) + 1] == ENEMY_PREFIX + b'\0'
            and battle_overlay[0x25CF4:0x25D04] == words(0x0200382D, 0x0260282D, 0x0C065582, 0x34C6FFFC),
            "EXP OV01 enemy-name prefix or draw call differs")
    jump(ENEMY_TAIL, RAW_QUEUE, ENEMY_QUEUE, opcode=2)

    orig_separator = 0x696F98
    require(data[elf.offset(orig_separator):elf.offset(orig_separator)+3] == b"\xa1\xbf\0",
            "EXP save title separator changed")
    old, new = address_words(5, orig_separator), address_words(5, separator)
    write(elf.offset(0x232CD4), old[:4], new[:4])
    write(elf.offset(0x232CDC), old[4:], new[4:])
    jump(0x233E44, 0x232828, counter)

    # Clip and restore share one helper so the trailing icon reset is never
    # injected on only one side of the typewriter's temporary NUL.
    clip_before = bytes.fromhex(
        "20ad85272c00838c0000a0a4000062900000a2a0000060a0010062800300401001006490"
        "0100a4a0010060a00800e003000000000000000020ad82272c00858c000043900000a3a0"
        "0100448002008010010042900100a2a00800e00300000000")
    clip_after = bytearray.fromhex(
        "2d58e00366c60a0c20ad85270000a0a4000062900000a2a0000060a00100628003004010"
        "010064900100a4a0010060a0080060012df860012d58e00366c60a0c20ad822700004690"
        "0100449002008010000066a0010064a0080060012df86001")
    helper = bytearray.fromhex(
        "2c00838c2800888c2b400301120000112d406000ffff0691200007240400c750ffff0825"
        "3b0007240b00c714000000002b00093cf819293508002a2500000691000027910400c714"
        "01002925fbff2a15010008252d1800010800e0030000000020247878312c343b")
    require(len(helper) == 104 and helper[-8:] == b" $xx1,4;", "EXP CF icon reset helper differs")
    for rel in (4, CF_RESTORE - CF_CLIP + 4):
        require(clip_after[rel:rel+4] == words(0x0C0AC666), "EXP CF helper call changed")
        clip_after[rel:rel+4] = words(0x0C000000 | CF_HELPER >> 2)
    reset_text = CF_HELPER + len(helper) - 8
    require(helper[48:56] == words(0x3C09002B, 0x352919F8), "EXP CF helper literal changed")
    helper[48:56] = words(0x3C090000 | reset_text >> 16, 0x35290000 | (reset_text & 0xFFFF))
    write(elf.offset(CF_CLIP), clip_before, clip_after)
    at = CF_HELPER - RX_BASE - RX_FILE
    payload[at:at + len(helper)] = helper
    cursor = at + len(helper)

    # Both the width call and draw call already share s0. Redirect this pair
    # instead of independently changing either consumer or its delay slot.
    for va, old_va, draw_call, opcode in MOVIE_REFS:
        at = elf.offset(va)
        hi, lo = struct.unpack_from("<II", data, at)
        require(hi & 0xFFFF0000 == 0x3C100000 and lo & 0xFFFF0000 == 0x26100000
                and data[at + 8:at + 16] == words(0x0C000000 | MOVIE_WIDTH >> 2, 0x0200202D)
                and data[elf.offset(draw_call):elf.offset(draw_call) + 4] == words(opcode << 26 | MOVIE_DRAW >> 2),
                "EXP PAUSE text reference differs")
        live = ((hi & 0xFFFF) << 16) + signed16(lo)
        require(live == text_targets.get(old_va, old_va),
                "EXP PAUSE text reference differs from the verified relocation")
        raw = audit.control_text(data, elf.offset(live))[0]
        require(raw.startswith(b"\x0b\x0d\x03"), "EXP PAUSE text prefix differs")
        literal = pause_spacing(raw, reset=opcode == 3) + b"\0"
        require(RX_BASE + RX_FILE + cursor + len(literal) <= ENEMY_BEGIN,
                "EXP PAUSE text exceeds its reviewed RX padding")
        write(at, words(hi, lo), address_words(16, RX_BASE + RX_FILE + cursor))
        payload[cursor:cursor + len(literal)] = literal
        cursor += len(literal)

    # Gameplay centers the combined SELECT line and reuses its label width
    # for indentation. Redirect its shared pointers, without changing calls.
    for high, low, register, original in GAME_PAUSE_REFS:
        source = text_targets.get(original, original)
        raw = audit.control_text(data, elf.offset(source))[0]
        require(raw.startswith(b"\x0b\x0d\x03" if original != 0x2B2180 else b"\x19\x01"),
                "EXP gameplay PAUSE text prefix differs")
        literal = pause_spacing(raw, reset=True, large_ascii=True) + b"\0"
        destination = RX_BASE + RX_FILE + cursor
        require(destination + len(literal) <= ENEMY_BEGIN, "EXP gameplay PAUSE text exceeds its reviewed RX padding")
        old_hi, old_lo = struct.unpack("<2I", address_words(register, source))
        new_hi, new_lo = struct.unpack("<2I", address_words(register, destination))
        w(high, old_hi, new_hi)
        w(low, old_lo, new_lo)
        payload[cursor:cursor + len(literal)] = literal
        cursor += len(literal)

    # Expanded mode controls do not fit the original string slots. Load the
    # five read-only copies in the gap before the existing RX helpers.
    artwork = bytearray()
    for index, (call, original, base) in enumerate(ARTWORK_CALLS):
        source = text_targets.get(original, original)
        reference = call - 4 if index == 0 else call + 4
        immediate = 0x24070000 | base << 21 | (source & 0xFFFF)
        require(data[elf.offset(reference):elf.offset(reference) + 4] == words(immediate)
                and (source + 0x8000) >> 16 == 0x68, "EXP artwork prompt reference differs")
        raw = audit.control_text(data, elf.offset(source))[0]
        require(raw.startswith(b"\x0b\x0d\x03" if index == 0 else b"\x0b\x0e\x01\x01\0\0\0\x0d\x03"),
                "EXP artwork prompt prefix differs")
        target = ARTWORK_BASE + len(artwork)
        artwork.extend(pause_spacing(raw, reset=False) + b"\0")
        wrapper = ARTWORK_WRAPPER + index * 12
        at = wrapper - RX_BASE - RX_FILE
        hi, lo = struct.unpack("<2I", address_words(7, target))
        payload[at:at + 12] = words(hi, 0x08000000 | MOVIE_DRAW >> 2, lo)
        jump(call, MOVIE_DRAW, wrapper)
    require(len(artwork) <= ARTWORK_CAPACITY and 0x9BEDB0 <= ARTWORK_BASE
            and ARTWORK_BASE + ARTWORK_CAPACITY <= RX_BASE + RX_FILE
            and 0x191580 + 0x3E717C <= ARTWORK_FILE < ARTWORK_FILE + ARTWORK_CAPACITY <= 0x579000
            and (ARTWORK_BASE - ARTWORK_FILE) % 0x200 == 0
            and ARTWORK_WRAPPER + len(ARTWORK_CALLS) * 12 <= HEAP_START,
            "EXP artwork text exceeds its verified load gaps")
    write(0xD4, bytes(32), words(1, ARTWORK_FILE, ARTWORK_BASE, ARTWORK_BASE,
                                len(artwork), len(artwork), 4, 0x200))
    write(ARTWORK_FILE, bytes(ARTWORK_CAPACITY), artwork.ljust(ARTWORK_CAPACITY, b"\0"))
    write(RX_FILE, bytes(RX_BYTES), payload)
    require(all(a[1] <= b[0] for a, b in pairwise(sorted(ranges))), "Overlapping EXP runtime patches")
    return bytes(out)
