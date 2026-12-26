"""Check the scoped EXP renderer, pause centering and CF boundary in native code."""

import struct
from itertools import combinations

import audit_exp_strings as audit
import exp_runtime as runtime
from exp_executable_native import ExecutableMachine
from exp_font import Font
from exp_font_native import GLOBAL, SCRATCH
from exp_txd import TABLES, UMN_CONFIRM, UMN_LIST, umn_label_width
from unpack_disc import require
from unicorn import UC_HOOK_CODE
from unicorn import mips_const as mips


BUFFER = 0x1600000
CENTERED_TITLE = ((207, 0x2359F0, 0x88), (209, 0x235B48, 0xA0),
                  (212, 0x235CC4, 0x70), (213, 0x235D8C, 0xB0),
                  (215, 0x235C28, 0x90), (216, 0x235CF0, 0xE0),
                  (559, 0x235DB8, 0xA8))


def rendered_width(machine, text):
    glyphs = machine.render(text)
    end = struct.unpack("<h", machine.uc.mem_read(SCRATCH + 8, 2))[0]
    return end, glyphs


def center_title(data, font, rows):
    machine = ExecutableMachine(data, font)
    elf = machine.elf
    begin_scope = data[runtime.QUEUE_CONTROL_FILE:runtime.QUEUE_CONTROL_FILE + 8]
    prefix = b"$init;$han1;$zoom13;" + begin_scope
    output = bytearray(data)

    def width(index):
        value = rows[index]
        require(value and b"\n" not in value and b"\\n" not in value,
                f"EXP centered title text {index} must use one line")
        measured, glyphs = rendered_width(machine, prefix + value)
        require(0 < measured <= 512 and len({g["y"] for g in glyphs}) == 1,
                f"EXP centered title text {index} exceeds one screen line")
        return measured

    def x_word(at, register, old, new):
        offset = elf.offset(at)
        opcode = 0x24000000 | register << 16
        require(0 <= new < 512 and data[offset:offset + 4] == runtime.words(opcode | old),
                f"EXP title alignment instruction differs at {at:X}")
        output[offset:offset + 4] = runtime.words(opcode | new)

    centers = {}
    for index, at, old in CENTERED_TITLE:
        measured = width(index)
        x = (512 - measured) // 2
        x_word(at, 4, old, x)
        centers[index] = {"x": x, "width": measured}

    # Both reward screens draw the same title and 12px exclamation sprite.
    measured = width(211)
    title_x = (512 - (measured + 4 + 12)) // 2
    sprite_x = title_x + measured + 4
    for title, shadow, foreground in ((0x235C44, 0x235C78, 0x235CA8),
                                      (0x235D0C, 0x235D40, 0x235D70)):
        x_word(title, 4, 0xB8, title_x)
        x_word(shadow, 6, 0x121, sprite_x + 1)
        x_word(foreground, 6, 0x11E, sprite_x)
    centers[211] = {"x": title_x, "width": measured, "exclamation_x": sprite_x}
    return bytes(output), centers


def verify_font(machine, original):
    mark = runtime.font_payload()[1]
    scope = b"\x17" + mark.to_bytes(3, "big") + b"\1\1\1\1"
    body = b"A, B.!?C"
    old_prefix = b"$init;$han1;"
    for zoom in (8, 13, 16, 24):
        command = f"$zoom{zoom};".encode("ascii")
        native, before = rendered_width(original, old_prefix + command + body)
        drawn, after = rendered_width(machine, b"$init;" + scope + command + body)
        machine.uc.mem_write(BUFFER, body + b"\0")
        machine.uc.mem_write(machine.elf.gp - 0x55F8, struct.pack("<I", zoom))
        measured = machine.call(0x22FEB0, BUFFER)
        require(0 < drawn == measured < native, "EXP popup width and glyph advances disagree")
        for x, y in zip(before, after, strict=True):
            require(all(x[k] == y[k] for k in ("atlas_x", "atlas_y", "width", "height", "sheet", "y")),
                    "EXP scoped spacing changed an original glyph")
        after_reset, _ = rendered_width(machine, scope + old_prefix + command + body)
        require(after_reset == native, "EXP popup mode survived the next INIT")
    neutral = b"A1" + bytes.fromhex("a1a1a4a2") + b"Z"
    expected, _ = rendered_width(original, old_prefix + neutral)
    same, _ = rendered_width(machine, b"$init;" + scope + neutral)
    require(same == expected, "EXP scoped spacing changed fullwidth or alphanumeric advances")
    return 4


def verify_pause(machine):
    draws = []

    def capture(uc, address, size, _):
        draws.append(tuple(machine.reg(reg) for reg in ("A0", "A1", "A3")))
        uc.reg_write(mips.UC_MIPS_REG_PC, machine.reg("RA"))

    hook = machine.uc.hook_add(UC_HOOK_CODE, capture, begin=runtime.MOVIE_DRAW, end=runtime.MOVIE_DRAW)
    try:
        for button, heights in ((0, [0x100, 0x120]), (1, [0x120])):
            draws.clear()
            machine.uc.mem_write(GLOBAL + 8, b"\x1e\0\0\0\x04\x03\0\0")
            machine.call(0x1D6C68, button)
            require([y for _, y, _ in draws] == heights, "EXP PAUSE line selection or Y position changed")
            for x, _, pointer in draws:
                require(runtime.CF_HELPER < pointer < runtime.HEAP_START, "EXP PAUSE text is outside its load segment")
                raw, _, _ = audit.control_text(bytes(machine.uc.mem_read(pointer, 256)), 0)
                require(x == 0x100 - machine.embedded_width(raw) // 2,
                        "EXP PAUSE width and draw used different text")
    finally:
        machine.uc.hook_del(hook)


