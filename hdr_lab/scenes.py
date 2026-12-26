# SPDX-License-Identifier: GPL-3.0-only
"""Four live-action PQ stills from Netflix Open Content. See docs/media.md for attribution."""

import subprocess as sp
from pathlib import Path
from typing import NamedTuple

from . import sample

ORIGIN = "https://s3.amazonaws.com/download.opencontent.netflix.com"
MERIDIAN = f"{ORIGIN}/Meridian/tiffs/Meridian_UHD4k5994p_HDR_P3PQ_"
SPARKS = f"{ORIGIN}/sparks/HDR10_1000nit_PQ_2020_image_sequence/SPARKS_HDR10_4K_2020_PQ_1000nits_"
CREDIT = (
    "Meridian (2016) and Sparks (2017) by Netflix, https://opencontent.netflix.com/ "
    "under CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . "
    "Frames resized, converted to 10-bit BT.2020 PQ and held for six seconds each."
)


class Scene(NamedTuple):
    """The TIFF sequences use different primaries and aspect ratios."""

    asset: sample.Asset
    primaries: str
    height: int


def meridian(frame: str, digest: str) -> Scene:
    return Scene(sample.Asset(f"{MERIDIAN}{frame}.tif", 49_783_898, digest), "smpte432", 1080)


def sparks(frame: str, digest: str) -> Scene:
    return Scene(sample.Asset(f"{SPARKS}{frame}.tif", 53_084_342, digest), "bt2020", 1012)


SCENES = (
    meridian("05994", "16c43fc68f2a2f16d8fca838ce4b3414aa43a20940b46470f2de001da2f683ae"),
    sparks("08200", "916b085891ba53ff90c8e7d857d22b7fd8b2bd2070a784df9e81d4fa420234dc"),
    sparks("06250", "65dac61586a2d930ef3dbc1ea5413996c8e89041146a374958d84d6e3d6de916"),
    meridian("10450", "4c859582591ad844956741a8983fa32f7703c52ea2a2f1add5e12a8ff55c797a"),
)


def reel(work: Path) -> Path:
    """Recheck all four cached originals before decoding. Never download during playback."""
    inputs: list[str] = []
    filters: list[str] = []
    for i, scene in enumerate(SCENES):
        path = sample.get(asset=scene.asset)
        inputs.extend(["-framerate", "1", "-i", str(path)])
        filters.append(
            f"[{i}:v]format=gbrp16le,zscale=primariesin={scene.primaries}:transferin=smpte2084:"
            "matrixin=gbr:rangein=full:primaries=bt2020:transfer=smpte2084:matrix=bt2020nc:"
            f"range=limited:w=1920:h={scene.height}:filter=lanczos:dither=error_diffusion,"
            "format=yuv420p10le,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,"
            f"loop=loop=5:size=1:start=0[scene{i}]"
        )
    labels = "".join(f"[scene{i}]" for i in range(len(SCENES)))
    filters.append(
        f"{labels}concat=n={len(SCENES)}:v=1:a=0,setpts=N/TB,"
        "setparams=range=tv:color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc[out]"
    )
    output = work / "scenes.mp4"
    try:
        sp.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-n",
                *inputs,
                "-filter_complex",
                ";".join(filters),
                "-map",
                "[out]",
                "-map_metadata",
                "-1",
                "-an",
                "-r",
                "1",
                "-c:v",
                "libx265",
                "-preset",
                "ultrafast",
                "-x265-params",
                "lossless=1:pools=3:log-level=error:colorprim=9:transfer=16:colormatrix=9",
                "-tag:v",
                "hvc1",
                "-metadata",
                f"comment={CREDIT}",
                str(output),
            ],
            check=True,
            capture_output=True,
            timeout=90,
        )
    except (OSError, sp.SubprocessError) as error:
        raise RuntimeError(
            "Scene conversion failed. Check FFmpeg with TIFF, zscale and libx265."
        ) from error
    sample.verify_tags(output)
    return output
