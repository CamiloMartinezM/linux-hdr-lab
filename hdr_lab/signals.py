# SPDX-License-Identifier: GPL-3.0-only
"""Deterministic, silent reference signals. No external media is required."""

import subprocess as sp
import sys
from array import array
from pathlib import Path

WIDTH, HEIGHT = 1920, 1080
LEVELS = (10, 25, 50, 100, 203)
CENTERS = (192, 348, 504, 660, 816, 1104, 1260, 1416, 1572, 1728)


def pq_limited(nits: float) -> int:
    """Encode ST 2084 neutral luminance in 10-bit narrow range."""
    y: float = (nits / 10000) ** (2610 / 16384)
    pq: float = ((3424 / 4096 + 2413 / 128 * y) / (1 + 2392 / 128 * y)) ** (2523 / 32)
    return round(64 + 876 * pq)


def srgb(nits: float) -> int:
    """Match luminance at SDR white 203 cd/m², rounded to 8 bits."""
    linear = nits / 203
    code = 12.92 * linear if linear <= 0.0031308 else 1.055 * linear ** (1 / 2.4) - 0.055
    return round(255 * code)


def frame(signal: str) -> bytes:
    """Return one planar 4:2:0 frame with neutral chroma."""
    if signal == "pq":
        values = [64] * 5 + list(map(pq_limited, LEVELS))
    elif signal == "range":
        # Include highlights through 10,000 nits only on the virtual display.
        values = [64, 327, 509, 573, 636, 710, 723, 815, 855, 940]
    elif signal == "sdr":
        values = [16, 45, 64, 100, 120, 125, 155, 185, 210, 235]
    else:
        raise ValueError("Unknown pattern")
    kind, black, center = ("B", 16, 128) if signal == "sdr" else ("H", 64, 512)
    plane = array(kind, [black]) * (WIDTH * HEIGHT)
    for x, code in zip(CENTERS, values):
        row = array(kind, [code]) * 144
        for y in range(420, 672):
            start = y * WIDTH + x - 72
            plane[start : start + 144] = row
    plane.extend(array(kind, [center]) * (WIDTH * HEIGHT // 2))
    if sys.byteorder == "big" and kind == "H":
        plane.byteswap()
    return plane.tobytes()


def generate(folder: Path, signal: str = "pq") -> Path:
    """Build a lossless HEVC test and compare the decoded first frame byte for byte."""
    data = frame(signal)
    path = folder / (signal + ".mkv")
    if signal == "sdr":
        fmt, cp, trc, matrix, ids = "yuv420p", "bt709", "bt709", "bt709", (1, 1, 1)
    else:
        fmt, cp, trc, matrix, ids = "yuv420p10le", "bt2020", "smpte2084", "bt2020nc", (9, 16, 9)
    params = f"pools=2:lossless=1:log-level=error:colorprim={ids[0]}:transfer={ids[1]}:colormatrix={ids[2]}"
    ffmpeg = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error"]
    try:
        sp.run(
            [
                *ffmpeg,
                "-n",
                "-f",
                "rawvideo",
                "-pixel_format",
                fmt,
                "-video_size",
                "1920x1080",
                "-framerate",
                "1",
                "-i",
                "pipe:0",
                "-an",
                "-vf",
                f"setparams=range=tv:color_primaries={cp}:color_trc={trc}:colorspace={matrix}",
                "-c:v",
                "libx265",
                "-preset",
                "ultrafast",
                "-x265-params",
                params,
                "-color_range",
                "tv",
                "-color_primaries",
                cp,
                "-color_trc",
                trc,
                "-colorspace",
                matrix,
                str(path),
            ],
            input=data * 3,
            capture_output=True,
            check=True,
            timeout=40,
        )
        decoded = sp.run(
            [*ffmpeg, "-i", str(path), "-frames:v", "1", "-pix_fmt", fmt, "-f", "rawvideo", "pipe:1"],
            capture_output=True,
            check=True,
            timeout=20,
        )
    except (OSError, sp.SubprocessError) as error:
        raise RuntimeError(
            "Pattern generation failed. Check FFmpeg with libx265 and HEVC decoding."
        ) from error
    if decoded.stdout != data:
        raise RuntimeError("HEVC round trip changed the reference samples.")
    if signal == "pq":
        subtitles(folder)
    return path


def subtitles(folder: Path, *, clip: bool = False, title: str = "PQ color bars") -> None:
    """Draw reference patches on the independent SDR subsurface."""
    # mpv's dmabuf-wayland output presents this through its SDR ARGB subsurface.
    lines = [
        """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
YCbCr Matrix: None

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,sans-serif,32,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""
    ]

    def item(x: int, y: int, text: str, size: int = 32, gray: int = 185, flags: str = "") -> None:
        """Place one label or drawing in the SDR layer."""
        tint = f"{gray:02X}" * 3
        tags = rf"\pos({x},{y})\fs{size}\1c&H{tint}&{flags}"
        lines.append("Dialogue: 0,0:00:00.00,0:01:00.00,Default,,0,0,0,,{" + tags + "}" + text)

    if clip:
        item(80, 930, "m 0 0 l 1760 0 1760 90 0 90", gray=0, flags=r"\an7\p1")
        for i, nits in enumerate(LEVELS):
            item(120 + i * 156, 947, "m 0 0 l 144 0 144 56 0 56", gray=srgb(nits), flags=r"\an7\p1")
        item(1350, 958, f"SDR grays   /   {title}", 35, 240, r"\b1")
        item(1350, 993, "Adjust SDR brightness   ·   Q to close", 28, 200)
    else:
        item(960, 137, "SDR and HDR brightness", 60, 242, r"\b1")
        item(960, 212, "Change SDR brightness, then restore it. Watch both sets of gray patches.", 34)
        item(504, 352, "SDR desktop", 42, 225, r"\b1")
        item(1416, 352, "PQ video", 42, 225, r"\b1")
        for i, nits in enumerate(LEVELS):
            code = srgb(nits)
            item(120 + i * 156, 420, "m 0 0 l 144 0 144 252 0 252", gray=code, flags=r"\an7\p1")
            item(192 + i * 156, 721, str(code), 32)
            item(1104 + i * 156, 721, str(nits), 32)
        item(504, 791, "sRGB code", 29, 159)
        item(1416, 791, "PQ target in nits", 29, 159)
        item(960, 922, "The labels are SDR. The numbers describe the source signal.", 28, 173)
        item(960, 978, "Press Q to close", 29, 209, r"\b1")
    (folder / "sdr.ass").write_text("\n".join(lines) + "\n", encoding="utf-8")
