# SPDX-License-Identifier: GPL-3.0-only
"""Read-only output discovery. Unrecognised values never enter public diagnostics."""

import os
import re
import shutil
import subprocess as sp
import sys
from collections.abc import Mapping, Sequence
from importlib import import_module
from typing import TypedDict

CONNECTOR = re.compile(r"(?:[e]?DP|HDMI(?:-A)?|DVI(?:-[ID])?|Virtual|VIRTUAL|Unknown|DSI)(?:-\d+)+")
STATES = {0: "SDR", 1: "HDR (BT.2100)", 2: "SDR (native)"}

# Mutter DisplayConfig.GetCurrentState, unpacked via Gio.
Properties = Mapping[str, object]
Mode = tuple[str, int, int, float, float, Sequence[float], Properties]
Monitor = tuple[tuple[str, ...], Sequence[Mode], Properties]


class Output(TypedDict):
    """Public fields for a single active display."""

    output: str | None
    width: int
    height: int
    hz: float
    mode: str
    hdr_offered: bool | None


class Report(TypedDict):
    """Fields shared by the terminal and JSON reports."""

    session: str
    wayland_socket: bool
    versions: dict[str, str]
    features: dict[str, bool]
    outputs: list[Output] | None


def sanitize(monitors: Sequence[Monitor]) -> list[Output]:
    """Allowlist connector and mode data. Discard vendor, product, serial and raw properties."""
    result: list[Output] = []
    for identity, modes, props in monitors:
        current = next((mode for mode in modes if mode[-1].get("is-current")), None)
        if not current:
            continue
        name = identity[0] if CONNECTOR.fullmatch(identity[0]) else None
        advertised = props.get("supported-color-modes")
        mode = props.get("color-mode")
        result.append(
            {
                "output": name,
                "width": int(current[1]),
                "height": int(current[2]),
                "hz": round(float(current[3]), 2),
                "mode": STATES.get(mode, "unknown") if isinstance(mode, int) else "unknown",
                "hdr_offered": 1 in advertised if isinstance(advertised, (list, tuple)) else None,
            }
        )
    return result


def monitors() -> list[Output] | None:
    """Use GNOME's public session bus method if available. Never start a compositor."""
    # PyGObject creates these optional namespaces dynamically through its import hook.
    try:
        gio = import_module("gi.repository.Gio")
        glib = import_module("gi.repository.GLib")
    except (ImportError, ValueError, OSError):
        return None
    name = "org.gnome.Mutter.DisplayConfig"
    try:
        bus = gio.bus_get_sync(gio.BusType.SESSION)
        result = bus.call_sync(
            name,
            "/org/gnome/Mutter/DisplayConfig",
            name,
            "GetCurrentState",
            None,
            None,
            gio.DBusCallFlags.NO_AUTO_START,
            3000,
            None,
        )
        return sanitize(result.unpack()[1])
    except (glib.Error, OSError, TypeError, ValueError, AttributeError, IndexError):
        # GLib errors can contain private D-Bus identifiers.
        return None


def version(program: str, args: Sequence[str]) -> str:
    """Return numeric versions only, never the complete tool banner."""
    if not shutil.which(program):
        return "missing"
    try:
        proc = sp.run(
            [program, *args], timeout=6, capture_output=True, text=True, errors="replace", check=True
        )
        match = re.search(r"(?<![0-9.])\d+(?:\.\d+){1,3}\b", proc.stdout.splitlines()[0])
        if match:
            return match.group()
    except (IndexError, OSError, sp.SubprocessError):
        pass
    return "unknown"


def has(program: str, args: Sequence[str], token: bytes) -> bool:
    """Detect optional features that can vary across package builds."""
    try:
        result = sp.run([program, *args], timeout=7, capture_output=True, check=True)
        return token in result.stdout.split()
    except (OSError, sp.SubprocessError):
        return False


def session() -> str:
    """Desktop type, independent of the presence of the XWayland socket."""
    kind = os.getenv("XDG_SESSION_TYPE", "").lower()
    return kind if kind in {"x11", "wayland"} else "unknown"


def doctor() -> Report:
    """Collect a small report. No files are read from the media library."""
    return {
        "session": session(),
        "wayland_socket": bool(os.getenv("WAYLAND_DISPLAY")),
        "versions": {
            "python": ".".join(map(str, sys.version_info[:3])),
            "gnome-shell": version("gnome-shell", ["--version"]),
            "mpv": version("mpv", ["--no-config", "--version"]),
            "ffmpeg": version("ffmpeg", ["-version"]),
            "ffprobe": version("ffprobe", ["-version"]),
        },
        "features": {
            "gpu-next": has("mpv", ["--no-config", "--vo=help"], b"gpu-next"),
            "dmabuf-wayland": has("mpv", ["--no-config", "--vo=help"], b"dmabuf-wayland"),
            "libx265": has("ffmpeg", ["-hide_banner", "-encoders"], b"libx265"),
            "curl": bool(shutil.which("curl")),
        },
        "outputs": monitors(),
    }


def choose(outputs: Sequence[Output] | None, requested: str | None, manual: bool) -> str | None:
    """Refuse an ambiguous, known SDR or unavailable target."""
    if session() == "x11" or not os.getenv("WAYLAND_DISPLAY"):
        raise RuntimeError("Start this from the target desktop's Wayland session.")
    if requested and not CONNECTOR.fullmatch(requested):
        raise RuntimeError("Use a connector such as DP-1 from doctor.")
    if outputs is None:
        if manual:
            return requested
        raise RuntimeError("Cannot confirm HDR. Check display settings and see --manual.")
    if not manual and any(
        o["mode"] == "unknown" and (not requested or requested == o["output"]) for o in outputs
    ):
        raise RuntimeError("Cannot confirm HDR. Check display settings and see --manual.")
    matches = [
        o
        for o in outputs
        if (o["mode"] == STATES[1] or (manual and o["mode"] == "unknown"))
        and (not requested or requested == o["output"])
    ]
    if not matches:
        raise RuntimeError("No matching active HDR display. Enable HDR and check ./hdr-lab doctor.")
    if len(matches) != 1 or (not matches[0]["output"] and len(outputs) > 1):
        raise RuntimeError("Ambiguous display. Choose one HDR connector with --output.")
    return matches[0]["output"]
