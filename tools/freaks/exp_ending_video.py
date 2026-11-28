"""Build the EXP ending SFD and extract its original archive member."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import mkdtemp

from build_paths import REPO
import exp_ending_subtitles
from unpack_disc import file_hash, require
from xeno_archive import Chain, toc_entries


UNIT = "exp_ending_video"
MEMBER = "movie/t010700.sfd"
INPUT = "video/EXP/t010700_KOR.mp4"
OUTPUT = "EXP/FILES/" + MEMBER
CAPACITY = 178673664
SECTOR = 2048
RATE = "30000/1001"
PACK = b"\0\0\1\xba"
METADATA = b"SofdecStream            "
COPYRIGHT = b"(c)CRI"
EXP_VERSION = b"EXP compatible Ver.2.21".ljust(32)


def tools(work):
    muxer = work / "tools/SFD_Muxer_V2.exe"
    result = {name: shutil.which(name) for name in ("ffmpeg", "ffprobe")}
    result["SFD_Muxer"] = str(muxer) if muxer.is_file() else shutil.which("SFD_Muxer")
    for name, path in result.items():
        require(path, f"EXP ending video requires {name}; see video/EXP/README.md")
    return {name: Path(path).resolve() for name, path in result.items()}


def tool_stamp(work):
    return {name: (str(path), path.stat().st_size, path.stat().st_mtime_ns)
            for name, path in tools(work).items()}


def run(args, *, cwd=None):
    result = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = result.stdout.decode("utf-8", errors="replace")
    require(result.returncode == 0 and "[ERROR]" not in output,
            f"EXP ending video: {Path(args[0]).name} failed:\n{output[-2400:]}")
    return output


def probe(ffprobe, path):
    return json.loads(run([ffprobe, "-v", "error", "-show_entries",
                           "stream=codec_type,codec_name,id,width,height,avg_frame_rate,sample_aspect_ratio,"
                           "sample_rate,channels,start_time,duration:format=format_name", "-of", "json", path]))


def streams(report):
    video = [s for s in report.get("streams", ()) if s.get("codec_type") == "video"]
    audio = [s for s in report.get("streams", ()) if s.get("codec_type") == "audio"]
    require(len(video) == len(audio) == 1, "EXP ending video needs one video and one audio stream")
    return video[0], audio[0]


def prepare_sfa(source, destination):
    with source.open("rb") as original, destination.open("xb") as output:
        head = original.read(20)
        length = int.from_bytes(head[2:4], "big") + 4
        require(head[:2] == b"\x80\0" and head[4:12] == b"\x03\x12\x04\x02\0\0\xbb\x80"
                and head[18:20] == b"\x03\0" and length >= 26,
                "FFmpeg did not produce 48 kHz stereo ADX v3")
        original.seek(length - len(COPYRIGHT))
        require(original.read(len(COPYRIGHT)) == COPYRIGHT, "Invalid FFmpeg ADX header")
        output.write(head[:2] + b"\x01\x1c" + head[4:] + bytes(0x11A - len(head)) + COPYRIGHT)
        shutil.copyfileobj(original, output, 1024 * 1024)


def sofdec_header(header):
    return (all(header[i * SECTOR:i * SECTOR + 4] == PACK for i in range(3))
            and header[2 * SECTOR + 12:2 * SECTOR + 16] == b"\0\0\1\xbf"
            and header[2 * SECTOR + 32:2 * SECTOR + 56] == METADATA)


def set_playback_version(path):
    with path.open("r+b") as stream:
        require(sofdec_header(stream.read(3 * SECTOR)), "SFD_Muxer did not produce SofdecStream metadata")
        # EXP parses Ver.x.yy in this metadata field, not the muxer's tool version.
        stream.seek(2 * SECTOR + 32 + 0x18)
        stream.write(b"\x02\x15")
        stream.seek(2 * SECTOR + 32 + 0x40)
        stream.write(EXP_VERSION)


def pts(frame):
    ticks = frame * 3003
    return bytes((0x21 | ((ticks >> 29) & 0x0e), (ticks >> 22) & 0xff,
                  ((ticks >> 14) & 0xfe) | 1, (ticks >> 7) & 0xff, ((ticks << 1) & 0xfe) | 1))


def timestamp_video(path):
    frame = 0
    pending = None
    with path.open("rb") as stream, path.open("r+b") as writer:
        def stamp(packet, lookahead):
            nonlocal frame
            offset, payload = packet
            # One PES time stamp applies to the first picture starting in this payload.
            count = sum(m.start() < len(payload) for m in re.finditer(b"\0\0\1\0", payload + lookahead))
            writer.seek(offset + 18)
            writer.write(b"\xff" * 5 + b"\x60\x2e" + pts(frame) if count else b"\xff" * 9 + b"\x60\x2e\x0f")
            frame += count

        stream.seek(3 * SECTOR)
        for offset in range(3 * SECTOR, path.stat().st_size, SECTOR):
            pack = stream.read(SECTOR)
            if pack[:4] == b"\0\0\1\xb9":
                require(not stream.read(1), "Data follows the EXP ending SFD end pack")
                break
            require(len(pack) == SECTOR and pack[:4] == PACK and pack[12:16] in
                    (b"\0\0\1\xc0", b"\0\0\1\xe0"), "Unexpected EXP ending SFD pack layout")
            if pack[15] == 0xc0:
                continue
            end = 18 + int.from_bytes(pack[16:18], "big")
            require(30 < end <= SECTOR and b"\x60\x2e" in pack[18:30],
                    "Unexpected EXP ending video PES header")
            payload = pack[30:end]
            if pending:
                stamp(pending, payload[:3])
            pending = offset, payload
        else:
            raise ValueError("Missing EXP ending SFD end pack")
        require(pending is not None, "EXP ending SFD has no video packs")
        stamp(pending, b"")
    return frame


def finished_frames(output):
    frames = re.findall(r"(?m)^frame=\s*(\d+)\s*$", output)
    require(frames and output.rstrip().endswith("progress=end"), "FFmpeg did not finish processing video")
    return int(frames[-1])


def validate_sfd(path, ffprobe, ffmpeg, expected_seconds, expected_frames):
    size = path.stat().st_size
    require(4 * SECTOR < size <= CAPACITY and size % SECTOR == 0,
            f"EXP ending SFD is invalid or exceeds the original {CAPACITY}-byte allocation ({size} bytes)")
    with path.open("rb") as stream:
        require(sofdec_header(stream.read(3 * SECTOR)),
                "EXP ending SFD has the wrong SofdecStream header (expected SFD_Muxer -M 1)")
    video, audio = streams(probe(ffprobe, path))
    require((video.get("codec_name"), video.get("width"), video.get("height"), video.get("avg_frame_rate"),
             video.get("sample_aspect_ratio"), video.get("id")) == ("mpeg1video", 512, 448, RATE, "200:219", "0x1e0")
            and (audio.get("codec_name"), audio.get("sample_rate"), audio.get("channels"), audio.get("id"))
            == ("adpcm_adx", "48000", 2, "0x1c0"), "EXP ending SFD has the wrong stream layout")
    durations = [expected_frames * 1001 / 30000, float(audio.get("duration", "0"))]
    require(all(d > 0 and abs(d - expected_seconds) <= 0.10 for d in durations)
            and abs(durations[0] - durations[1]) <= 0.10
            and abs(float(video["start_time"]) - float(audio["start_time"])) <= 0.04,
            f"EXP ending SFD durations or start times differ: video/audio {durations}, wanted {expected_seconds:.3f}s")
    decoded = run([ffmpeg, "-hide_banner", "-v", "error", "-nostdin", "-xerror", "-threads", "1", "-i", path,
                   "-map", "0:v:0", "-map", "0:a:0", "-threads", "1", "-fps_mode", "passthrough",
                   "-progress", "pipe:1", "-f", "null", "-"])
    require("non monotonically increasing dts" not in decoded and finished_frames(decoded) == expected_frames,
            "Decoded EXP ending video timestamps or frame count differ")
    return {"bytes": size, "duration": durations[0], "frames": expected_frames, "format": "SofdecStream / MPEG-1 / ADX"}


@contextmanager
def encode(source, work, progress, *, subtitle=None):
    tool = tools(work)
    info = probe(tool["ffprobe"], source)
    require("mp4" in info.get("format", {}).get("format_name", "").split(","), "EXP ending input is not an MP4")
    video, audio = streams(info)
    seconds = float(video.get("duration", "0"))
    require(seconds > 0 and abs(seconds - float(audio.get("duration", "0"))) <= 0.08
            and abs(float(video.get("start_time", "0")) - float(audio.get("start_time", "0"))) <= 0.04,
            "EXP ending MP4's audio and video must start and end together")
    # Leave room for stereo ADX and the sector/PES headers within the original allocation.
    bitrate = min(6_000_000, int(CAPACITY * 8 * 0.94 / seconds) - 432_000)
    require(bitrate >= 256_000, "EXP ending MP4 is too long for the original SFD allocation")
    work.mkdir(parents=True, exist_ok=True)
    directory = Path(mkdtemp(prefix="exp-ending-", dir=work))
    m1v, adx, sfa, sfd = (directory / name for name in ("t010700.m1v", "t010700.adx", "t010700.sfa", "t010700.sfd"))
    overlay = directory / "ending.ass"
    try:
        filters = f"fps={RATE},scale=512:448:flags=lanczos,setsar=200/219"
        cue_count = 0
        if subtitle is not None:
            cue_count = exp_ending_subtitles.build_ass(subtitle, overlay, seconds)
            filters += "," + exp_ending_subtitles.ass_filter(overlay, subtitle.parent / "fonts")
            progress(f"[EXP ENDING] Burning {cue_count} SRT cues")
        progress("[EXP ENDING] Encoding MP4 to MPEG-1 and ADX")
        encoded = run([tool["ffmpeg"], "-hide_banner", "-v", "error", "-nostdin", "-xerror", "-n", "-progress", "pipe:1",
             "-threads", "1", "-filter_threads", "1", "-i", source,
             "-map", "0:v:0", "-an", "-vf", filters,
             "-pix_fmt", "yuv420p", "-c:v", "mpeg1video", "-b:v", str(bitrate), "-maxrate", "8M",
             "-bufsize", "2359296", "-g", "15", "-bf", "0", "-threads:v", "1", "-f", "mpeg1video", m1v,
             "-map", "0:a:0", "-vn", "-ar", "48000", "-ac", "2", "-c:a", "adpcm_adx", "-f", "adx", adx])
        prepare_sfa(adx, sfa)
        adx.unlink()
        progress("[EXP ENDING] Multiplexing and decoding SFD for verification")
        run([tool["SFD_Muxer"], "-M", "1", "-v", m1v.name, "-a", sfa.name, "-o", sfd.name], cwd=directory)
        require(sfd.is_file(), "SFD_Muxer did not produce a file; a build that accepts -M 1 is required")
        set_playback_version(sfd)
        frames = finished_frames(encoded)
        require(frames > 0 and timestamp_video(sfd) == frames, "SFD_Muxer lost or added video pictures")
        report = validate_sfd(sfd, tool["ffprobe"], tool["ffmpeg"], seconds, frames)
        yield sfd, {**report, "subtitle_cues": cue_count}
    finally:
        m1v.unlink(missing_ok=True)
        adx.unlink(missing_ok=True)
        sfa.unlink(missing_ok=True)
        sfd.unlink(missing_ok=True)
        overlay.unlink(missing_ok=True)
        directory.rmdir()


def publish(source, destination, expected):
    require(source.stat().st_size == expected["size"] and file_hash(source) == expected["sha256"],
            "Verified EXP ending SFD changed before publication")
    destination.parent.mkdir(parents=True, exist_ok=True)
    source.replace(destination)


def extract(archive, output):
    paths = [archive / f"XENOSAGA.0{index}" for index in range(3)]
    chain = Chain(paths)
    try:
        row = next((r for r in toc_entries(paths[0].read_bytes(), chain.size) if r["path"] == MEMBER), None)
        require(row is not None and row["size"] == CAPACITY and row["decoded_size"] is None,
                "EXP ending stream does not match the original archive entry")
        base = row["offset"]
        require(sofdec_header(chain.read(base, 3 * SECTOR)), "Unexpected original EXP Sofdec header")
        require(output.suffix.lower() == ".sfd", "Extracted EXP ending must end in .sfd")
        require(output.resolve().is_relative_to(REPO.resolve()), "Extract the EXP ending inside the workspace")
        require(not output.exists(), f"EXP ending extraction would overwrite {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        partial = output.with_name(output.name + ".partial")
        stream = partial.open("xb")
        try:
            with stream:
                for start in range(0, row["size"], 1024 * 1024):
                    stream.write(chain.read(base + start, min(1024 * 1024, row["size"] - start)))
            partial.rename(output)
        finally:
            partial.unlink(missing_ok=True)
    finally:
        chain.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract the original Freaks EXP ending SFD")
    parser.add_argument("archive", type=Path, help="Folder containing the original XENOSAGA.00, .01 and .02")
    parser.add_argument("output", type=Path, help="An unused .sfd path inside XSFRKOR")
    args = parser.parse_args()
    try:
        extract(args.archive, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"[ERROR] {error}\n")
    print(f"[PASS] {args.output}")
