# SPDX-License-Identifier: GPL-3.0-only
"""Read the center of each patch from a private 1920×1080 virtual monitor."""

import os
import subprocess as sp
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from hdr_lab import players, sample, signals

LAB = Path(os.environ["HDR_TMP"])
MODE = os.environ["mode"]
WHITES = (203, 100, 83, 203)
EXPECTED = (77, 96, 112, 129, 148)


RGB = tuple[int, int, int]
Row = list[RGB]


def require(condition: bool, reason: str) -> None:
    """Report only a fixed diagnostic, without traces, paths or inherited data."""
    if not condition:
        raise RuntimeError(reason)


def isolate() -> None:
    """Verify which library was mapped and restrict players to this test socket."""
    runtime = LAB / "run"
    socket = (LAB / "ready").read_text()
    require(
        Path(os.environ["XDG_RUNTIME_DIR"]) == runtime
        and not os.getenv("DISPLAY")
        and Path(socket).name == socket
        and (runtime / socket).is_socket(),
        "Unexpected display",
    )
    os.environ["WAYLAND_DISPLAY"] = socket
    library = (LAB if MODE == "candidate" else Path("/usr/lib64")) / "libmutter-51.so.0"
    maps = Path("/proc", sys.argv[1], "maps").read_text()
    require(str(library.resolve()) in maps, "Wrong Mutter library loaded")
    print("Verified Shell library —", MODE, flush=True)


def capture(white: int, y: int = 540) -> Row:
    """Request a virtual white point change and read RGBA8 centers."""
    path = LAB / "pixels"
    (LAB / "next").write_text(str(white))
    (LAB / "next").rename(LAB / "request")
    for _ in range(100):
        if path.is_file() and path.stat().st_size == 1920 * 1080 * 4:
            data = path.read_bytes()
            path.unlink()
            offsets = (4 * (y * 1920 + x) for x in signals.CENTERS)
            return [(data[offset], data[offset + 1], data[offset + 2]) for offset in offsets]
        time.sleep(0.05)
    raise RuntimeError("Timed out waiting for framebuffer")


def measure(
    player: str, path: Path, *, pair: bool = False, sdr: bool = False, clip: bool = False
) -> list[Row]:
    """Run a real client in the disposable session. Traces stay in private runtime storage."""
    args, env = players.command(player, path, LAB, pair=pair, paused=not clip, sdr=sdr)
    print("Testing", player, "·", "CC0" if clip else path.stem, flush=True)
    log = LAB / "client.log"
    with log.open("wb") as stream:
        proc = sp.Popen(args, stdin=sp.DEVNULL, stdout=stream, stderr=stream, env=env)
        try:
            time.sleep(5.5 if player == "vlc" else 2.5)
            require(proc.poll() is None, "Player exited before sampling")
            if clip and pair:
                check_sdr([capture(w, y=915)[:5] for w in WHITES])
                print("  SDR strip followed the virtual reference white")
            rows = [] if clip else [capture(w) for w in WHITES]
            require(proc.poll() is None, "Player exited during the white sweep")
            evidence = players.Evidence()
            with log.open(errors="replace") as trace:
                for line in trace:
                    evidence.feed(line)
            if not sdr:
                require(evidence.committed, "No committed BT.2020 PQ description")
                require(evidence.confirmed(player), "No matching 10-bit transport evidence")
            else:
                require(not evidence.committed, "Unexpected PQ description for SDR control")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except sp.TimeoutExpired:
                proc.kill()
                proc.wait()
    log.unlink()
    if clip:
        print("  Observed BT.2020 PQ and 10-bit client output during playback")
        return rows
    require(rows[0] == rows[-1], "Reference sweep did not return to baseline")
    for index in (0, 2):
        print(f"  {WHITES[index]} cd/m² · green", *(rgb[1] for rgb in rows[index]))
    return rows


def check_sdr(rows: list[Row]) -> None:
    """Require the SDR positive control to follow each change."""
    for a, b, c in zip(*rows[:3]):
        require(all(x > y > z for x, y, z in zip(a, b, c)), "SDR control did not track white")


def check_pq(rows: list[Row], expected: tuple[int, ...], direct: bool = False) -> None:
    """Require actual reference values as well as stability, rejecting empty captures."""
    if direct:
        print("  First PQ neutral RGB", rows[0][0])
    if MODE == "stock":
        require(
            all(a[1] > b[1] + 8 for a, b in zip(rows[0][:4], rows[2][:4])),
            "Stock did not reproduce coupled brightness. Reassess before patching.",
        )
        require(
            all(abs(rgb[1] - level) <= 2 for rgb, level in zip(rows[0], expected)),
            "Unexpected baseline signal levels",
        )
        if direct:
            require(
                any(max(rgb) - min(rgb) >= 2 for rgb in rows[0]),
                "P010 tint was not reproduced. Reassess before patching.",
            )
        return
    for series, level in zip(zip(*rows), expected):
        for rgb in series:
            require(max(rgb) - min(rgb) <= 1, "Non-neutral PQ patch")
            require(max(abs(v - level) for v in rgb) <= 1, "Unexpected PQ level")
        for channel in zip(*series):
            require(max(channel) - min(channel) <= 1, "PQ tracked SDR brightness")


def main() -> None:
    """Use the same fixtures, clients and assertions for both library runs."""
    isolate()
    pq = signals.generate(LAB)
    sample.verify_tags(pq)
    direct = "--rgb-only" not in sys.argv
    vlc = "--vlc" in sys.argv
    if direct:
        rows = measure("direct", pq, pair=True)
        check_sdr([row[:5] for row in rows])
        check_pq([row[5:] for row in rows], EXPECTED, direct=True)
    rows = measure("mpv", pq)
    check_pq([row[5:] for row in rows], EXPECTED)
    sdr = signals.generate(LAB, "sdr")
    check_sdr([row[1:] for row in measure("mpv", sdr, sdr=True)])
    if vlc:
        high = measure("vlc", signals.generate(LAB, "range"))
        check_pq([row[1:] for row in high], (77, 129, 148, 166, 188, 192, 219, 230, 255))
        check_sdr([row[1:] for row in measure("vlc", sdr, sdr=True)])
    if os.environ.get("HDR_CLIP"):
        path = Path(os.environ["HDR_CLIP"])
        sample.verify(path)
        signals.subtitles(LAB, clip=True)
        for player in ["mpv"] + (["direct"] if direct else []) + (["vlc"] if vlc else []):
            measure(player, path, clip=True, pair=player == "direct")
    print(
        "PASS —",
        "reproduced stock coupling" if MODE == "stock" else "PQ stable and SDR responsive",
        "·",
        "P010 checked" if direct else "P010 untested",
    )


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        print("FAIL —", str(error), flush=True)
        sys.exit(1)
    except (OSError, sp.SubprocessError):
        print("FAIL — missing dependency or inaccessible test session", flush=True)
        sys.exit(1)
