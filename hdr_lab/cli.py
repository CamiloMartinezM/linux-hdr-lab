# SPDX-License-Identifier: GPL-3.0-only
"""Small, read-only-by-default interface for the Linux HDR tests."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from . import desktop, players, sample, scenes, signals


def report(info: desktop.Report) -> None:
    """Render the same allowlisted values available in the JSON report."""
    print("Session —", info["session"], "· Wayland socket exported —", info["wayland_socket"])
    print("Versions —", ", ".join(f"{key} {value}" for key, value in info["versions"].items()))
    print("Available —", ", ".join(k for k, v in info["features"].items() if v) or "none detected")
    missing = [k for k, v in info["features"].items() if not v]
    if missing:
        print("Unavailable —", ", ".join(missing))
    outputs = info["outputs"]
    for out in outputs or []:
        print(
            out["output"] or "unnamed",
            f"{out['width']}×{out['height']} at {out['hz']} Hz",
            "·",
            out["mode"],
            "· HDR offered —",
            {True: "yes", False: "no", None: "unknown"}[out["hdr_offered"]],
        )
    if not info["wayland_socket"] or info["session"] == "x11":
        print("Next — use the target Wayland session.")
    elif outputs is None:
        print("No GNOME display data. Check HDR in your compositor before using --manual.")
    elif not any(o["mode"] == desktop.STATES[1] for o in outputs):
        print("Next — check the selected display in Settings and enable HDR if available.")
    elif all(info["features"][k] for k in ("dmabuf-wayland", "libx265")):
        print("Next — try ./hdr-lab compare if your GPU supports HEVC Main 10 via VA-API.")
    else:
        print("Next — see the Vulkan playback test in README.md.")
    print("These checks cannot establish panel output or decoder support.")


def parser() -> argparse.ArgumentParser:
    """Keep downloads, playback and offline checks separate."""
    top = argparse.ArgumentParser(description="Diagnose HDR without changing desktop or player settings.")
    commands = top.add_subparsers(dest="action", required=True)
    doctor = commands.add_parser("doctor", help="inspect the tools and active GNOME outputs")
    doctor.add_argument("--json", action="store_true", help="return only allowlisted details")
    commands.add_parser("generate", help="encode, decode and validate the temporary reference pattern")
    fetch = commands.add_parser(
        "sample", help="fetch and verify the CC0 AV1 clip or four live-action stills"
    )
    fetch.add_argument(
        "--scenes",
        action="store_true",
        help="download four Netflix PQ stills (CC BY 4.0) in place of the AV1 bars",
    )
    compare = commands.add_parser("compare", help="show SDR and PQ patches via mpv on two Wayland surfaces")
    compare.set_defaults(player="direct")
    play = commands.add_parser("play", help="open PQ patches or previously fetched media")
    play.add_argument(
        "--player",
        choices=("mpv", "direct", "vlc"),
        default="mpv",
        help="mpv Vulkan (default), mpv VA-API, or VLC 4 Vulkan",
    )
    for sub in (compare, play):
        source = sub.add_mutually_exclusive_group()
        source.add_argument("--clip", action="store_true", help="use cached AV1 color bars")
        source.add_argument("--scenes", action="store_true", help="use cached live-action PQ stills")
        sub.add_argument("--output", metavar="CONNECTOR", help="mpv fullscreen target from doctor")
        sub.add_argument(
            "--manual",
            action="store_true",
            help="I checked HDR manually because GNOME display data is unavailable",
        )
    return top


def reference(work: Path) -> Path:
    """Build and verify the same signal for offline tests and playback."""
    path = signals.generate(work)
    sample.verify_tags(path)
    print("Lossless HEVC round trip verified · 10-bit BT.2020 PQ")
    print("PQ target (cd/m²)", *signals.LEVELS)
    print("Narrow-range code", *map(signals.pq_limited, signals.LEVELS))
    return path


def dispatch(args: argparse.Namespace) -> None:
    """Only sample may use the network. Generated signals are ephemeral."""
    if args.action == "doctor":
        info = desktop.doctor()
        if args.json:
            print(json.dumps(info, indent=2))
        else:
            report(info)
        return
    if args.action == "sample":
        if args.scenes:
            for scene in scenes.SCENES:
                sample.get(download=True, asset=scene.asset)
            print("Verified four PQ source frames · Netflix Open Content · CC BY 4.0")
        else:
            sample.get(download=True)
            print("Verified CC0 sample · 3840×2160 AV1 · 10-bit BT.2020 PQ")
        return
    with tempfile.TemporaryDirectory[str](prefix="hdr-lab-") as tmp:
        work = Path(tmp)
        if args.action == "generate":
            reference(work)
            return

        outputs = desktop.monitors()
        target = desktop.choose(outputs, args.output, args.manual)
        if args.player == "vlc":
            if args.output or (outputs and len(outputs) > 1 and not args.manual):
                raise RuntimeError(
                    "VLC cannot select a connector here. Use mpv, or --manual and check placement."
                )
            target = None
        use_media = args.clip or args.scenes
        if use_media:
            path = scenes.reel(work) if args.scenes else sample.get()
            label = "PQ scenes" if args.scenes else "PQ color bars"
            if args.action == "compare":
                signals.subtitles(work, clip=True, title=label)
            explanation = f"Bottom strip is SDR. Video shows {label}."
        else:
            path = reference(work)
            explanation = "Left and captions are SDR. Right is PQ."
        if args.action == "compare":
            print(explanation)
            print("Move SDR brightness, then restore it.")
        print(
            "Check placement on",
            target or "the HDR screen",
            "·",
            "Close the player to see results." if args.player == "vlc" else "Press q for results.",
            flush=True,
        )
        players.run(
            args.player, path, work, output=target, pair=args.action == "compare", paused=not use_media
        )


def main(argv: list[str] | None = None) -> int:
    """Keep file paths and process arguments out of routine user-facing errors."""
    args = parser().parse_args(argv)
    os.umask(0o077)
    os.environ.pop("FFREPORT", None)
    try:
        dispatch(args)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1
    except OSError:
        print("A required program or directory is unavailable. Check ./hdr-lab doctor.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
