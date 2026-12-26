# SPDX-License-Identifier: GPL-3.0-only
"""Opt-in public media downloads pinned to a source, byte length and digest."""

import hashlib
import json
import os
import subprocess as sp
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Asset:
    """A fixed publisher URL and the expected contents of its file."""

    url: str
    size: int
    sha256: str
    av1: bool = False


CLIP = Asset(
    "https://samplefiles-cdn.com/video/mp4/sample-4k-10s-hdr10.mp4",
    45_765_777,
    "4091ae68e092f25831a321caeff352db819af09745b401cd3ade8a73a6bea4e8",
    av1=True,
)
FORMAT = {
    "color_range": "tv",
    "color_space": "bt2020nc",
    "color_transfer": "smpte2084",
    "color_primaries": "bt2020",
    "pix_fmt": "yuv420p10le",
}


def cache(asset: Asset = CLIP) -> Path:
    """Keep downloads out of the checkout even with a custom XDG cache."""
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    path = base / "linux-hdr-lab" / asset.url.rsplit("/", 1)[-1]
    if not base.is_absolute() or path.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise RuntimeError("Set XDG_CACHE_HOME to an absolute directory outside this repository.")
    return path


def verify_tags(path: Path, *, public: bool = False) -> None:
    """Check the container stream and decoded first video frame."""
    keys = ",".join(FORMAT)
    try:
        result = sp.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-read_intervals",
                "%+#1",
                "-show_entries",
                f"stream=codec_name,width,height,{keys}:frame={keys}",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            check=True,
            timeout=30,
        )
        data = json.loads(result.stdout)
        stream = data["streams"][0]
        frame = data["frames"][0]
        expected = ("av1", 3840, 2160) if public else ("hevc", 1920, 1080)
        if (stream["codec_name"], stream["width"], stream["height"]) != expected or any(
            obj.get(k) != v for obj in (stream, frame) for k, v in FORMAT.items()
        ):
            raise RuntimeError("Expected 10-bit narrow-range BT.2020 non-constant PQ. Stopping.")
    except (OSError, sp.SubprocessError, KeyError, IndexError, ValueError, TypeError) as error:
        raise RuntimeError("Cannot verify video tags. Check ffprobe and the required decoder.") from error


def verify(path: Path, asset: Asset = CLIP) -> None:
    """Check the pinned bytes before asking a media decoder to parse them."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size != asset.size:
        command = "./hdr-lab sample" if asset.av1 else "./hdr-lab sample --scenes"
        raise RuntimeError(f"Missing or incomplete media. Check the cache and run {command}.")
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(65536), b""):
            digest.update(chunk)
    if digest.hexdigest() != asset.sha256:
        raise RuntimeError("Sample checksum mismatch. Do not use this download. See docs/media.md.")
    if asset.av1:
        verify_tags(path, public=True)


def get(download: bool = False, *, asset: Asset = CLIP) -> Path:
    """Revalidate the cache on use and fetch only when explicitly requested."""
    path = cache(asset)
    if path.exists() or path.is_symlink() or not download:
        verify(path, asset)
        return path
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        part = Path(tmp) / "download"
        try:
            sp.run(
                [
                    "curl",
                    "-q",
                    "--fail",
                    "--silent",
                    "--location",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "--max-redirs",
                    "3",
                    "--max-time",
                    "180",
                    "--max-filesize",
                    str(asset.size),
                    "--output",
                    str(part),
                    asset.url,
                ],
                check=True,
                capture_output=True,
                timeout=190,
            )
        except (OSError, sp.SubprocessError) as error:
            raise RuntimeError(
                "Download unavailable. Check curl or run ./hdr-lab compare offline."
            ) from error
        verify(part, asset)
        os.link(part, path)
    return path