def verify_game_pause(machine, text_targets):
    draws = []
    continuation = 0x195658
    setup = (0x12B528, 0x12BC60, 0x12BCB8, 0x198E90)

    def capture(uc, address, size, unused):
        if address == runtime.MOVIE_DRAW:
            draws.append((machine.reg("A0"), machine.reg("A1"), machine.reg("A3")))
        elif address == continuation:
            draws.append((None, None, machine.reg("A0")))
        uc.reg_write(mips.UC_MIPS_REG_PC, machine.reg("RA"))

    hooks = [machine.uc.hook_add(UC_HOOK_CODE, capture, begin=at, end=at)
             for at in (*setup, runtime.MOVIE_DRAW, continuation)]
    try:
        machine.uc.mem_write(GLOBAL + 8, b"\x1e\0\0\0\x04\x03\0\0")
        machine.call(0x1D6A20, BUFFER)
    finally:
        for hook in hooks:
            machine.uc.hook_del(hook)
    require([y for _, y, _ in draws] == [0xC8, 0x100, None, 0x118, 0x140],
            "EXP gameplay PAUSE title/help rows moved or disappeared")
    font = Font(machine.font_data)

    def measure(raw):
        width = machine.embedded_width(raw)
        drawn, glyphs = rendered_width(machine, raw)
        require(width == drawn, "EXP gameplay PAUSE width and glyph advances disagree")
        return width, glyphs

    widths, spaces = [], 0
    for (_, _, _, origin), (_, _, pointer) in zip(runtime.GAME_PAUSE_REFS, draws[1:], strict=True):
        require(runtime.CF_HELPER < pointer < runtime.ENEMY_BEGIN, "EXP gameplay PAUSE text missing from its load segment")
        old = audit.control_text(machine.elf.data, machine.elf.offset(text_targets.get(origin, origin)))[0]
        new = audit.control_text(bytes(machine.uc.mem_read(pointer, 256)), 0)[0]
        old_width, old_glyphs = measure(old)
        width, new_glyphs = measure(new)
        narrow = 0
        for before, after in zip(old_glyphs, new_glyphs, strict=True):
            byte = old[before["source_end"] - 1]
            if byte == 32:
                narrow += 1
                require(after["next_x"] - after["x"] == 5
                        and not font.region(after["sheet"], after["atlas_x"], after["atlas_y"],
                                            after["width"], after["height"]).getbbox(),
                        "EXP gameplay PAUSE space is not blank or not 5px")
            elif byte >= 128:
                require(all(before[key] == after[key] for key in ("atlas_x", "atlas_y", "width", "height", "sheet", "y")),
                        "EXP gameplay PAUSE changed a full-width glyph")
            else:
                require(after["height"] == 24, "EXP gameplay PAUSE used a ruby glyph for half-width text")
        if all(old[glyph["source_end"] - 1] >= 128 or old[glyph["source_end"] - 1] == 32 for glyph in old_glyphs):
            require(old_width - width == 11 * narrow, "EXP gameplay PAUSE changed an unrelated advance")
        widths.append(width)
        spaces += narrow

    label, body, return_line, start = widths
    require(draws[1][0] == 256 - (label + body) // 2
            and draws[3][0] == draws[1][0] + label and draws[4][0] == 256 - start // 2,
            "EXP gameplay PAUSE combined centering or continuation indent differs")
    require(label + body <= 512 and start <= 512 and draws[3][0] + return_line <= 512,
            "EXP gameplay PAUSE help text exceeds the screen")
    _, alpha = measure(runtime.pause_spacing(b"\x0b\x0d\x03\x19\x01A B\x19\0 C", True, large_ascii=True))
    require(all(glyph["height"] == 24 for glyph in alpha)
            and [g["next_x"] - g["x"] for g in alpha if g["atlas_x"] == 0] == [5, 5],
            "EXP gameplay PAUSE half-width Latin or spaces regressed")
    return {"space_advance": 5, "spaces_checked": spaces, "centered_widths": widths}


