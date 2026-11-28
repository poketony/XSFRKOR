"""Prepare the mixed-font EXP ending subtitle overlay at 512x448."""

from html import unescape
from itertools import groupby
import os
from pathlib import Path
import re

from PIL import ImageFont
from fontTools.ttLib import TTFont

from unpack_disc import require


INPUT = "video/EXP/t010700_KOR.srt"
FONT_DIR = "video/EXP/fonts"
FONT_FILES = {"KoreanYSB": "a_yeseo.ttf", "Reishoreiryu": "BGREIRR.TTF"}
MAIN, PUNCT, VERTICAL = "KoreanYSB", "Reishoreiryu", "Dotum"
SIZE, VERTICAL_SIZE = 21, 23
SPACING, OUTLINE, SHADOW = 0.5, 1.25, 1
SPACE_SCALE = 65
# Bottom-center ASS anchors matching the native font ink at cell Y=390 and 412.
LINE_Y = (412, 434)
TIME = r"(\d{2,}:[0-5]\d:[0-5]\d[,.]\d{3})"
TIMELINE = re.compile(rf"{TIME}\s+-->\s+{TIME}")
HTML_STYLE = re.compile(r"</?(?:[bius]|font(?:\s+[^<>]*)?)>", re.IGNORECASE)
ESCAPES = str.maketrans({"\\": r"\\", "{": r"\{", "}": r"\}", "\t": "    ", "\u2800": "\u3000"})


def font_for(char):
    code = ord(char)
    hangul = (0xac00 <= code <= 0xd7a3 or 0x1100 <= code <= 0x11ff or 0x3130 <= code <= 0x318e
              or 0xa960 <= code <= 0xa97f or 0xd7b0 <= code <= 0xd7ff)
    return MAIN if hangul or char in ",.\uff0c\uff0e" else PUNCT


def milliseconds(time):
    hours, minutes, seconds, fraction = map(int, re.split(r"[:,.]", time))
    return 1000 * ((hours * 60 + minutes) * 60 + seconds) + fraction


def ass_time(frame):
    # Put the ASS boundary just before the first eligible 30000/1001 frame.
    centiseconds = frame * 1001 // 300
    minutes, seconds = divmod(centiseconds, 6000)
    return f"{minutes // 60}:{minutes % 60:02}:{seconds // 100:02}.{seconds % 100:02}"


def read_cues(path, duration):
    result = []
    text = path.read_text(encoding="utf-8-sig").strip("\n")
    for index, block in enumerate(re.split(r"\n(?:[ \t]*\n)+", text), 1):
        if not block.strip():
            continue
        lines = block.splitlines()
        if lines and lines[0].strip().isdigit():
            lines = lines[1:]
        match = TIMELINE.fullmatch(lines[0].strip()) if lines else None
        require(match and len(lines) > 1, f"SRT cue {index}: expected a timestamp and text")
        start, end = map(milliseconds, match.groups())
        require(0 <= start < end <= round(duration * 1000) + 1,
                f"SRT cue {index}: timestamp is outside the ending video")
        first, last = ((ms * 30 + 1000) // 1001 for ms in (start, end))
        require(first < last, f"SRT cue {index}: no visible video frame")
        body = [unescape(HTML_STYLE.sub("", line)) for line in lines[1:]]
        require(any(line.strip() for line in body), f"SRT cue {index}: empty subtitle text")
        result.append((ass_time(first), ass_time(last), body))
    require(result, "The EXP ending SRT is empty")
    return result


def dotum_path():
    return Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts/gulim.ttc"


def load_font(path, family, size, index=0):
    require(path.is_file(), f"Missing EXP subtitle font: {path}")
    with TTFont(path, fontNumber=index) as font:
        require(font["name"].getBestFamilyName() == family, f"Wrong EXP subtitle font family: {path}")
        coverage = frozenset(font.getBestCmap())
    return ImageFont.truetype(str(path), size, index=index), coverage


def check_glyphs(text, coverage, index, family):
    missing = sorted({char for char in text if not char.isspace() and ord(char) not in coverage})
    require(not missing, f"SRT cue {index}: {family} lacks " + ", ".join(map(repr, missing)))


def build_ass(srt, output, duration):
    cues = read_cues(srt, duration)
    font_dir = srt.parent / "fonts"
    faces = {family: load_font(font_dir / name, family, SIZE) for family, name in FONT_FILES.items()}
    if any(line.lstrip().upper().startswith("[VERT]") for _, _, lines in cues for line in lines):
        faces[VERTICAL] = load_font(dotum_path(), VERTICAL, VERTICAL_SIZE, 2)
    ass = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 512", "PlayResY: 448",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Ending,{MAIN},{SIZE},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
        f"0,0,0,0,100,100,{SPACING},0,1,{OUTLINE},{SHADOW},2,24,24,28,1",
        f"Style: Vertical,{VERTICAL},{VERTICAL_SIZE},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
        f"0,0,0,0,100,100,{SPACING},0,1,{OUTLINE},{SHADOW},8,0,0,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for index, (start, end, lines) in enumerate(cues, 1):
        horizontal, vertical = [], []
        for raw in lines:
            text = raw.replace("\t", "    ").replace("\u2800", "\u3000")
            if text.lstrip().upper().startswith("[VERT]"):
                vertical.append(text.lstrip()[6:].strip())
            else:
                horizontal.append(text)
        require(len(horizontal) <= 2, f"SRT cue {index}: the ending accepts at most two horizontal rows")
        require(len(vertical) <= 1 and all(vertical), f"SRT cue {index}: expected one nonempty [VERT] row")
        for y, text in zip(LINE_Y, horizontal):
            width = SPACING * max(0, len(text) - 1) + 2 * OUTLINE + SHADOW
            parts = []
            for family, chars in groupby(text, key=lambda char: None if char == " " else font_for(char)):
                part = "".join(chars)
                if family is None:
                    face, _ = faces[PUNCT]
                    width += face.getlength(part) * SPACE_SCALE / 100
                    parts.append(f"{{\\fn{PUNCT}\\fscx{SPACE_SCALE}}}" + r"\h" * len(part) + r"{\fscx100}")
                    continue
                face, coverage = faces[family]
                check_glyphs(part, coverage, index, family)
                width += face.getlength(part)
                parts.append(r"{\fn" + family + "}" + part.translate(ESCAPES))
            require(width <= 464, f"SRT cue {index}: horizontal row is too wide; add a line break")
            ass.append(f"Dialogue: 0,{start},{end},Ending,,0,0,0,,{{\\pos(256,{y})}}" + "".join(parts))
        for text in vertical:
            _, coverage = faces[VERTICAL]
            check_glyphs(text, coverage, index, VERTICAL)
            y = 20
            for char in text:
                if not char.isspace():
                    require(y + VERTICAL_SIZE + 1 + OUTLINE + SHADOW < 448,
                            f"SRT cue {index}: [VERT] text extends below the video")
                    ass.append(f"Dialogue: 0,{start},{end},Vertical,,0,0,0,,{{\\pos(478,{y:g})}}"
                               + char.translate(ESCAPES))
                gap = 0.75 if char.isspace() else 1
                if char == " ":
                    gap *= SPACE_SCALE / 100
                y += (VERTICAL_SIZE + SPACING) * gap
    output.write_text("\n".join(ass) + "\n", encoding="utf-8-sig")
    return len(cues)


def ass_filter(ass, font_dir):
    def ffmpeg_path(path):
        return path.resolve().as_posix().replace(":", r"\:").replace("'", r"'\''")
    return f"ass=filename='{ffmpeg_path(ass)}':fontsdir='{ffmpeg_path(font_dir)}'"