def verify_cf(machine):
    obj, text = BUFFER + 0x200, BUFFER + 0x400
    suffix = b" $xx1,4;"
    cases = ((b"AB;" + suffix + b"CD", 3, 11),
             (b"AB" + suffix + b"CD", 3, 10),
             (b"AB," + suffix + b"CD", 3, 3),
             (suffix, 0, 0))
    for body, boundary, clip in cases:
        source = body + b"\0\0"
        state = bytes(0x28) + struct.pack("<II", text, text + boundary) + bytes(0x10)
        machine.uc.mem_write(obj, state)
        machine.uc.mem_write(text, source)
        machine.call(runtime.CF_CLIP, obj)
        expected = bytearray(source)
        expected[clip:clip + 2] = b"\0\0"
        require(bytes(machine.uc.mem_read(text, len(source))) == expected, "EXP CF icon boundary clipped incorrectly")
        machine.call(runtime.CF_RESTORE, obj)
        require(bytes(machine.uc.mem_read(text, len(source))) == source
                and bytes(machine.uc.mem_read(obj, len(state))) == state,
                "EXP CF restore changed text or the logical typing state")


def verify_queue(machine):
    queues = runtime.font_payload()[6]
    for name, flag in (("space", 0x40), ("help", 0x80)):
        calls = []

        def capture(uc, address, size, _):
            calls.append(tuple(machine.reg(reg) for reg in ("A0", "A1", "A2", "A3")))
            uc.reg_write(mips.UC_MIPS_REG_PC, machine.reg("RA"))

        hook = machine.uc.hook_add(UC_HOOK_CODE, capture, begin=runtime.QUEUE, end=runtime.QUEUE)
        try:
            machine.uc.reg_write(mips.UC_MIPS_REG_A3, 4)
            machine.call(queues[name], 23, 41, BUFFER)
        finally:
            machine.uc.hook_del(hook)
        require(len(calls) == 3 and calls[1] == (23, 41, BUFFER, 4), "EXP queued text moved or changed flags")
        on, off = (bytes(machine.uc.mem_read(calls[i][2], 9)) for i in (0, 2))
        require(on[:7] == off[:7] and on[4] == flag and on[7:] == bytes((flag | 1, 0))
                and off[7:] == bytes((flag, 0)), "EXP queue scope lost its control packet")

    # Check the native two-line splitter as well as the name queue.
    descriptor, register = BUFFER + 0x100, mips.UC_MIPS_REG_S0
    saved = machine.saved[register]
    s1 = mips.UC_MIPS_REG_S1
    saved_s1 = machine.saved[s1]
    start = runtime.RX_BASE + runtime.BATTLE_CONTROL_FILE
    stop = start + 9 + len(runtime.BATTLE_ON)
    begin, end = (0, 0, start, 0), (0, 0, stop, 0)
    calls = []

    def capture_battle(uc, address, size, _):
        calls.append(tuple(machine.reg(reg) for reg in ("A0", "A1", "A2", "A3")))
        uc.reg_write(mips.UC_MIPS_REG_PC, machine.reg("RA"))

    hook = machine.uc.hook_add(UC_HOOK_CODE, capture_battle, begin=runtime.QUEUE, end=runtime.QUEUE)
    try:
        machine.saved[register] = descriptor
        for names, count, call_count in ((runtime.BATTLE_NAMES, 0xAC2B08, 3),
                                         (runtime.BATTLE_NAMES, 0, 1), (BUFFER, 0xAC2B08, 1)):
            machine.uc.mem_write(descriptor + 0x10, struct.pack("<II", names, count))
            for flags in range(4):
                calls.clear()
                machine.uc.reg_write(mips.UC_MIPS_REG_A3, flags)
                machine.call(queues["battle"], 23, 41, BUFFER)
                label = (23, 41, BUFFER, flags)
                require(calls == ([begin, label, end] if call_count == 3 else [label]),
                        "EXP battle name scale changed flags or affected the wrong list")
        machine.saved[s1] = descriptor
        machine.uc.mem_write(BUFFER, b"A B\n\x07CD\0")
        first, second = runtime.BATTLE_EXPLANATIONS
        for source, title in ((first, 8), (second, 8), (first, 7), (BUFFER, 8)):
            calls.clear()
            machine.uc.mem_write(descriptor + 0x10, struct.pack("<I6xB", source, title))
            machine.uc.reg_write(mips.UC_MIPS_REG_A3, 0)
            machine.call(queues["description"], 28, 288, BUFFER)
            lines = [(28, 288, BUFFER, 4), (28, 312, BUFFER + 4, 4)]
            if title == 8 and source != BUFFER:
                lines = [begin, *lines, end]
            require(calls == lines, "EXP battle explanation scope or line position changed")
    finally:
        machine.saved[register] = saved
        machine.saved[s1] = saved_s1
        machine.uc.hook_del(hook)
    on = bytes(machine.uc.mem_read(start, stop - start - 1))
    off = bytes(machine.uc.mem_read(stop, 8 + len(runtime.BATTLE_OFF)))
    # Use the list's font modes without its GS setup, and the patched popup prefix.
    for prefix in (b"$init;$han1;$prop0;", bytes(machine.uc.mem_read(0x684DB8, 31))):
        glyphs = machine.render(prefix + on + b"A B\x07C" + off + b"D")
        require([g["x"] for g in glyphs] == [0, 15, 23, 38, 53] and glyphs[-1]["next_x"] == 72,
                "EXP battle zoom, narrow space or restoration failed")


def verify_menu_body(machine, original, menu, tutorial):
    pad_source, message = BUFFER + 0x800, 0x69EC28
    cases = []

    def call_site(current, at, **args):
        for reg, value in current.saved.items():
            current.uc.reg_write(reg, value)
        sp = current.machine.STACK
        current.uc.mem_write(sp + 0x44, struct.pack("<I", 92))
        registers = {"SP": sp, "RA": current.machine.STOP, "A0": 96, "A1": 92, "A2": BUFFER,
                     "A3": 4, "S0": 4, "S1": 4, "S2": 92, "S3": 4, "V0": 1}
        registers.update(args)
        for reg, value in registers.items():
            current.uc.reg_write(getattr(mips, "UC_MIPS_REG_" + reg), value)
        current.uc.emu_start(at, at + 8, count=10000)
        require(current.reg("PC") == at + 8 and current.reg("SP") == sp, "EXP menu call did not return normally")

    def captures(current):
        def capture(uc, address, size, unused):
            cases.append(tuple(current.reg(reg) for reg in ("A0", "A1", "A2", "A3")))
            uc.reg_write(mips.UC_MIPS_REG_PC, current.reg("RA"))
        return current.uc.hook_add(UC_HOOK_CODE, capture, begin=runtime.QUEUE, end=runtime.QUEUE)

    on, off = (machine.elf.data[at:at + 8] for at in (runtime.QUEUE_CONTROL_FILE, runtime.QUEUE_CONTROL_FILE + 9))
    old_hook, hook = captures(original), captures(machine)
    try:
        for at in runtime.MENU_BODY_SPACE_CALLS:
            cases.clear()
            call_site(original, at)
            old = cases[:]
            cases.clear()
            call_site(machine, at)
            require(len(old) == 1 and len(cases) == 3 and cases[1:2] == old,
                    f"EXP menu text pointer, origin or selection flags changed at {at:X}")
            for entry, expected in zip((cases[0], cases[2]), (on, off), strict=True):
                x, y, pointer, flags = entry
                require((x, y, flags) == (0, 0, 0) and machine.uc.mem_read(pointer, 9) == expected + b"\0",
                        "EXP menu spacing scope did not close")
    finally:
        original.uc.hook_del(old_hook)
        machine.uc.hook_del(hook)

    def append(at, raw, source=pad_source):
        if source == pad_source:
            machine.uc.mem_write(source, raw + b"\0")
        machine.uc.mem_write(message - 1, b"\xa5" * 65)
        machine.uc.mem_write(message, b"Prefix:\0")
        call_site(machine, at, V0=source,
                  A0=(source + 0x8000) & 0xFFFF0000)
        require(machine.uc.mem_read(source, len(raw) + 1) == raw + b"\0"
                and machine.uc.mem_read(message - 1, 1) == b"\xa5",
                "EXP menu padding changed its source or crossed the popup buffer")
        return bytes(machine.uc.mem_read(message + 7, 55)).split(b"\0", 1)[0]

    wide = b"\xa1\xa1"
    numbers = (b"    0", b"  100", b" 3000", b"65535")
    for at in runtime.MENU_NUMBER_APPENDS:
        for raw in numbers:
            require(append(at, raw) == raw.replace(b" ", wide), f"EXP menu numeric padding differs at {at:X}")
        require(append(at, b" a long string ") == b" a long string ", "EXP long append was not passed through")
    for at, address, raw in runtime.MENU_INDENT_APPENDS:
        require(append(at, raw, address) == raw.replace(b" ", wide), "EXP menu indent padding differs")

    # Keep the native font commands; only omit the GS background packet in this glyph probe.
    prefix = menu[34].replace(b"$bg2;", b"", 1)
    lines = [menu[level] + menu[klass] + menu[71] for level in range(54, 58) for klass in range(58, 66)]
    lines += [menu[level] + menu[72] for level in range(55, 58)]

    def advances(raw):
        end, rows = rendered_width(machine, raw)
        xs = [row["x"] for row in rows]
        return [right - left for left, right in zip(xs, xs[1:] + [end])]

    maximum = 0
    for raw in lines:
        before = advances(prefix + raw)
        after = advances(prefix + on + raw + off)
        width = sum(after)
        require(sum(before) - width == raw.count(b" ") * 7 and 96 + width + 2 <= 84 + 344,
                "EXP skill notification exceeds its original inner frame or changed unrelated advances")
        maximum = max(maximum, width)
    sample = b"A, B.! C\xa1\xa1D"
    fixed = advances(prefix + sample)
    require(fixed[2] == fixed[6] == 15
            and advances(prefix + on + sample + off) == [8 if i in (2, 6) else x for i, x in enumerate(fixed)],
            "EXP menu spacing changed punctuation, letters or a full-width blank")
    for mode in (b"$prop1;", b"$han0;"):
        require(advances(prefix + mode + sample) == advances(prefix + mode + on + sample + off),
                "EXP menu spacing changed an explicit font mode")
    body = menu[66]
    raw = b"  300"
    old = advances(prefix + body + raw)
    new = advances(prefix + on + body + append(runtime.MENU_NUMBER_APPENDS[0], raw) + off)
    require(old[-5:] == new[-5:], "EXP menu number padding changed width")
    suffix = b"A  100"
    for raw in tutorial[244:246]:
        old = advances(prefix + raw + suffix)
        new = advances(prefix + on + raw + off + suffix)
        require(old[-6:] == new[-6:] and sum(old) - sum(new) == 7 * raw.count(b" ")
                and 48 + sum(new[:-6]) <= 512, "EXP tutorial choice or following field changed unexpectedly")
    return {"calls": len(runtime.MENU_BODY_SPACE_CALLS), "numeric_calls": len(runtime.MENU_NUMBER_APPENDS),
            "indent_calls": len(runtime.MENU_INDENT_APPENDS), "skill_popups": len(lines),
            "maximum_popup_width": maximum, "tutorial_choices": 2, "spacing_at_zoom13": [15, 8]}


def verify_enemy_names(machine, overlay, names):
    uc = machine.uc
    queue = BUFFER + 0x1000
    queue_pointer = GLOBAL + 0x124
    # The original 132px frame starts 2px before the text. Leave a
    # conservative inner border and allow 2px for the native shadow.
    safe_right = 120
    uc.mem_write(0xA80000, overlay[0x1000:0x6BC78])
    prefix = runtime.ENEMY_PREFIX
    start = b'\x17' + runtime.ENEMY_BEGIN.to_bytes(3, "big") + b'\1' * 4
    end = b'\x17' + runtime.ENEMY_END.to_bytes(3, "big") + b'\1' * 4

    def enqueue(body, caller=True, buffer=runtime.ENEMY_BUFFER):
        text = prefix + body + b'\0'
        uc.mem_write(buffer, text)
        uc.mem_write(queue - 1, b'\xa5' * 512)
        uc.mem_write(queue_pointer, struct.pack("<I", queue))
        if caller:
            for register, value in machine.saved.items():
                uc.reg_write(register, value)
            for reg, value in (("SP", machine.machine.STACK), ("A0", 376), ("A1", 314),
                               ("A2", 0xFFFFFC), ("A3", buffer)):
                uc.reg_write(getattr(mips, "UC_MIPS_REG_" + reg), value)
            uc.emu_start(runtime.ENEMY_RETURN - 8, runtime.ENEMY_RETURN, count=10000)
            require(machine.reg("PC") == runtime.ENEMY_RETURN and machine.reg("SP") == machine.machine.STACK
                    and all(uc.reg_read(reg) == value for reg, value in machine.saved.items()),
                    "EXP enemy-name draw changed its calling convention")
        else:
            machine.call(runtime.ENEMY_QUEUE, buffer)
        size, = struct.unpack("<I", uc.mem_read(queue_pointer, 4))
        size -= queue
        require(0 < size < 511 and uc.mem_read(queue - 1, 1) == b'\xa5'
                and uc.mem_read(queue + size, 1) == b'\xa5'
                and uc.mem_read(buffer, len(text)) == text, "EXP enemy queue changed its source or bounds")
        packet = bytes(uc.mem_read(queue, size))
        if caller:
            require(packet[:10] == b'\0\0\x02\x78\x05\x3a\x06\xff\xff\xfc',
                    "EXP enemy name changed screen position or color")
            packet = packet[10:]
        require(packet == (prefix + start + body + end + b'\0' if caller and buffer == runtime.ENEMY_BUFFER else text),
                "EXP enemy name left its native queue node or affected another caller")
        # The queue verification above covers the original background command.
        # Omit only its GS packet emission from the glyph-only trace.
        return prefix.removesuffix(b"$bg3;") + packet[len(prefix):-1]

    enqueue(b"A", caller=False)
    enqueue(b"A", buffer=BUFFER)
    mode, quads = 0, []

    def observe(uc, pc, size, unused):
        if pc == 0x197BA0:
            uc.mem_write(SCRATCH + 0x18, bytes((mode,)))
        elif pc == 0x1972F8:
            xzoom, yzoom = struct.unpack("<hh", uc.mem_read(SCRATCH + 0x2C, 4))
            x, width = (struct.unpack("<i", struct.pack("<I", machine.reg(reg) & 0xffffffff))[0] / 16
                        for reg in ("S1", "T3"))
            quads.append((x, x + width + 2, xzoom, yzoom))

    start_hook = uc.hook_add(UC_HOOK_CODE, observe, begin=0x197BA0, end=0x197BA0)
    glyph_hook = uc.hook_add(UC_HOOK_CODE, observe, begin=0x1972F8, end=0x1972F8)
    maximum_right = 0
    try:
        packet = enqueue(b"A B")
        for mode in (0, 4, 1, 2, 8, 0x40, 0x80):
            quads.clear()
            machine.render(packet)
            require(quads and all((x, y) == (8 if mode in (0, 4) else 10, 10) for _, _, x, y in quads)
                    and bytes(uc.mem_read(SCRATCH + 0x18, 1)) == bytes((mode,))
                    and bytes(uc.mem_read(SCRATCH + 0x2C, 4)) == struct.pack("<hh", 10, 10),
                    "EXP enemy name changed an explicit font mode or left zoom active")
        mode = 0
        for index, body in enumerate(names):
            quads.clear()
            machine.render(enqueue(body))
            if not body:
                require(not quads, "EXP empty enemy name emitted a glyph")
                continue
            require(quads and all((x, y) == (8, 10) for _, _, x, y in quads),
                    f"EXP enemy name {index} did not retain 80% horizontal zoom")
            right = max(row[1] for row in quads)
            require(min(row[0] for row in quads) >= -1 and right <= safe_right,
                    f"EXP enemy name {index} exceeds the inner name frame (right edge {right:g}/{safe_right})")
            maximum_right = max(maximum_right, right)
    finally:
        uc.hook_del(start_hook)
        uc.hook_del(glyph_hook)
    return {"names": len(names), "right_edge_with_shadow": maximum_right, "inner_right_limit": safe_right}


def verify_menu_details(machine):
    title_counter = runtime.font_payload()[7]
    old = b"1\xa1\xbf2\0"
    new = b"1$prop1;/$prop0;2\0"
    machine.uc.mem_write(BUFFER, old)
    measured = machine.call(0x232828, BUFFER)
    machine.uc.mem_write(BUFFER, new)
    require(machine.call(title_counter, BUFFER) == measured == 4, "EXP save title frame width changed")

    for byte, advance in ((ord(","), 8), (ord("."), 15), (ord("A"), 15)):
        machine.uc.reg_write(mips.UC_MIPS_REG_A0, byte)
        machine.uc.reg_write(mips.UC_MIPS_REG_SP, machine.machine.STACK)
        machine.uc.mem_write(machine.machine.STACK + 1, b"\xa5")
        machine.uc.emu_start(0x222938, 0x222940, count=100)
        require(machine.reg("PC") == 0x222940 and machine.reg("S5") == advance
                and machine.uc.mem_read(machine.machine.STACK + 1, 1) == b"\0",
                "EXP animated help changed a non-comma advance")


def verify_detail_layout(machine, menu):
    uc, records = machine.uc, []
    uc.mem_write(TABLES[menu.name][1], menu.data)
    on, off = (machine.elf.data[at:at + 8]
               for at in (runtime.QUEUE_CONTROL_FILE, runtime.QUEUE_CONTROL_FILE + 9))

    def capture(uc, address, size, unused):
        raw = bytes(uc.mem_read(machine.reg("A2"), 512))
        body = raw[:8] if raw[0] == 0x17 else raw.split(b"\0", 1)[0]
        records.append((machine.reg("A0"), machine.reg("A1"), body, machine.reg("A3")))
        uc.reg_write(mips.UC_MIPS_REG_V0, 0)
        uc.reg_write(mips.UC_MIPS_REG_PC, machine.reg("RA"))

    def run(start, end, **registers):
        records.clear()
        for reg, value in machine.saved.items():
            uc.reg_write(reg, value)
        registers.update(SP=machine.machine.STACK, RA=machine.machine.STOP)
        for reg, value in registers.items():
            uc.reg_write(getattr(mips, "UC_MIPS_REG_" + reg), value)
        uc.emu_start(start, end, count=20000)
        require(machine.reg("PC") == end and machine.reg("SP") == machine.machine.STACK,
                f"EXP menu detail loop did not return normally: {start:X}")
        return records[:]

    def width(raw, zoom=12, scoped=True):
        prefix = f"$init;$han1;$zoom{zoom};".encode("ascii")
        return rendered_width(machine, prefix + (on if scoped else b"") + raw)[0]

    attrs = menu.strings[304:313]
    widths = {body: width(body) for body in attrs}
    dot = b"\xa1\xa6"
    require(width(dot) == 14, "EXP attribute separator advance differs")
    require(all(menu.strings[i] and b"$" not in menu.strings[i] for i in (263, 324)),
            "EXP menu label still has its old zoom")
    warning, condition = menu.strings[231], menu.strings[320]
    warning_width = width(warning, zoom=13)
    require(width(warning, zoom=13, scoped=False) - warning_width == 7 * warning.count(b" "),
            "EXP result warning space advance differs")
    condition_width = width(condition)
    loops = ((0x21D020, 0x21D0AC, "S4", "S5", "S3", 0xC7),
             (0x21D50C, 0x21D59C, "S3", "S6", "S4", 0xC7),
             (0x21D980, 0x21DA0C, "S6", "S4", "S3", 0xB3),
             (0x21DDFC, 0x21DE94, "S1", "S5", "S3", 0xCF))
    hook = uc.hook_add(UC_HOOK_CODE, capture, begin=runtime.QUEUE, end=runtime.QUEUE)
    try:
        cases = ((), *combinations(range(9), 1), *combinations(range(9), 2))
        for start, end, ptr, xreg, yreg, yoff in loops:
            for case in cases:
                uc.mem_write(BUFFER + 14, struct.pack("<H", sum(1 << bit for bit in case)))
                draws = run(start, end, S2=0, V1=0, **{ptr: BUFFER, xreg: 100, yreg: 80})
                expected, x, y = [], 200, 80 + yoff
                for i, bit in enumerate(case):
                    if i:
                        expected.append((x, y, dot, 0))
                        x += 15
                    raw = attrs[bit]
                    expected.extend(((0, 0, on, 0), (x, y, raw, 0), (0, 0, off, 0)))
                    x += widths[raw] + 1
                require(draws == expected, f"EXP attribute placement differs: {start:X}, bits {case}")
        uc.mem_write(machine.machine.STACK, b"7\0")
        draws = run(0x21D5C0, 0x21D5F4, S4=80, S5=200, S6=100)
        require(draws == [(0, 0, on, 0), (200, 299, condition, 0), (0, 0, off, 0),
                          (201 + condition_width, 299, b"7", 0)], "EXP condition number placement differs")
        uc.mem_write(machine.elf.gp - 0x5668, struct.pack("<I", 0))
        draws = run(0x22F388, 0x22F3B8, S2=100, S3=244)
        require(draws == [(0, 0, on, 0), (124, 316, warning, 0), (0, 0, off, 0)],
                "EXP result overflow warning is missing its narrow space scope")
        for index, x in ((runtime.SETTINGS_EXIT_ID, 176), (219, 182)):
            offset = struct.unpack_from("<I", menu.data, index * 4)[0]
            uc.mem_write(BUFFER, struct.pack("<I", runtime.MAINMENU_BASE + offset))
            draws = run(runtime.CONFIRMATION_DRAW - 12, runtime.CONFIRMATION_DRAW + 8,
                        S0=166, S1=100, S2=BUFFER)
            require(draws == [(0, 0, on, 0), (x, 119, menu.strings[index], 4), (0, 0, off, 0)],
                    "EXP settings exit moved the wrong confirmation body")
    finally:
        uc.hook_del(hook)
    settings_margin = 166 + 178 - (176 + width(menu.strings[runtime.SETTINGS_EXIT_ID]) + 1)
    require(settings_margin >= 0, "EXP settings exit text exceeds its confirmation frame")
    return {"attribute_cases": len(cases) * len(loops), "condition_width": condition_width,
            "result_warning_width": warning_width, "settings_exit_right_margin": settings_margin}


def verify_umn(machine, menu):
    uc = machine.uc
    uc.mem_write(TABLES[menu.name][1], menu.data)
    option, dialog, body_buffer = BUFFER + 0x2000, 0x69ED28, 0x69EC28
    events = []
    maximum_error = 0
    controls = tuple(machine.elf.data[i:i + 8] for i in (runtime.QUEUE_CONTROL_FILE, runtime.QUEUE_CONTROL_FILE + 9))

    def capture(uc, address, size, unused):
        pointer = machine.reg("A2")
        raw = audit.control_text(bytes(uc.mem_read(pointer, 256)), 0)[0]
        events.append((machine.reg("A0"), machine.reg("A1"), machine.reg("A3"), raw))
        uc.reg_write(mips.UC_MIPS_REG_PC, machine.reg("RA"))

    def run(start, stop, **state):
        events.clear()
        for reg, value in machine.saved.items():
            uc.reg_write(reg, value)
        for name, value in {"SP": machine.machine.STACK, "RA": machine.machine.STOP, **state}.items():
            uc.reg_write(getattr(mips, "UC_MIPS_REG_" + name), value)
        uc.emu_start(start, stop, count=100000)
        require(machine.reg("PC") == stop and machine.reg("SP") == machine.machine.STACK,
                "EXP U.M.N. menu did not return normally")

    def inside(offset):
        nonlocal maximum_error
        rows = events[offset:offset + 3]
        require(len(rows) == 3 and (rows[0][3], rows[2][3]) == controls,
                "EXP U.M.N. list or dialog missed its text scope")
        prefix = menu.strings[34].replace(b"$bg2;", b"", 1)
        _, glyphs = rendered_width(machine, prefix + b"".join(row[3] for row in rows))
        first = [g for g in glyphs if g["y"] == glyphs[0]["y"]]
        left, right = first[0]["x"], first[-1]["next_x"]
        error = abs(rows[1][0] + (left + right) / 2 - 256)
        require(error <= 0.5, "EXP U.M.N. text rendering is not centered")
        maximum_error = max(maximum_error, error)
        return right - left

    hook = uc.hook_add(UC_HOOK_CODE, capture, begin=runtime.QUEUE, end=runtime.QUEUE)
    list_widths, confirm_widths = [], []
    try:
        for index in UMN_LIST:
            raw = menu.strings[index]
            expected = umn_label_width(raw, index)
            for selected in (0, 1):
                run(0x20BB30, 0x20BB80, S0=256, S1=index, S2=selected, S3=48)
                require(len(events) == 3 and events[1][1:] == (73, 1 if selected else 2, raw),
                        "EXP U.M.N. changed its list row, position or selection state")
                require(inside(0) == expected, "EXP U.M.N. list width differs from the renderer")
            list_widths.append(expected)
        for index in UMN_CONFIRM:
            uc.mem_write(option, struct.pack("<I", index - UMN_CONFIRM.start))
            run(0x214608, 0x21465C, V0=option)
            body, = struct.unpack("<I", uc.mem_read(dialog + 0x3C, 4))
            require(body == body_buffer, "EXP U.M.N. dialog changed its body buffer")
            run(0x222E40, 0x222E7C, S2=dialog)
            raw = menu.strings[index]
            require(len(events) == 4 and events[0][3] == menu.strings[34]
                    and events[2][:3] == (140, 172, 4)
                    and events[2][3] == raw + b"\n\n\xa1\xa1" + menu.strings[490],
                    "EXP U.M.N. confirmation changed its body, origin or prompt")
            confirm_widths.append(inside(1))
    finally:
        uc.hook_del(hook)
    return {"list_widths": list_widths, "confirmation_widths": confirm_widths, "maximum_center_error": maximum_error}


def verify_artwork(machine, unscoped, text_targets):
    queue, pointer = BUFFER + 0x1000, GLOBAL + 0x124

    def packet(probe, call, base, first):
        uc = probe.uc
        uc.mem_write(GLOBAL + 4, b"\x09\0")
        uc.mem_write(queue - 1, b"\xa5" * 512)
        uc.mem_write(pointer, struct.pack("<I", queue))
        for reg, value in probe.saved.items():
            uc.reg_write(reg, value)
        uc.reg_write(mips.UC_MIPS_REG_0 + base, 0x680000)
        for name, value in (("SP", probe.machine.STACK), ("A0", 96 if first else 32),
                            ("A1", 200 if first else 32), ("A2", 0xFFFFFF if first else 0xFFFFFFFFFFFFFFFF)):
            uc.reg_write(getattr(mips, "UC_MIPS_REG_" + name), value)
        uc.emu_start(call - 4 if first else call, call + 8, count=10000)
        size = struct.unpack("<I", uc.mem_read(pointer, 4))[0] - queue
        require(probe.reg("PC") == call + 8 and probe.reg("SP") == probe.machine.STACK
                and 10 < size < 511 and uc.mem_read(queue - 1, 1) == b"\xa5"
                and uc.mem_read(queue + size, 1) == b"\xa5", "EXP artwork queue crossed its bounds")
        return bytes(uc.mem_read(queue, size))

    counts = []
    for index, (call, original, base) in enumerate(runtime.ARTWORK_CALLS):
        source = text_targets.get(original, original)
        body = audit.control_text(unscoped.elf.data, unscoped.elf.offset(source))[0]
        formatted = runtime.pause_spacing(body, reset=False)
        before = packet(unscoped, call, base, index == 0)
        after = packet(machine, call, base, index == 0)
        require(before.endswith(body + b"\0") and after == before[:-len(body) - 1] + formatted + b"\0",
                "EXP artwork changed the draw position, color or queued controls")
        following = b"\x01\x1c\x04\xc8A B"
        previous = unscoped.render(before[2:-1] + following)
        current = machine.render(after[2:-1] + following)
        require(previous[-3]["x"] == current[-3]["x"]
                and bytes(machine.uc.mem_read(SCRATCH + 0x18, 1)) == bytes(unscoped.uc.mem_read(SCRATCH + 0x18, 1)),
                "EXP artwork changed the next field's position or font mode")
        changed = 0
        for old, new in zip(previous, current, strict=True):
            width = lambda glyph: glyph["next_x"] - glyph["x"]
            if old["source_end"] <= len(before) - 3 and before[old["source_end"] + 1] == 32:
                require(width(new) < width(old), "EXP artwork space did not shrink")
                changed += 1
            else:
                require(width(old) == width(new)
                        and all(old[key] == new[key] for key in ("y", "sheet", "atlas_x", "atlas_y", "width", "height")),
                        "EXP artwork changed a non-space glyph or the following text")
        require(changed > 0 or b" " not in body, "EXP artwork narrow spaces not exercised")
        counts.append(changed)
    return counts


def verify(original, data, fonts, battle_overlay, enemy_names, text_targets, menu_tables, *, umn_spacing=False,
           unscoped_artwork=None):
    checks, enemies, gameplay_pause, menu_body, umn, artwork = 0, [], [], [], [], []
    details = []
    for font in fonts:
        current = ExecutableMachine(data, font)
        prior = ExecutableMachine(original, font)
        checks += verify_font(current, prior)
        verify_pause(current)
        if unscoped_artwork is not None:
            artwork.append(verify_artwork(current, ExecutableMachine(unscoped_artwork, font), text_targets))
        gameplay_pause.append(verify_game_pause(current, text_targets))
        verify_cf(current)
        verify_queue(current)
        menu, tutorial = menu_tables
        menu_body.append(verify_menu_body(current, prior, menu.strings, tutorial.strings))
        if umn_spacing:
            umn.append(verify_umn(current, menu))
            details.append(verify_detail_layout(current, menu))
        enemies.append(verify_enemy_names(current, battle_overlay, enemy_names))
        verify_menu_details(current)
    return {"font_width_draw_cases": checks, "pause_centered": True, "gameplay_pause": gameplay_pause,
            "cf_clip_restore": True,
            "scoped_queue": True, "menu_body_spacing": menu_body, "umn_spacing": umn,
            "detail_layout": details,
            "animated_comma_and_save_title": True, "enemy_names": enemies, "artwork_spaces": artwork,
            "native_scope": "EXP width/parser/typewriter; no GS rendering"}
